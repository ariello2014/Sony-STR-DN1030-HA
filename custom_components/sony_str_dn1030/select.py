"""Input selection for the Sony receiver."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import SonyControlEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    client = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([SonySource(client.coordinator, entry, "source", "Źródło")])


class SonySource(SonyControlEntity, SelectEntity):
    _attr_icon = "mdi:audio-input-stereo-minijack"

    @property
    def options(self) -> list[str]:
        return self.coordinator.client.cers.selectable_sources()

    @property
    def current_option(self) -> str | None:
        source = self.coordinator.data.source
        return source if source in self.options else None

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.data.available and bool(self.options)

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_select_input(option)
