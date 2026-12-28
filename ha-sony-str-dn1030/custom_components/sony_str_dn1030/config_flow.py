import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT
from .const import DOMAIN, DEFAULT_PORT


class SonySTRDN1030ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Kreator UI dla Sony STR-DN1030."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = int(user_input.get(CONF_PORT, DEFAULT_PORT))
            desc_url = f"http://{host}:{port}/description.xml"

            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(
                        desc_url, timeout=aiohttp.ClientTimeout(total=4)
                    ) as resp:
                        if resp.status == 200:
                            await self.async_set_unique_id(f"{host}:{port}")
                            self._abort_if_unique_id_configured()
                            return self.async_create_entry(
                                title=f"Sony STR-DN1030 ({host})",
                                data={CONF_HOST: host, CONF_PORT: port},
                            )
                        errors["base"] = "cannot_connect"
            except Exception:
                errors["base"] = "cannot_connect"

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default="10.0.1.189"): str,
                vol.Optional(CONF_PORT, default=DEFAULT_PORT): int,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
