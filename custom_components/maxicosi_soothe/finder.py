"""Finds the lamp on the home network, only while setting it up.

Uses outgoing connections only: Home Assistant does not open a port for this.
"""

from __future__ import annotations

import asyncio
from ipaddress import IPv4Address, IPv4Network

from homeassistant.components import network
from homeassistant.core import HomeAssistant

from .api import PORT, Lamp, LampError, is_local
from .const import ALL_DPS

CONNECT_TIMEOUT = 1
PARALLEL = 64
SMALLEST_PREFIX = 23  # never look at more than 510 addresses per network


async def _addresses(hass: HomeAssistant) -> list[str]:
    hosts: dict[str, None] = {}
    for adapter in await network.async_get_adapters(hass):
        if not adapter["enabled"]:
            continue
        for ip in adapter["ipv4"]:
            if not is_local(ip["address"]):
                continue
            prefix = ip["network_prefix"]
            if prefix < SMALLEST_PREFIX:
                prefix = 24
            net = IPv4Network((ip["address"], prefix), strict=False)
            own = IPv4Address(ip["address"])
            hosts.update((str(host), None) for host in net.hosts() if host != own)
    return list(hosts)


async def _is_open(host: str, limit: asyncio.Semaphore) -> str | None:
    async with limit:
        try:
            async with asyncio.timeout(CONNECT_TIMEOUT):
                _, writer = await asyncio.open_connection(host, PORT)
        except (OSError, TimeoutError):
            return None
        writer.close()
        return host


async def async_find_lamp(
    hass: HomeAssistant, device_id: str, local_key: str
) -> str | None:
    """Return the address of the lamp that answers to this key."""
    limit = asyncio.Semaphore(PARALLEL)
    results = await asyncio.gather(
        *(_is_open(host, limit) for host in await _addresses(hass))
    )
    for host in filter(None, results):
        try:
            await Lamp(device_id, host, local_key, ALL_DPS).read()
        except LampError:
            continue
        return host
    return None
