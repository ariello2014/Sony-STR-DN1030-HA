"""Sony STR-DN1030 Home Assistant integration."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging
import re

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import aiohttp_client
from homeassistant.helpers.typing import ConfigType

from .cers import CersClient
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

PLATFORMS: list[str] = ["number", "select", "switch", "button"]


@dataclass
class ReceiverState:
    """Current polled state of the Sony STR-DN1030."""

    available: bool = False
    power_on: bool = False
    volume: float | None = None
    muted: bool | None = None
    source: str | None = None
    transport_state: str | None = None
    transport_uri: str | None = None


class SonyAvrClient:
    """Async UPnP + IRCC-IP client for Sony STR-DN1030."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        port: int = DEFAULT_PORT,
        timeout: float = 5.0,
        entry_id: str = "sony-str-dn1030",
    ) -> None:
        self._session = session
        self._host = host
        self._port = port
        self._timeout = timeout
        self.cers = CersClient(session, host, port, entry_id, timeout)
        self._source_lock = asyncio.Lock()
        self.mute_read_status = "not yet read"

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
            **self.cers.headers,
            "Content-Type": 'text/xml; charset="utf-8"',
            "soapaction": f'"{service}#{action}"',
        }
        payload = self._envelope(service, action, inner_xml)
        # Reads and explicit setters are safe to retry after a broken connection.
        attempts = 2 if action in ("GetVolume", "GetMute", "SetVolume", "SetMute") else 1
        for attempt in range(attempts):
            try:
                async with self.cers.request_slot():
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
                                service, action, resp.status, text[:300],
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
        await self.cers.ensure_commands()
        discovered = {"power_toggle": "STR:PowerMain", "volume_up": "VolumeUp",
                      "volume_down": "VolumeDown", "mute": "Mute"}
        code = self.cers.commands.get(discovered.get(command, "")) or IRCC_COMMANDS.get(command)
        if not code:
            _LOGGER.warning("Unsupported IRCC command for STR-DN1030: %s", command)
            return False
        return await self.async_send_ircc_code(code)

    async def async_select_source(self, target: str) -> bool:
        """Step through inputs using receiver-reported commands and status."""
        if self._source_lock.locked():
            return False
        async with self._source_lock:
            return await self.cers.select_source(target, self.async_send_ircc_code)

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

    async def async_get_mute(self) -> bool | None:
        """Read the receiver's actual master mute state."""
        status, xml = await self._post_soap(
            RENDERING_CONTROL_PATH, RENDERING_CONTROL_SERVICE, "GetMute",
            "<InstanceID>0</InstanceID><Channel>Master</Channel>",
        )
        if status != 200:
            self.mute_read_status = f"GetMute HTTP {status}" if status else "GetMute connection error"
            return None
        match = re.search(r"<(?:\w+:)?CurrentMute>(1|0|true|false)</(?:\w+:)?CurrentMute>", xml, re.IGNORECASE)
        self.mute_read_status = "GetMute OK" if match else "GetMute missing CurrentMute"
        return match.group(1).lower() in ("1", "true") if match else None

    async def async_set_mute(self, mute: bool) -> bool:
        """Set the requested mute state and verify it with paced reads."""
        current = await self.async_get_mute()
        if current is mute:
            return True
        desired = "1" if mute else "0"
        status, _ = await self._post_soap(
            RENDERING_CONTROL_PATH, RENDERING_CONTROL_SERVICE, "SetMute",
            "<InstanceID>0</InstanceID><Channel>Master</Channel>"
            f"<DesiredMute>{desired}</DesiredMute>",
        )
        actual = await self.async_get_mute()
        if actual is mute:
            return True
        if status == 200 and actual is None:
            # Sony accepted the command. A later successful poll reconciles it.
            return True
        # The receiver advertises separate on/off keys. Never use a toggle
        # after an ambiguous response, which could undo a successful command.
        await self.cers.ensure_commands()
        code = self.cers.commands.get("MuteOn" if mute else "MuteOff")
        if not code or not await self.async_send_ircc_code(code):
            return False
        actual = await self.async_get_mute()
        return actual is mute or actual is None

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

        state.muted = await self.async_get_mute()
        if state.muted is not None:
            state.available = True
            state.power_on = True

        status, xml = await self._post_soap(
            AV_TRANSPORT_PATH, AV_TRANSPORT_SERVICE, "GetTransportInfo",
            "<InstanceID>0</InstanceID>",
        )
        if status == 200:
            match = re.search(
                r"<(?:\w+:)?CurrentTransportState>([^<]+)</(?:\w+:)?CurrentTransportState>",
                xml,
            )
            state.transport_state = match.group(1).strip() if match else None

        status, xml = await self._post_soap(
            AV_TRANSPORT_PATH, AV_TRANSPORT_SERVICE, "GetMediaInfo",
            "<InstanceID>0</InstanceID>",
        )
        if status == 200:
            match = re.search(r"<(?:\w+:)?CurrentURI>([^<]*)</(?:\w+:)?CurrentURI>", xml)
            state.transport_uri = match.group(1).strip() if match else None

        state.source = await self.cers.source()
        if state.source is not None:
            state.available = True
            state.power_on = True
        return state


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up domain-level services."""

    async def _handle_send_command(call: ServiceCall) -> None:
        command = call.data["command"]
        entries = hass.data.get(DOMAIN, {})
        for client in entries.values():
            if isinstance(client, SonyAvrClient):
                await client.async_send_command(command)

    async def _handle_register(call: ServiceCall) -> None:
        from homeassistant.exceptions import HomeAssistantError

        entries = hass.data.get(DOMAIN, {})
        entry_id = call.data.get("entry_id")
        if entry_id is None and len(entries) == 1:
            client = next(iter(entries.values()))
        else:
            client = entries.get(entry_id)
        if not isinstance(client, SonyAvrClient):
            raise HomeAssistantError("Unknown Sony config entry ID")
        if not await client.cers.register():
            raise HomeAssistantError(
                client.cers.registration_error
                + ". Enable Media Remote Device Registration on the receiver and retry."
            )

    async def _handle_set_mute(call: ServiceCall) -> None:
        from homeassistant.exceptions import HomeAssistantError

        entries = hass.data.get(DOMAIN, {})
        entry_id = call.data.get("entry_id")
        if entry_id is None and len(entries) == 1:
            client = next(iter(entries.values()))
        else:
            client = entries.get(entry_id)
        if not isinstance(client, SonyAvrClient):
            raise HomeAssistantError("Unknown Sony config entry ID")
        await client.coordinator.async_set_mute(bool(call.data["mute"]))

    async def _handle_volume_step(call: ServiceCall) -> None:
        from homeassistant.exceptions import HomeAssistantError

        entries = hass.data.get(DOMAIN, {})
        entry_id = call.data.get("entry_id")
        client = next(iter(entries.values())) if entry_id is None and len(entries) == 1 else entries.get(entry_id)
        if not isinstance(client, SonyAvrClient):
            raise HomeAssistantError("Unknown Sony config entry ID")
        direction = call.data.get("direction")
        if direction not in ("up", "down"):
            raise HomeAssistantError("Direction must be up or down")
        await client.coordinator.async_volume_step(direction)

    import voluptuous as vol
    from homeassistant.helpers import config_validation as cv

    hass.services.async_register(DOMAIN, "set_mute", _handle_set_mute, schema=vol.Schema({
        vol.Required("mute"): cv.boolean, vol.Optional("entry_id"): cv.string,
    }))
    hass.services.async_register(DOMAIN, "volume_step", _handle_volume_step, schema=vol.Schema({
        vol.Required("direction"): vol.In(("up", "down")), vol.Optional("entry_id"): cv.string,
    }))
    hass.services.async_register(DOMAIN, "send_command", _handle_send_command)
    hass.services.async_register(DOMAIN, "register_receiver", _handle_register)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Sony STR-DN1030 from a config entry."""
    session = aiohttp_client.async_get_clientsession(hass)
    client = SonyAvrClient(
        session=session,
        host=entry.data[CONF_HOST],
        port=entry.data.get(CONF_PORT, DEFAULT_PORT),
        entry_id=entry.entry_id,
    )

    from .coordinator import SonyCoordinator
    from homeassistant.helpers import entity_registry as er

    client.coordinator = SonyCoordinator(hass, client, entry)
    await client.coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = client
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Remove the obsolete media player registry entry after the new platforms load.
    registry = er.async_get(hass)
    old_id = registry.async_get_entity_id(
        "media_player", DOMAIN, f"{entry.entry_id}_media_player"
    )
    if old_id is not None:
        registry.async_remove(old_id)
    # The European receiver has no Bluetooth input. Remove its obsolete button.
    bluetooth_id = registry.async_get_entity_id(
        "button", DOMAIN, f"{entry.entry_id}_button_bluetooth"
    )
    if bluetooth_id is not None:
        registry.async_remove(bluetooth_id)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unload_ok
