"""Button controls for Sony STR-DN1030."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import SonyAvrClient
from .const import DOMAIN

# Commands are looked up in the receiver's own CERS command list.
BUTTONS = (
    ("sound_field_next", "Sound Field +", "STR:SFPlus", "mdi:surround-sound"),
    ("sound_field_previous", "Sound Field -", "STR:SFMinus", "mdi:surround-sound"),
    ("sound_optimizer", "Sound Optimizer toggle", "STR:SOptimizer", "mdi:tune"),
    ("auto_volume", "Auto Volume toggle", "STR:AutoVolume", "mdi:volume-equal"),
    ("radio_next", "Radio preset +", "STR:PresetMainUp", "mdi:skip-next"),
    ("radio_previous", "Radio preset -", "STR:PresetMainDown", "mdi:skip-previous"),
    ("bluetooth", "Bluetooth", "STR:BLUETOOTH", "mdi:bluetooth"),
    ("play", "Odtwarzaj", "Play", "mdi:play"),
    ("pause", "Pauza", "Pause", "mdi:pause"),
    ("stop", "Stop", "Stop", "mdi:stop"),
    ("next_track", "Następny utwór", "Next", "mdi:skip-next"),
    ("previous_track", "Poprzedni utwór", "Prev", "mdi:skip-previous"),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up receiver buttons."""
    client: SonyAvrClient = hass.data[DOMAIN][entry.entry_id]
    name = entry.data.get(CONF_NAME) or "Sony STR-DN1030"
    host = entry.data[CONF_HOST]
    await client.cers.ensure_commands()
    async_add_entities(
        [SonyStrDn1030CommandButton(client, entry.entry_id, name, host, *spec)
         for spec in BUTTONS]
    )


class SonyStrDn1030CommandButton(ButtonEntity):
    """Send an advertised receiver command."""

    _attr_has_entity_name = True

    def __init__(
        self, client: SonyAvrClient, entry_id: str, device_name: str,
        host: str, key: str, name: str, command: str, icon: str,
    ) -> None:
        self._client = client
        self._command = command
        self._attr_unique_id = f"{entry_id}_button_{key}"
        self._attr_name = name
        self._attr_icon = icon
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry_id)},
            "name": device_name,
            "manufacturer": "Sony",
            "model": "STR-DN1030",
            "configuration_url": f"http://{host}:8080",
        }

    @property
    def available(self) -> bool:
        """Only enable commands advertised by the receiver."""
        return bool(self._client.cers.commands.get(self._command))

    async def async_update(self) -> None:
        """Refresh capabilities after registration."""
        await self._client.cers.ensure_commands()

    async def async_press(self) -> None:
        """Send the command once."""
        async with self._client.coordinator.control_lock:
            code = self._client.cers.commands.get(self._command)
            if not code or not await self._client.async_send_ircc_code(code):
                raise HomeAssistantError(f"Sony command failed: {self._command}")
