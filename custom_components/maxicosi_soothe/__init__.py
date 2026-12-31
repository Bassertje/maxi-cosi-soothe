"""Maxi-Cosi Soothe light and sound, controlled locally."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import SootheConfigEntry, SootheCoordinator

PLATFORMS = [Platform.LIGHT, Platform.MEDIA_PLAYER, Platform.SELECT, Platform.SWITCH]


async def async_setup_entry(hass: HomeAssistant, entry: SootheConfigEntry) -> bool:
    """Set up the lamp."""
    coordinator = SootheCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SootheConfigEntry) -> bool:
    """Unload the lamp."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
