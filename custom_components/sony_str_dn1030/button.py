from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from .const import DOMAIN

EXTRA_BUTTONS = {
    "Sound Field: 2ch Stereo": "sound_field_2ch",
    "Sound Field: Movie": "sound_field_movie",
    "Sound Field: Music": "sound_field_music",
    "Sound Field: Direct": "sound_field_direct",
    "Sound Field: Multi St.": "sound_field_multi",
    "Menu: Home": "home",
    "Menu: Options": "options",
    "Menu: Display": "display",
    "Menu: Return": "return",
    "Menu: Up": "up",
    "Menu: Down": "down",
    "Menu: Left": "left",
    "Menu: Right": "right",
    "Menu: Confirm": "confirm",
    "Tuner: Preset +": "preset_up",
    "Tuner: Preset -": "preset_down",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    client = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [SonySTRDN1030Button(client, entry.entry_id, name, cmd) for name, cmd in EXTRA_BUTTONS.items()]
    )


class SonySTRDN1030Button(ButtonEntity):
    def __init__(self, client, entry_id: str, name: str, command: str):
        self._client = client
        self._command = command
        self._attr_name = f"Sony DN1030 {name}"
        self._attr_unique_id = f"{entry_id}_btn_{command}"

    async def async_press(self) -> None:
        await self._client.send_command(self._command)
