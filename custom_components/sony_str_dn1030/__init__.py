import logging
import xml.etree.ElementTree as ET
import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from .const import (
    DOMAIN,
    CONF_HOST,
    CONF_PORT,
    DEFAULT_PORT,
    IRCC_COMMANDS,
    IRCC_CONTROL_URL,
    RENDERING_CONTROL_URL,
    AVTRANSPORT_CONTROL_URL,
)

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["media_player", "button"]


class SonySTRDN1030Client:
    """Klient SOAP dla Sony STR-DN1030 (IRCC + X_GetStatus + UPnP)."""

    def __init__(self, host: str, port: int = DEFAULT_PORT):
        self.host = host
        self.port = port
        self.ircc_url = f"http://{host}:{port}{IRCC_CONTROL_URL}"
        self.rendering_url = f"http://{host}:{port}{RENDERING_CONTROL_URL}"
        self.avtransport_url = f"http://{host}:{port}{AVTRANSPORT_CONTROL_URL}"

    async def _post_soap(self, url: str, soap_action: str, body: str) -> str | None:
        headers = {
            "Content-Type": 'text/xml; charset="utf-8"',
            "SOAPACTION": f'"{soap_action}"',
        }
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url,
                    data=body,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as resp:
                    text = await resp.text()
                    if resp.status == 200:
                        return text
                    _LOGGER.debug("SOAP %s -> HTTP %s", soap_action, resp.status)
                    return None
        except Exception as err:
            _LOGGER.debug("SOAP wyjątek %s: %s", soap_action, err)
            return None

    async def send_ircc(self, ircc_code: str) -> bool:
        body = f"""<?xml version="1.0" encoding="utf-8"?>
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">
  <s:Body>
    <u:X_SendIRCC xmlns:u="urn:schemas-sony-com:service:IRCC:1">
      <IRCCCode>{ircc_code}</IRCCCode>
    </u:X_SendIRCC>
  </s:Body>
</s:Envelope>"""
        return (
            await self._post_soap(
                self.ircc_url,
                "urn:schemas-sony-com:service:IRCC:1#X_SendIRCC",
                body,
            )
            is not None
        )

    async def send_command(self, command_name: str) -> bool:
        code = IRCC_COMMANDS.get(command_name)
        if not code:
            return False
        return await self.send_ircc(code)

    async def get_ircc_status(self, category_code: str = "5") -> str | None:
        body = f"""<?xml version="1.0" encoding="utf-8"?>
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">
  <s:Body>
    <u:X_GetStatus xmlns:u="urn:schemas-sony-com:service:IRCC:1">
      <CategoryCode>{category_code}</CategoryCode>
    </u:X_GetStatus>
  </s:Body>
</s:Envelope>"""
        text = await self._post_soap(
            self.ircc_url,
            "urn:schemas-sony-com:service:IRCC:1#X_GetStatus",
            body,
        )
        if not text:
            return None
        try:
            root = ET.fromstring(text)
            elem = root.find(".//CurrentStatus")
            return elem.text.strip() if elem is not None and elem.text else None
        except ET.ParseError:
            return None

    async def get_volume(self) -> int | None:
        body = """<?xml version="1.0" encoding="utf-8"?>
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">
  <s:Body>
    <u:GetVolume xmlns:u="urn:schemas-upnp-org:service:RenderingControl:1">
      <InstanceID>0</InstanceID>
      <Channel>Master</Channel>
    </u:GetVolume>
  </s:Body>
</s:Envelope>"""
        text = await self._post_soap(
            self.rendering_url,
            "urn:schemas-upnp-org:service:RenderingControl:1#GetVolume",
            body,
        )
        if not text:
            return None
        try:
            elem = ET.fromstring(text).find(".//CurrentVolume")
            return int(elem.text) if elem is not None and elem.text else None
        except (ET.ParseError, ValueError):
            return None

    async def set_volume(self, volume_0_100: int) -> bool:
        vol = max(0, min(100, int(volume_0_100)))
        body = f"""<?xml version="1.0" encoding="utf-8"?>
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">
  <s:Body>
    <u:SetVolume xmlns:u="urn:schemas-upnp-org:service:RenderingControl:1">
      <InstanceID>0</InstanceID>
      <Channel>Master</Channel>
      <DesiredVolume>{vol}</DesiredVolume>
    </u:SetVolume>
  </s:Body>
</s:Envelope>"""
        return (
            await self._post_soap(
                self.rendering_url,
                "urn:schemas-upnp-org:service:RenderingControl:1#SetVolume",
                body,
            )
            is not None
        )

    async def get_mute(self) -> bool | None:
        body = """<?xml version="1.0" encoding="utf-8"?>
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">
  <s:Body>
    <u:GetMute xmlns:u="urn:schemas-upnp-org:service:RenderingControl:1">
      <InstanceID>0</InstanceID>
      <Channel>Master</Channel>
    </u:GetMute>
  </s:Body>
</s:Envelope>"""
        text = await self._post_soap(
            self.rendering_url,
            "urn:schemas-upnp-org:service:RenderingControl:1#GetMute",
            body,
        )
        if not text:
            return None
        try:
            elem = ET.fromstring(text).find(".//CurrentMute")
            return elem.text.strip() in ("1", "true", "True") if elem is not None and elem.text else None
        except ET.ParseError:
            return None

    async def set_mute(self, mute: bool) -> bool:
        val = "1" if mute else "0"
        body = f"""<?xml version="1.0" encoding="utf-8"?>
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">
  <s:Body>
    <u:SetMute xmlns:u="urn:schemas-upnp-org:service:RenderingControl:1">
      <InstanceID>0</InstanceID>
      <Channel>Master</Channel>
      <DesiredMute>{val}</DesiredMute>
    </u:SetMute>
  </s:Body>
</s:Envelope>"""
        return (
            await self._post_soap(
                self.rendering_url,
                "urn:schemas-upnp-org:service:RenderingControl:1#SetMute",
                body,
            )
            is not None
        )

    async def get_transport_state(self) -> str | None:
        body = """<?xml version="1.0" encoding="utf-8"?>
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">
  <s:Body>
    <u:GetTransportInfo xmlns:u="urn:schemas-upnp-org:service:AVTransport:1">
      <InstanceID>0</InstanceID>
    </u:GetTransportInfo>
  </s:Body>
</s:Envelope>"""
        text = await self._post_soap(
            self.avtransport_url,
            "urn:schemas-upnp-org:service:AVTransport:1#GetTransportInfo",
            body,
        )
        if not text:
            return None
        try:
            elem = ET.fromstring(text).find(".//CurrentTransportState")
            return elem.text.strip() if elem is not None and elem.text else None
        except ET.ParseError:
            return None


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    host = entry.data[CONF_HOST]
    port = entry.data.get(CONF_PORT, DEFAULT_PORT)
    client = SonySTRDN1030Client(host, port)

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = client

    if not hass.services.has_service(DOMAIN, "send_ircc"):
        async def handle_send_ircc(call: ServiceCall):
            command = call.data.get("command")
            raw_code = call.data.get("raw_code")
            if command:
                await client.send_command(command)
            elif raw_code:
                await client.send_ircc(raw_code)

        hass.services.async_register(DOMAIN, "send_ircc", handle_send_ircc)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unloaded
