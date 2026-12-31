"""Polls the lamp and sends commands to it."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_DEVICE_ID, CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import Lamp, LampError, LampKeyError
from .const import (
    ALL_DPS,
    CONF_LOCAL_KEY,
    DOMAIN,
    FAILS_BEFORE_UNAVAILABLE,
    OFFLINE_INTERVAL,
    SCAN_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)

type SootheConfigEntry = ConfigEntry[SootheCoordinator]


class SootheCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """One small poll shared by all entities."""

    config_entry: SootheConfigEntry

    def __init__(self, hass: HomeAssistant, entry: SootheConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name="Maxi-Cosi Soothe",
            update_interval=SCAN_INTERVAL,
            always_update=False,
        )
        try:
            self._lamp = Lamp(
                entry.data[CONF_DEVICE_ID],
                entry.data[CONF_HOST],
                entry.data[CONF_LOCAL_KEY],
                ALL_DPS,
            )
        except (LampError, ValueError) as err:
            raise ConfigEntryNotReady("Invalid address or key") from err
        self._lock = asyncio.Lock()
        self._fails = 0
        self._key_fails = 0

    async def _async_update_data(self) -> dict[str, Any]:
        async with self._lock:
            try:
                data = await self._lamp.read()
            except LampError as err:
                self._fails += 1
                self._key_fails = (
                    self._key_fails + 1 if isinstance(err, LampKeyError) else 0
                )
                if self._key_fails == FAILS_BEFORE_UNAVAILABLE:
                    # Paired again in the app: ask for the new key.
                    self.config_entry.async_start_reauth(self.hass)
                # The app may be busy with the lamp: do not give up right away.
                if self.data and self._fails < FAILS_BEFORE_UNAVAILABLE:
                    return self.data
                self.update_interval = OFFLINE_INTERVAL
                raise UpdateFailed(f"Lamp not reachable: {err}") from err
            self._fails = self._key_fails = 0
            self.update_interval = SCAN_INTERVAL
            return {**(self.data or {}), **data}

    async def async_send(self, values: dict[str, Any]) -> None:
        """Send values and show them right away. The next poll corrects them."""
        async with self._lock:
            try:
                await self._lamp.write(values)
            except LampError as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="no_answer"
                ) from err
            self.async_set_updated_data({**(self.data or {}), **values})
