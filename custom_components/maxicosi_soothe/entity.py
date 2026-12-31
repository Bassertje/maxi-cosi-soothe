"""Shared base for the entities."""

from __future__ import annotations

from typing import Any

from homeassistant.const import CONF_DEVICE_ID
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import SootheCoordinator


class SootheEntity(CoordinatorEntity[SootheCoordinator]):
    """Base entity."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: SootheCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        device_id = entry.data[CONF_DEVICE_ID]
        self._attr_unique_id = f"{device_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            name=entry.title,
            manufacturer="Maxi-Cosi",
            model="Soothe",
        )

    def dp(self, datapoint: str) -> Any:
        """Last known value of a datapoint."""
        return self.coordinator.data.get(datapoint)
