"""Shared polling and controls for Sony receiver entities."""
from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
import logging

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from . import ReceiverState, SonyAvrClient
from .mute import confirm_mute_state

_LOGGER = logging.getLogger(__name__)


class SonyCoordinator(DataUpdateCoordinator[ReceiverState]):
    """Share one paced poll between all controls."""

    def __init__(self, hass, client: SonyAvrClient, entry) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name="Sony STR-DN1030",
            update_interval=timedelta(seconds=30),
        )
        self.client = client
        self.control_lock = asyncio.Lock()
        self._revision = 0

    async def _async_update_data(self) -> ReceiverState:
        revision = self._revision
        previous = self.data
        state = await self.client.async_poll_state()
        state.muted = await confirm_mute_state(
            previous.muted if previous else None,
            state.muted, self.client.async_get_mute,
        )
        # A control may have changed state during the poll.
        if revision != self._revision and self.data is not None:
            return self.data
        return state

    def update_fields(self, **fields) -> None:
        """Publish a successful control action immediately."""
        self._revision += 1
        self.async_set_updated_data(replace(self.data or ReceiverState(), **fields))

    async def async_set_mute(self, mute: bool) -> None:
        async with self.control_lock:
            if not await self.client.async_set_mute(mute):
                raise HomeAssistantError("Could not verify Sony mute state")
            self.update_fields(muted=mute)

    async def async_set_level(self, level: int) -> None:
        """Zero mutes; a positive value sets volume and unmutes."""
        async with self.control_lock:
            if level <= 0:
                if not await self.client.async_set_mute(True):
                    raise HomeAssistantError("Could not verify Sony mute state")
                self.update_fields(muted=True)
                return
            if not await self.client.async_set_volume(level):
                raise HomeAssistantError("Could not set Sony volume")
            self.update_fields(volume=level / 100)
            if self.data.muted is not False:
                if not await self.client.async_set_mute(False):
                    raise HomeAssistantError("Volume set, but unmute could not be verified")
                self.update_fields(muted=False)

    async def async_select_input(self, source: str) -> None:
        async with self.control_lock:
            if not await self.client.async_select_source(source):
                raise HomeAssistantError("Sony input selection could not be verified")
            self.update_fields(source=source)

    async def async_power_toggle(self) -> None:
        async with self.control_lock:
            if not await self.client.async_send_command("power_toggle"):
                raise HomeAssistantError("Sony power command failed")

    async def async_volume_step(self, direction: str) -> None:
        async with self.control_lock:
            if not await self.client.async_send_command(f"volume_{direction}"):
                raise HomeAssistantError("Sony volume command failed")
        await self.async_refresh()
