from homeassistant.components.media_player import (
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from .const import DOMAIN, SOURCES


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    client = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([SonySTRDN1030MediaPlayer(client, entry.entry_id)], update_before_add=True)


class SonySTRDN1030MediaPlayer(MediaPlayerEntity):
    _attr_name = "Sony STR-DN1030"
    _attr_supported_features = (
        MediaPlayerEntityFeature.TURN_ON
        | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.VOLUME_STEP
        | MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.VOLUME_MUTE
        | MediaPlayerEntityFeature.SELECT_SOURCE
        | MediaPlayerEntityFeature.PLAY
        | MediaPlayerEntityFeature.PAUSE
        | MediaPlayerEntityFeature.STOP
        | MediaPlayerEntityFeature.NEXT_TRACK
        | MediaPlayerEntityFeature.PREVIOUS_TRACK
    )

    def __init__(self, client, entry_id: str):
        self._client = client
        self._attr_unique_id = f"{entry_id}_media_player"
        self._attr_state = MediaPlayerState.OFF
        self._attr_source = None
        self._attr_source_list = list(SOURCES.keys())
        self._attr_is_volume_muted = False
        self._attr_volume_level = None

    async def async_update(self) -> None:
        vol = await self._client.get_volume()
        status = await self._client.get_ircc_status()
        transport = await self._client.get_transport_state()

        if vol is not None:
            self._attr_volume_level = vol / 100.0
            self._attr_state = MediaPlayerState.PLAYING if transport == "PLAYING" else MediaPlayerState.ON
        elif status:
            self._attr_state = MediaPlayerState.ON
        else:
            self._attr_state = MediaPlayerState.OFF
            return

        mute = await self._client.get_mute()
        if mute is not None:
            self._attr_is_volume_muted = mute

    async def async_turn_on(self) -> None:
        if await self._client.send_command("power_on"):
            self._attr_state = MediaPlayerState.ON
            self.async_write_ha_state()

    async def async_turn_off(self) -> None:
        if await self._client.send_command("power_off"):
            self._attr_state = MediaPlayerState.OFF
            self.async_write_ha_state()

    async def async_set_volume_level(self, volume: float) -> None:
        if await self._client.set_volume(round(volume * 100)):
            self._attr_volume_level = volume
            self.async_write_ha_state()

    async def async_volume_up(self) -> None:
        await self._client.send_command("volume_up")

    async def async_volume_down(self) -> None:
        await self._client.send_command("volume_down")

    async def async_mute_volume(self, mute: bool) -> None:
        if await self._client.set_mute(mute):
            self._attr_is_volume_muted = mute
            self.async_write_ha_state()

    async def async_select_source(self, source: str) -> None:
        cmd = SOURCES.get(source)
        if cmd and await self._client.send_command(cmd):
            self._attr_source = source
            self.async_write_ha_state()

    async def async_media_play(self) -> None:
        await self._client.send_command("play")

    async def async_media_pause(self) -> None:
        await self._client.send_command("pause")

    async def async_media_stop(self) -> None:
        await self._client.send_command("stop")

    async def async_media_next_track(self) -> None:
        await self._client.send_command("next")

    async def async_media_previous_track(self) -> None:
        await self._client.send_command("prev")
