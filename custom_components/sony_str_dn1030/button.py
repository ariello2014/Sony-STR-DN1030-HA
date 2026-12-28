"""Button platform for Sony STR-DN1030 mute command."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import SonyAvrClient
from .const import DOMAIN

async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up mute button for Sony STR-DN1030."""
    client: SonyAvrClient = hass.data[DOMAIN][entry.entry_id]
    device_name = entry.data.get(CONF_NAME) or "Sony STR-DN1030"
    host = entry.data[CONF_HOST]
    async_add_entities([SonyStrDn1030MuteButton(client, entry.entry_id, device_name, host)])

class SonyStrDn1030MuteButton(ButtonEntity):
    """Mute toggle button using verified IRCC code."""
    _attr_has_entity_name = True
    _attr_name = "Mute"

    def __init__(self, client: SonyAvrClient, entry_id: str, device_name: str, host: str) -> None:
        self._client = client
        self._attr_unique_id = f"{entry_id}_button_mute"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry_id)},
            "name": device_name,
            "manufacturer": "Sony",
            "model": "STR-DN1030",
            "configuration_url": f"http://{host}:8080",
        }

    async def async_press(self) -> None:
        """Send IRCC mute toggle."""
        await self._client.async_send_command("mute")
