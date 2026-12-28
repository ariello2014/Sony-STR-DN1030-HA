"""Sony CERS discovery, registration and input status."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import hashlib
import logging
from urllib.parse import quote, urlencode, urlsplit
from yarl import URL
import xml.etree.ElementTree as ET

import aiohttp

_LOGGER = logging.getLogger(__name__)


def local_name(tag: str) -> str:
    """Return an XML tag without its namespace."""
    return tag.rsplit("}", 1)[-1]


def device_id(entry_id: str) -> str:
    """Create a stable, locally administered MAC-shaped controller ID."""
    octets = bytearray(hashlib.sha256(entry_id.encode()).digest()[:6])
    octets[0] = (octets[0] | 2) & 0xFE
    return "MediaRemote:" + "-".join(f"{n:02X}" for n in octets)


def parse_status(xml: str) -> str | None:
    """Read the main viewing source, ignoring zone 2 and metadata."""
    root = ET.fromstring(xml)
    for status in root.iter():
        if local_name(status.tag) == "status" and status.get("name") == "viewing":
            for item in status.iter():
                if local_name(item.tag) == "statusItem" and item.get("field") == "source":
                    return item.get("value") or None
    return None


class CersClient:
    """Client for the receiver's advertised CERS actions."""

    def __init__(self, session: aiohttp.ClientSession, host: str, port: int,
                 entry_id: str, timeout: float) -> None:
        self.session = session
        self.host = host
        self.port = port
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.headers = {
            "X-CERS-DEVICE-ID": device_id(entry_id),
            "X-CERS-DEVICE-INFO": "HomeAssistant/SonySTR",
            "User-Agent": "HomeAssistant/SonySTR",
            "Connection": "close",
        }
        self.actions: dict[str, str] = {}
        self.sources: list[str] = []
        self.commands: dict[str, str] = {}
        self._lock = asyncio.Lock()
        self._request_lock = asyncio.Lock()
        self._last_request_end = 0.0
        self._request_interval = 1.0
        self._last_attempt = 0.0
        self._last_command_attempt = 0.0
        self.last_error = ""
        self.registration_error = ""

    @asynccontextmanager
    async def request_slot(self):
        """Space requests for the receiver's single-request HTTP server."""
        async with self._request_lock:
            loop = asyncio.get_running_loop()
            if self._last_request_end:
                delay = self._request_interval - (loop.time() - self._last_request_end)
                if delay > 0:
                    await asyncio.sleep(delay)
            try:
                yield
            finally:
                self._last_request_end = loop.time()

    def _local_url(self, url: str) -> bool:
        """Only follow plain HTTP URLs advertised for this receiver."""
        try:
            parsed = urlsplit(url)
            return (parsed.scheme == "http" and parsed.hostname == self.host.lower()
                    and parsed.username is None and parsed.password is None
                    and parsed.port is not None)
        except ValueError:
            return False

    async def _get(self, url: str, params: dict[str, str] | None = None) -> str | None:
        if not self._local_url(url):
            return None
        try:
            # Older CERS firmware may require percent-encoded colons and %20.
            request_url = URL(url + ("&" if "?" in url else "?")
                              + urlencode(params, quote_via=quote, safe=""),
                              encoded=True) if params else url
            async with self.request_slot():
                async with self.session.get(
                    request_url, headers=self.headers, timeout=self.timeout,
                    allow_redirects=False,
                ) as response:
                    if response.status != 200:
                        self.last_error = f"{urlsplit(url).path}: HTTP {response.status}"
                        _LOGGER.debug("CERS %s", self.last_error)
                        return None
                    self.last_error = ""
                    return await response.text(errors="replace")
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            self.last_error = f"{urlsplit(url).path}: {type(err).__name__}"
            _LOGGER.debug("CERS %s", self.last_error)
            return None

    async def initialize(self) -> None:
        """Discover advertised URLs and read available commands and sources."""
        async with self._lock:
            now = asyncio.get_running_loop().time()
            if self.actions:
                if not self.sources and now - self._last_attempt >= 30:
                    self._last_attempt = now
                    await self._load_capabilities()
                return
            if self._last_attempt and now - self._last_attempt < 30:
                return
            self._last_attempt = now
            description = await self._get(f"http://{self.host}:{self.port}/description.xml")
            action_url = None
            if description:
                try:
                    for el in ET.fromstring(description).iter():
                        if local_name(el.tag) == "X_CERS_ActionList_URL":
                            action_url = (el.text or "").strip()
                            break
                except ET.ParseError:
                    pass
            if not action_url or not self._local_url(action_url):
                # STR-DN1030 commonly advertises CERS on port 50001.
                action_url = f"http://{self.host}:50001/cers/ActionList.xml"
            xml = await self._get(action_url)
            if not xml:
                return
            try:
                root = ET.fromstring(xml)
                actions = {
                    el.get("name", ""): el.get("url", "")
                    for el in root.iter() if local_name(el.tag) == "action"
                    and self._local_url(el.get("url", ""))
                }
            except ET.ParseError:
                return
            if "register" not in actions or "getStatus" not in actions:
                return
            self.actions = actions
            await self._load_capabilities()

    async def _load_capabilities(self) -> None:
        """Load capabilities from the receiver, including after registration."""
        sources_xml = await self._get(self.actions.get("getSystemInformation", ""))
        if sources_xml:
            try:
                root = ET.fromstring(sources_xml)
                for el in root.iter():
                    if local_name(el.tag) == "supportSource":
                        self.sources = list(dict.fromkeys(
                            (s.text or "").strip() for s in el
                            if local_name(s.tag) == "source" and (s.text or "").strip()
                        ))
            except ET.ParseError:
                pass
        await self._load_commands()

    async def _load_commands(self) -> None:
        self._last_command_attempt = asyncio.get_running_loop().time()
        xml = await self._get(self.actions.get("getRemoteCommandList", ""))
        if not xml:
            return
        try:
            root = ET.fromstring(xml)
            commands = {
                el.get("name", ""): el.get("value", "")
                for el in root.iter() if local_name(el.tag) == "command"
                and el.get("type") == "ircc" and el.get("name") and el.get("value")
            }
            if commands:
                self.commands = commands
        except ET.ParseError:
            pass

    async def register(self) -> bool:
        """Request registration while the receiver is in registration mode."""
        # Permit an immediate retry after an earlier discovery failure.
        self.registration_error = ""
        self._last_attempt = 0
        await self.initialize()
        url = self.actions.get("register")
        if not url:
            self.registration_error = "CERS discovery failed: " + (self.last_error or "invalid action list")
            return False
        result = await self._get(url, {
            "name": "Home Assistant",
            "registrationType": "initial",
            "deviceId": self.headers["X-CERS-DEVICE-ID"],
        })
        if result is None:
            self.registration_error = "Registration request failed: " + self.last_error
            return False
        # A successful HTTP response alone does not establish authorization.
        self.commands = {}
        for attempt in range(3):
            await self._load_commands()
            if self.commands:
                return True
            if attempt < 2:
                await asyncio.sleep(0.5)
        self.registration_error = "Registration could not be verified: " + (self.last_error or "empty command list")
        return False

    async def source(self) -> str | None:
        await self.initialize()
        xml = await self._get(self.actions.get("getStatus", ""))
        if xml:
            try:
                source = parse_status(xml)
                return {"AM TUNER": "AM", "FM TUNER": "FM"}.get(source, source)
            except ET.ParseError:
                _LOGGER.debug("Invalid CERS status XML")
        return None

    def function_code(self, direction: str) -> str | None:
        """Use only the receiver's STR main-zone function command."""
        return self.commands.get(f"STR:Function{direction}")

    async def ensure_commands(self) -> None:
        await self.initialize()
        if not self.commands and self.actions:
            now = asyncio.get_running_loop().time()
            if not self._last_command_attempt or now - self._last_command_attempt >= 30:
                await self._load_commands()

    # Names observed in the STR-DN1030's getRemoteCommandList response.
    # Values are command names, never synthesized IRCC codes.
    SOURCE_COMMANDS = {
        "BD/DVD": "STR:BdDvdMain",
        "GAME": "STR:GameMain",
        "SAT/CATV": "STR:SatCatvMain",
        "VIDEO1": "STR:Video1Main",
        "VIDEO2": "STR:Video2Main",
        "TV": "STR:TvMain",
        "SA-CD/CD": "STR:CdMain",
        "TUNER": "STR:TunerMain",
        "USB": "STR:UsbMain",
        "AirPlay": "STR:AirPlay",
        "HOME NETWORK": "STR:HNetwork",
        "SEN": "STR:SEN",
    }

    def direct_source_code(self, target: str) -> str | None:
        """Return the receiver-advertised main-zone input code."""
        name = self.SOURCE_COMMANDS.get("TUNER" if target in ("AM", "FM") else target)
        return self.commands.get(name) if name else None

    def selectable_sources(self) -> list[str]:
        """Only offer inputs with a direct command from this receiver."""
        result = []
        for source in self.sources:
            if source == "TUNER":
                if self.direct_source_code("FM"):
                    result.extend(["FM", "AM"])
            elif self.direct_source_code(source):
                result.append(source)
        return result

    async def _wait_for_band(self, allowed: set[str]) -> str | None:
        """Wait for a stable, explicitly reported tuner band."""
        previous = None
        for _ in range(12):
            await asyncio.sleep(1)
            source = await self.source()
            if source in allowed and source == previous:
                return source
            previous = source if source in allowed else None
        return None

    async def _select_band(self, target: str, current: str, send_code) -> bool:
        code = self.direct_source_code(target)
        if not code:
            return False
        if current == target:
            return True
        if not await send_code(code):
            return False
        if current in ("AM", "FM"):
            return await self._wait_for_band({target}) == target
        band = await self._wait_for_band({"AM", "FM"})
        if band is None:
            return False
        if band == target:
            return True
        # A second TUNER press toggles the band. Only send it after
        # confirming the receiver is on the other band.
        if not await send_code(code):
            return False
        return await self._wait_for_band({target}) == target

    async def select_source(self, target: str, send_code) -> bool:
        """Send one direct input command and verify the resulting status."""
        await self.ensure_commands()
        if target not in self.selectable_sources():
            return False
        current = await self.source()
        if current is None:
            return False
        if target in ("AM", "FM"):
            return await self._select_band(target, current, send_code)
        if current == target:
            return True
        code = self.direct_source_code(target)
        if not code or not await send_code(code):
            return False
        # The receiver may take time to switch. Never send another key here.
        matches = 0
        for _ in range(12):
            await asyncio.sleep(1)
            if await self.source() == target:
                matches += 1
                if matches >= 2:
                    return True
            else:
                matches = 0
        return False
