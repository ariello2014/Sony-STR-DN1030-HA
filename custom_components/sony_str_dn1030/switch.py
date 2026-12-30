"""Power switch for the Sony receiver."""
from __future__ import annotations

import asyncio
import logging
import time

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN
from .entity import SonyControlEntity
from .power import tuner_power_hint

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    client = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        SonyPower(client.coordinator, entry, "power", "Zasilanie"),
        SonyMute(client.coordinator, entry, "mute", "Wyciszenie"),
    ])
    # Only expose Zone 2 when the receiver advertises its power command.
    await client.cers.ensure_commands()
    if client.cers.commands.get("STR:PowerZone2"):
        async_add_entities([SonyZone2Power(client.coordinator, entry, "zone2_power", "Zasilanie Zone 2")])
    _LOGGER.debug("Added Sony switches for entry %s", entry.entry_id)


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
        try:
            last = await self.async_get_last_state()
        except Exception:
            _LOGGER.exception("Could not restore Sony power switch state")
            last = None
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

    @callback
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


class SonyMute(SonyControlEntity, SwitchEntity):
    """Master mute, separate from the volume slider."""

    _attr_icon = "mdi:volume-off"

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.data.muted

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.async_set_mute(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_set_mute(False)


class SonyZone2Power(SonyControlEntity, SwitchEntity, RestoreEntity):
    """Zone 2 has a toggle command but no readable power state."""

    _attr_assumed_state = True
    _attr_icon = "mdi:speaker-multiple"
    _attr_should_poll = False
    _attr_extra_state_attributes = {"zone2_state_revision": 2}

    def __init__(self, coordinator, entry, key, name):
        super().__init__(coordinator, entry, key, name)
        self._zone_power = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last and last.state in ("on", "off"):
            previous = last.state == "on"
            # Releases through 1.6.1 stored the toggle's assumed state in the
            # opposite phase. Flip it once during migration. Revision 2 states
            # already use this class's inverted internal representation.
            if last.attributes.get("zone2_state_revision") == 2:
                self._zone_power = not previous
            else:
                self._zone_power = previous

    @property
    def is_on(self) -> bool | None:
        return None if self._zone_power is None else not self._zone_power

    async def _set_power(self, desired: bool) -> None:
        async with self.coordinator.control_lock:
            if self.is_on is desired:
                return
            client = self.coordinator.client
            code = client.cers.commands.get("STR:PowerZone2")
            if not code:
                raise HomeAssistantError("Sony does not advertise Zone 2 power")
            if not await client.async_send_ircc_code(code):
                # A timeout can occur after the receiver has acted.
                self._zone_power = None
                self.async_write_ha_state()
                raise HomeAssistantError("Zone 2 power command could not be confirmed")
            # PowerZone2 is a toggle. Store the inverse internally so restored
            # legacy states can be migrated while the HA switch reports the
            # requested state after each accepted key press.
            self._zone_power = not desired
            self.async_write_ha_state()

    async def async_turn_on(self, **kwargs) -> None:
        await self._set_power(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set_power(False)
