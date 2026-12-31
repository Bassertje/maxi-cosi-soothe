"""Child lock on the buttons of the lamp."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory

from .const import DP_CHILD_LOCK
from .entity import SootheEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([SootheChildLock(entry.runtime_data, "child_lock")])


class SootheChildLock(SootheEntity, SwitchEntity):
    """Child lock."""

    _attr_translation_key = "child_lock"
    _attr_entity_category = EntityCategory.CONFIG

    @property
    def is_on(self) -> bool | None:
        return self.dp(DP_CHILD_LOCK)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_send({DP_CHILD_LOCK: True})

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_send({DP_CHILD_LOCK: False})
