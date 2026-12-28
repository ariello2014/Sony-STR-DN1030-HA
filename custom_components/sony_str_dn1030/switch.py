"""Power switch for the Sony receiver."""
from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN
from .entity import SonyControlEntity
from .power import tuner_power_hint


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    client = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([SonyPower(client.coordinator, entry, "power", "Zasilanie")])


class SonyPower(SonyControlEntity, SwitchEntity, RestoreEntity):
    """Track power using the receiver's toggle command.

    Tuner transport provides a power hint. Other inputs remain assumed.
    """

    _attr_assumed_state = True
    _attr_icon = "mdi:power"
    _attr_should_poll = False

    def __init__(self, coordinator, entry, key, name):
        super().__init__(coordinator, entry, key, name)
        self._power = None
        self._tuner_seen = False
        self._last_command = 0.0
        self._power_lock = asyncio.Lock()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        hint = self._power_hint()
        if hint is not None:
            self._power = hint
        elif last and last.state in ("on", "off"):
            self._power = last.state == "on"
        elif self.coordinator.data.source is not None:
            self._power = True

    def _power_hint(self) -> bool | None:
        state = self.coordinator.data
        hint, self._tuner_seen = tuner_power_hint(
            state.transport_state, state.transport_uri, self._tuner_seen
        )
        return hint

    def _handle_coordinator_update(self) -> None:
        """Reconcile power only when the tuner transport gives a hint."""
        hint = self._power_hint()
        if hint is not None and time.monotonic() - self._last_command > 8:
            self._power = hint
        super()._handle_coordinator_update()

    @property
    def available(self) -> bool:
        # Keep the switch usable for waking a receiver in network standby.
        return True

    @property
    def is_on(self) -> bool | None:
        return self._power

    async def async_turn_on(self, **kwargs) -> None:
        async with self._power_lock:
            if self._power is not True:
                await self.coordinator.async_power_toggle()
                self._last_command = time.monotonic()
                self._power = True
                self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        async with self._power_lock:
            if self._power is not False:
                await self.coordinator.async_power_toggle()
                self._last_command = time.monotonic()
                self._power = False
                self.async_write_ha_state()
