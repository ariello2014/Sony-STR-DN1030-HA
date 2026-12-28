"""Sony STR-DN1030 Home Assistant integration."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging
import re
import xml.etree.ElementTree as ET

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import aiohttp_client
from homeassistant.helpers.typing import ConfigType

from .const import (
    AV_TRANSPORT_PATH,
    AV_TRANSPORT_SERVICE,
    DEFAULT_PORT,
    DOMAIN,
    IRCC_COMMANDS,
    IRCC_CONTROL_PATH,
    IRCC_SERVICE,
    RENDERING_CONTROL_PATH,
    RENDERING_CONTROL_SERVICE,
)

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[str] = ["media_player"]


@dataclass
class ReceiverState:
    """Current polled state of the Sony STR-DN1030."""

    available: bool = False
    power_on: bool = False
    volume: float | None = None
    muted: bool | None = None
    source: str | None = None


class SonyAvrClient:
    """Async UPnP + IRCC-IP client for Sony STR-DN1030."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        port: int = DEFAULT_PORT,
        timeout: float = 5.0,
    ) -> None:
        self._session = session
        self._host = host
        self._port = port
        self._timeout = timeout

    @staticmethod
    def _envelope(service: str, action: str, inner_xml: str) -> str:
        return (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
            's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">'
            f'<s:Body><u:{action} xmlns:u="{service}">'
            f"{inner_xml}"
            f"</u:{action}></s:Body></s:Envelope>"
        )

    async def _post_soap(
        self,
        path: str,
        service: str,
        action: str,
        inner_xml: str = "",
    ) -> tuple[int, str]:
        url = f"http://{self._host}:{self._port}{path}"
        headers = {
            "Content-Type": 'text/xml; charset="utf-8"',
            "soapaction": f'"{service}#{action}"',
        }
        payload = self._envelope(service, action, inner_xml)
        try:
            async with self._session.post(
                url,
                data=payload.encode("utf-8"),
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=self._timeout),
            ) as resp:
                text = await resp.text(errors="replace")
                if resp.status >= 400:
                    _LOGGER.debug(
                        "SOAP %s#%s -> HTTP %s: %s",
                        service,
                        action,
                        resp.status,
                        text[:300],
                    )
                return resp.status, text
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            _LOGGER.debug("SOAP %s#%s connection error: %s", service, action, err)
            return 0, ""

    async def async_send_ircc_code(self, code: str) -> bool:
        """Send a raw base64 IRCC key code over X_SendIRCC."""
        status, text = await self._post_soap(
            IRCC_CONTROL_PATH,
            IRCC_SERVICE,
            "X_SendIRCC",
            f"<IRCCCode>{code}</IRCCCode>",
        )
        if status == 200:
            return True
        if "802" in text:
            _LOGGER.warning(
                "Receiver rejected IRCC code %s with UPnP error 802", code
            )
        return False

    async def async_send_command(self, command: str) -> bool:
        """Send a named command from IRCC_COMMANDS."""
        code = IRCC_COMMANDS.get(command)
        if not code:
            _LOGGER.warning("Unsupported IRCC command for STR-DN1030: %s", command)
            return False
        return await self.async_send_ircc_code(code)

    async def async_set_volume(self, level_0_100: int) -> bool:
        """Set master volume (0..100) via RenderingControl."""
        clamped = max(0, min(100, int(level_0_100)))
        status, _ = await self._post_soap(
            RENDERING_CONTROL_PATH,
            RENDERING_CONTROL_SERVICE,
            "SetVolume",
            (
                "<InstanceID>0</InstanceID>"
                "<Channel>Master</Channel>"
                f"<DesiredVolume>{clamped}</DesiredVolume>"
            ),
        )
        return status == 200

    async def async_set_mute(self, mute: bool) -> bool:
        """Set mute via RenderingControl, with IRCC mute toggle fallback."""
        desired = "1" if mute else "0"
        status, _ = await self._post_soap(
            RENDERING_CONTROL_PATH,
            RENDERING_CONTROL_SERVICE,
            "SetMute",
            (
                "<InstanceID>0</InstanceID>"
                "<Channel>Master</Channel>"
                f"<DesiredMute>{desired}</DesiredMute>"
            ),
        )
        if status == 200:
            return True
        return await self.async_send_command("mute")

    async def async_poll_state(self) -> ReceiverState:
        """Poll basic UPnP state without wedging control endpoints."""
        state = ReceiverState(available=False, power_on=False)

        vol_status, vol_xml = await self._post_soap(
            RENDERING_CONTROL_PATH,
            RENDERING_CONTROL_SERVICE,
            "GetVolume",
            "<InstanceID>0</InstanceID><Channel>Master</Channel>",
        )
        if vol_status == 200:
            state.available = True
            state.power_on = True
            match = re.search(r"<CurrentVolume>(\d+)</CurrentVolume>", vol_xml)
            if match:
                state.volume = max(0.0, min(1.0, int(match.group(1)) / 100.0))

        mute_status, mute_xml = await self._post_soap(
            RENDERING_CONTROL_PATH,
            RENDERING_CONTROL_SERVICE,
            "GetMute",
            "<InstanceID>0</InstanceID><Channel>Master</Channel>",
        )
        if mute_status == 200:
            state.available = True
            state.power_on = True
            match = re.search(
                r"<CurrentMute>(1|0|true|false)</CurrentMute>",
                mute_xml,
                re.IGNORECASE,
            )
            if match:
                state.muted = match.group(1).lower() in ("1", "true")

        transport_status, transport_xml = await self._post_soap(
            AV_TRANSPORT_PATH,
            AV_TRANSPORT_SERVICE,
            "GetPositionInfo",
            "<InstanceID>0</InstanceID>",
        )
        if transport_status == 200 and transport_xml:
            try:
                root = ET.fromstring(transport_xml)
                meta = root.findtext(".//TrackMetaData") or ""
                title_match = re.search(r"<dc:title>([^<]+)</dc:title>", meta)
                if title_match:
                    state.source = title_match.group(1).strip()
            except ET.ParseError:
                pass

        return state


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up domain-level services."""

    async def _handle_send_command(call: ServiceCall) -> None:
        command = call.data["command"]
        entries = hass.data.get(DOMAIN, {})
        for client in entries.values():
            if isinstance(client, SonyAvrClient):
                await client.async_send_command(command)

    hass.services.async_register(DOMAIN, "send_command", _handle_send_command)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Sony STR-DN1030 from a config entry."""
    session = aiohttp_client.async_get_clientsession(hass)
    client = SonyAvrClient(
        session=session,
        host=entry.data[CONF_HOST],
        port=entry.data.get(CONF_PORT, DEFAULT_PORT),
    )

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = client
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unload_ok
