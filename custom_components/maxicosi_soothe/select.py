"""Scenes stored in the lamp by the app."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity

from .const import DP_SCENE
from .entity import SootheEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([SootheScene(entry.runtime_data, "scene")])


class SootheScene(SootheEntity, SelectEntity):
    """Scene number."""

    _attr_translation_key = "scene"
    _attr_options = ["none", *(f"scene_{n}" for n in range(1, 9))]

    @property
    def current_option(self) -> str | None:
        value = self.dp(DP_SCENE)
        return value if value in self.options else None

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_send({DP_SCENE: option})
