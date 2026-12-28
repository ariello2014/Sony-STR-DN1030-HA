"""Media player platform for Sony STR-DN1030."""

from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.components.media_player import (
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ReceiverState, SonyAvrClient
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(seconds=15)

SOURCE_LIST: list[str] = [
    "BD",
    "DVD",
    "GAME",
    "SAT/CATV",
    "VIDEO",
    "TV",
    "SA-CD/CD",
    "TUNER",
    "USB",
    "AirPlay",
    "HOME NETWORK",
    "SEN",
    "BLUETOOTH",
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Sony STR-DN1030 media player."""
    client: SonyAvrClient = hass.data[DOMAIN][entry.entry_id]
    name = entry.data.get(CONF_NAME) or "Sony STR-DN1030"
    async_add_entities(
        [SonyStrDn1030MediaPlayer(client, entry.entry_id, name, entry.data[CONF_HOST])]
    )


class SonyStrDn1030MediaPlayer(MediaPlayerEntity):
    """Representation of a Sony STR-DN1030 AV receiver."""

    _attr_has_entity_name = True
    _attr_name = None

    def __init__(
        self,
        client: SonyAvrClient,
        entry_id: str,
        device_name: str,
        host: str,
    ) -> None:
        self._client = client
        self._attr_unique_id = f"{entry_id}_media_player"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry_id)},
            "name": device_name,
            "manufacturer": "Sony",
            "model": "STR-DN1030",
            "configuration_url": f"http://{host}:8080",
        }
        self._state = ReceiverState()

    @property
    def supported_features(self) -> MediaPlayerEntityFeature:
        return (
            MediaPlayerEntityFeature.TURN_ON
            | MediaPlayerEntityFeature.TURN_OFF
            | MediaPlayerEntityFeature.VOLUME_STEP
            | MediaPlayerEntityFeature.VOLUME_SET
            | MediaPlayerEntityFeature.VOLUME_MUTE
            | MediaPlayerEntityFeature.SELECT_SOURCE
        )

    @property
    def available(self) -> bool:
        return self._state.available

    @property
    def state(self) -> MediaPlayerState:
        if not self._state.available:
            return MediaPlayerState.OFF
        return MediaPlayerState.ON if self._state.power_on else MediaPlayerState.STANDBY

    @property
    def volume_level(self) -> float | None:
        return self._state.volume

    @property
    def is_volume_muted(self) -> bool | None:
        return self._state.muted

    @property
    def source(self) -> str | None:
        return self._state.source

    @property
    def source_list(self) -> list[str]:
        return SOURCE_LIST

    async def async_update(self) -> None:
        """Fetch latest state from the receiver."""
        self._state = await self._client.async_poll_state()

    async def async_turn_on(self) -> None:
        """Toggle power on via IRCC."""
        await self._client.async_send_command("power_toggle")
        await self.async_update()

    async def async_turn_off(self) -> None:
        """Toggle power off via IRCC."""
        await self._client.async_send_command("power_toggle")
        await self.async_update()

    async def async_volume_up(self) -> None:
        """Step volume up via IRCC."""
        await self._client.async_send_command("volume_up")
        await self.async_update()

    async def async_volume_down(self) -> None:
        """Step volume down via IRCC."""
        await self._client.async_send_command("volume_down")
        await self.async_update()

    async def async_set_volume_level(self, volume: float) -> None:
        """Set volume level (0.0 - 1.0)."""
        await self._client.async_set_volume(round(volume * 100))
        await self.async_update()

    async def async_mute_volume(self, mute: bool) -> None:
        """Mute or unmute the receiver."""
        await self._client.async_set_mute(mute)
        await self.async_update()

async def async_select_source(self, source: str) -> None:
    """Select input source via best-effort IRCC fallback."""
    mapping = {
        "HOME NETWORK": "home",
        "BD": "num1",
        "DVD": "num2",
        "GAME": "num3",
        "SAT/CATV": "num4",
        "TV": "num5",
        "TUNER": "num6",
        "USB": "num7",
        "BLUETOOTH": "num8",
    }
    command = mapping.get(source)
    if command:
        await self._client.async_send_command(command)
    await self.async_update()
