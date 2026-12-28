"""Volume control for the Sony receiver."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import SonyControlEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    client = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([SonyVolume(client.coordinator, entry, "volume", "Głośność")])


class SonyVolume(SonyControlEntity, NumberEntity):
    """Volume percentage, with zero representing mute."""

    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "%"
    _attr_mode = NumberMode.SLIDER

    @property
    def native_value(self) -> float | None:
        state = self.coordinator.data
        if state.muted is True:
            return 0
        return round(state.volume * 100) if state.volume is not None else None

    @property
    def icon(self) -> str:
        return "mdi:volume-off" if self.coordinator.data.muted else "mdi:volume-high"

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.data.available and self.coordinator.data.volume is not None

    @property
    def extra_state_attributes(self):
        return {"muted": self.coordinator.data.muted}

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_level(max(0, min(100, round(value))))
