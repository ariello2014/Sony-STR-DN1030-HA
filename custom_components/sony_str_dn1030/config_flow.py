"""Config flow for Sony STR-DN1030 integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.data_entry_flow import FlowResult

from .const import DEFAULT_PORT, DOMAIN


class SonyStrDn1030ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Sony STR-DN1030."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        if user_input is not None:
            await self.async_set_unique_id(
                f"{user_input[CONF_HOST]}:{user_input[CONF_PORT]}"
            )
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=user_input.get(CONF_NAME) or "Sony STR-DN1030",
                data=user_input,
            )

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default="10.0.1.189"): str,
                vol.Required(CONF_PORT, default=DEFAULT_PORT): int,
                vol.Optional(CONF_NAME, default="Sony STR-DN1030"): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)
