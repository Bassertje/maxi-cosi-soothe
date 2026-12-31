"""The light."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_HS_COLOR,
    ATTR_WHITE,
    ColorMode,
    LightEntity,
)

from .const import DP_BRIGHTNESS, DP_COLOUR, DP_LIGHT, DP_MODE, DP_PLAY, DP_POWER
from .entity import SootheEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([SootheLight(entry.runtime_data, "light")])


def to_lamp(brightness: int) -> int:
    """1-255 to 10-1000."""
    return round(10 + (max(1, min(255, brightness)) - 1) * 990 / 254)


def from_lamp(value: int) -> int:
    """10-1000 to 1-255."""
    return round(1 + (max(10, min(1000, value)) - 10) * 254 / 990)


def parse_colour(raw: Any) -> tuple[int, int, int] | None:
    """HHHHSSSSVVVV to hue, saturation, value."""
    try:
        if len(raw) != 12:
            return None
        return int(raw[:4], 16), int(raw[4:8], 16), int(raw[8:], 16)
    except (TypeError, ValueError):
        return None


class SootheLight(SootheEntity, LightEntity):
    """White and coloured light."""

    _attr_name = None
    _attr_supported_color_modes = {ColorMode.HS, ColorMode.WHITE}

    @property
    def is_on(self) -> bool | None:
        if (light := self.dp(DP_LIGHT)) is None:
            return None
        return bool(light) and self.dp(DP_POWER) is not False

    @property
    def color_mode(self) -> ColorMode:
        return ColorMode.HS if self.dp(DP_MODE) == "colour" else ColorMode.WHITE

    @property
    def brightness(self) -> int | None:
        if self.color_mode == ColorMode.HS:
            colour = parse_colour(self.dp(DP_COLOUR))
            return from_lamp(colour[2]) if colour else None
        value = self.dp(DP_BRIGHTNESS)
        return from_lamp(value) if isinstance(value, int) else None

    @property
    def hs_color(self) -> tuple[float, float] | None:
        if self.color_mode != ColorMode.HS:
            return None
        colour = parse_colour(self.dp(DP_COLOUR))
        return (colour[0] % 360, colour[1] / 10) if colour else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        values: dict[str, Any] = {DP_LIGHT: True}
        if self.dp(DP_POWER) is False:
            values[DP_POWER] = True
        brightness = kwargs.get(ATTR_BRIGHTNESS)
        if ATTR_WHITE in kwargs:
            values[DP_MODE] = "white"
            values[DP_BRIGHTNESS] = to_lamp(kwargs[ATTR_WHITE])
        elif ATTR_HS_COLOR in kwargs or (
            brightness is not None and self.color_mode == ColorMode.HS
        ):
            hue, saturation = kwargs.get(ATTR_HS_COLOR) or self.hs_color or (0, 100)
            level = to_lamp(brightness or self.brightness or 255)
            values[DP_MODE] = "colour"
            values[DP_COLOUR] = (
                f"{round(hue) % 360:04x}{round(saturation * 10):04x}{level:04x}"
            )
        elif brightness is not None:
            values[DP_MODE] = "white"
            values[DP_BRIGHTNESS] = to_lamp(brightness)
        await self.coordinator.async_send(values)

    async def async_turn_off(self, **kwargs: Any) -> None:
        values: dict[str, Any] = {DP_LIGHT: False}
        # The app also switches the main power. Keep that on while sound plays.
        if DP_POWER in self.coordinator.data and not self.dp(DP_PLAY):
            values[DP_POWER] = False
        await self.coordinator.async_send(values)
