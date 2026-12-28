"""Constants for Sony STR-DN1030 integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "sony_str_dn1030"

DEFAULT_PORT: Final = 8080
IRCC_CONTROL_PATH: Final = "/upnp/control/IRCC"
RENDERING_CONTROL_PATH: Final = "/RenderingControl/ctrl"
AV_TRANSPORT_PATH: Final = "/AVTransport/ctrl"

IRCC_SERVICE: Final = "urn:schemas-sony-com:service:IRCC:1"
RENDERING_CONTROL_SERVICE: Final = "urn:schemas-upnp-org:service:RenderingControl:1"
AV_TRANSPORT_SERVICE: Final = "urn:schemas-upnp-org:service:AVTransport:1"

IRCC_COMMANDS: Final[dict[str, str]] = {
    "power_toggle": "AAAAAgAAADAAAAAVAw==",
    "volume_up": "AAAAAgAAADAAAAASAw==",
    "volume_down": "AAAAAgAAADAAAAATAw==",
    "mute": "AAAAAgAAADAAAAAUAw==",
    "home": "AAAAAgAAADAAAABTAw==",
    "num0": "AAAAAgAAADAAAAAAAw==",
    "num1": "AAAAAgAAADAAAAABAw==",
    "num2": "AAAAAgAAADAAAAACAw==",
    "num3": "AAAAAgAAADAAAAADAw==",
    "num4": "AAAAAgAAADAAAAAEAw==",
    "num5": "AAAAAgAAADAAAAAFAw==",
    "num6": "AAAAAgAAADAAAAAGAw==",
    "num7": "AAAAAgAAADAAAAAHAw==",
    "num8": "AAAAAgAAADAAAAAIAw==",
    "num9": "AAAAAgAAADAAAAAJAw==",
}

INPUT_CODES: Final[dict[str, str]] = {}
