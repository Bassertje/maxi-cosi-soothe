"""Constants for the Maxi-Cosi Soothe integration."""

from datetime import timedelta

DOMAIN = "maxicosi_soothe"

PRODUCT_ID = "nvrlqcnovj6pxw67"

CONF_LOCAL_KEY = "local_key"

SCAN_INTERVAL = timedelta(seconds=15)
FAILS_BEFORE_UNAVAILABLE = 3
OFFLINE_INTERVAL = timedelta(seconds=60)

# Datapoints, read from the lamp itself on 2026-12-31.
DP_LIGHT = "20"
DP_MODE = "21"  # white / colour / scene / music
DP_BRIGHTNESS = "22"  # 10-1000
DP_COLOUR = "24"  # HHHHSSSSVVVV in hex, H 0-360, S and V 0-1000
DP_POWER = "101"
DP_PLAY = "102"
DP_SKIP = "103"  # prev_song / next_song
DP_SONG = "104"  # "1".."20"
DP_VOLUME = "105"  # 0-100
DP_PLAY_MODE = "106"  # cycle / random
DP_SOUND_TYPE = "107"  # lullabies / soothing
DP_CHILD_LOCK = "109"
DP_SCENE = "111"  # none / scene_1..scene_8

ALL_DPS = (
    DP_LIGHT,
    DP_MODE,
    DP_BRIGHTNESS,
    DP_COLOUR,
    DP_POWER,
    DP_PLAY,
    DP_SONG,
    DP_VOLUME,
    DP_PLAY_MODE,
    DP_SOUND_TYPE,
    DP_CHILD_LOCK,
    DP_SCENE,
)
