"""Shared entity information."""
from __future__ import annotations

from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


class SonyControlEntity(CoordinatorEntity):
    """Base for controls belonging to the Sony device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, key: str, name: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_name = name
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": entry.data.get("name") or "Sony STR-DN1030",
            "manufacturer": "Sony",
            "model": "STR-DN1030",
            "configuration_url": f"http://{entry.data['host']}:{entry.data.get('port', 8080)}",
        }
