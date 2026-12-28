DOMAIN = "sony_str_dn1030"

CONF_HOST = "host"
CONF_PORT = "port"

DEFAULT_PORT = 8080
IRCC_CONTROL_URL = "/upnp/control/IRCC"
RENDERING_CONTROL_URL = "/RenderingControl/ctrl"
AVTRANSPORT_CONTROL_URL = "/AVTransport/ctrl"

IRCC_COMMANDS = {
    "power": "AAAAAQAAAAEAAAAVAw==",
    "power_on": "AAAAAQAAAAEAAAAuAw==",
    "power_off": "AAAAAQAAAAEAAAAvAw==",
    "volume_up": "AAAAAQAAAAEAAAASAw==",
    "volume_down": "AAAAAQAAAAEAAAATAw==",
    "mute": "AAAAAQAAAAEAAAAUAw==",
    "source_bd_dvd": "AAAAAgAAAKQAAAAWAw==",
    "source_game": "AAAAAgAAAKQAAAAbAw==",
    "source_sat_catv": "AAAAAgAAAKQAAAAYAw==",
    "source_video1": "AAAAAgAAAKQAAAAZAw==",
    "source_tv": "AAAAAQAAAAEAAAAkAw==",
    "source_sacd_cd": "AAAAAgAAAKQAAAAeAw==",
    "source_tuner": "AAAAAQAAAAEAAAAgAw==",
    "source_usb": "AAAAAgAAAKQAAAAhAw==",
    "source_home_network": "AAAAAgAAAKQAAAAiAw==",
    "home": "AAAAAQAAAAEAAABgAw==",
    "options": "AAAAAgAAAJcAAAA2Aw==",
    "display": "AAAAAQAAAAEAAAA6Aw==",
    "return": "AAAAAgAAAJcAAAAjAw==",
    "up": "AAAAAQAAAAEAAAB0Aw==",
    "down": "AAAAAQAAAAEAAAB1Aw==",
    "left": "AAAAAQAAAAEAAAA0Aw==",
    "right": "AAAAAQAAAAEAAAAzAw==",
    "confirm": "AAAAAQAAAAEAAABlAw==",
    "play": "AAAAAgAAAJcAAAAaAw==",
    "pause": "AAAAAgAAAJcAAAAZAw==",
    "stop": "AAAAAgAAAJcAAAAYAw==",
    "next": "AAAAAgAAAJcAAAA9Aw==",
    "prev": "AAAAAgAAAJcAAAA8Aw==",
    "sound_field_2ch": "AAAAAgAAAKQAAAAwAw==",
    "sound_field_movie": "AAAAAgAAAKQAAAAyAw==",
    "sound_field_music": "AAAAAgAAAKQAAAAzAw==",
    "sound_field_direct": "AAAAAgAAAKQAAAA1Aw==",
    "sound_field_multi": "AAAAAgAAAKQAAAA2Aw==",
    "preset_up": "AAAAAQAAAAEAAAAQAw==",
    "preset_down": "AAAAAQAAAAEAAAARAw==",
    "tuning_up": "AAAAAQAAAAEAAAA5Aw==",
    "tuning_down": "AAAAAQAAAAEAAAA4Aw==",
}

SOURCES = {
    "BD/DVD": "source_bd_dvd",
    "GAME": "source_game",
    "SAT/CATV": "source_sat_catv",
    "VIDEO 1": "source_video1",
    "TV": "source_tv",
    "SACD/CD": "source_sacd_cd",
    "TUNER": "source_tuner",
    "USB": "source_usb",
    "Home Network": "source_home_network",
}
