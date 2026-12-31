"""The sound."""

from __future__ import annotations

import asyncio

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)

from .const import (
    DP_PLAY,
    DP_PLAY_MODE,
    DP_POWER,
    DP_SKIP,
    DP_SONG,
    DP_SOUND_TYPE,
    DP_VOLUME,
)
from .entity import SootheEntity

PARALLEL_UPDATES = 0

SONGS = [str(n) for n in range(1, 21)]
SOUND_TYPES = ["lullabies", "soothing"]


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([SoothePlayer(entry.runtime_data, "sound")])


class SoothePlayer(SootheEntity, MediaPlayerEntity):
    """Lullabies and soothing sounds."""

    _attr_translation_key = "sound"
    _attr_device_class = MediaPlayerDeviceClass.SPEAKER
    _attr_volume_step = 0.05
    _attr_source_list = SONGS
    _attr_sound_mode_list = SOUND_TYPES
    _attr_supported_features = (
        MediaPlayerEntityFeature.PLAY
        | MediaPlayerEntityFeature.PAUSE
        | MediaPlayerEntityFeature.STOP
        | MediaPlayerEntityFeature.NEXT_TRACK
        | MediaPlayerEntityFeature.PREVIOUS_TRACK
        | MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.VOLUME_STEP
        | MediaPlayerEntityFeature.SELECT_SOURCE
        | MediaPlayerEntityFeature.SELECT_SOUND_MODE
        | MediaPlayerEntityFeature.SHUFFLE_SET
    )

    @property
    def state(self) -> MediaPlayerState | None:
        if (playing := self.dp(DP_PLAY)) is None:
            return None
        return MediaPlayerState.PLAYING if playing else MediaPlayerState.IDLE

    @property
    def volume_level(self) -> float | None:
        volume = self.dp(DP_VOLUME)
        return volume / 100 if isinstance(volume, int) else None

    @property
    def source(self) -> str | None:
        return self.dp(DP_SONG)

    @property
    def sound_mode(self) -> str | None:
        return self.dp(DP_SOUND_TYPE)

    @property
    def shuffle(self) -> bool | None:
        mode = self.dp(DP_PLAY_MODE)
        return None if mode is None else mode == "random"

    async def async_media_play(self) -> None:
        values = {DP_PLAY: True}
        if self.dp(DP_POWER) is False:
            values[DP_POWER] = True
        await self.coordinator.async_send(values)

    async def async_media_pause(self) -> None:
        await self.coordinator.async_send({DP_PLAY: False})

    async def async_media_stop(self) -> None:
        await self.async_media_pause()

    async def async_set_volume_level(self, volume: float) -> None:
        await self.coordinator.async_send({DP_VOLUME: round(volume * 100)})

    async def async_select_source(self, source: str) -> None:
        await self.coordinator.async_send({DP_SONG: source})

    async def async_select_sound_mode(self, sound_mode: str) -> None:
        await self.coordinator.async_send({DP_SOUND_TYPE: sound_mode})

    async def async_set_shuffle(self, shuffle: bool) -> None:
        await self.coordinator.async_send(
            {DP_PLAY_MODE: "random" if shuffle else "cycle"}
        )

    async def async_media_next_track(self) -> None:
        await self._skip("next_song")

    async def async_media_previous_track(self) -> None:
        await self._skip("prev_song")

    async def _skip(self, direction: str) -> None:
        await self.coordinator.async_send({DP_SKIP: direction})
        await asyncio.sleep(1)  # the lamp picks the number, so read it back
        await self.coordinator.async_refresh()
