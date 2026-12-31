"""Talks to the lamp over the local network (Tuya local protocol 3.3).

- Fully asynchronous: never blocks Home Assistant, no threads, no extra packages.
- Only outgoing connections, only to a private IP address. Nothing listens.
- One short connection per action, so the Maxi-Cosi app can keep working.
"""

from __future__ import annotations

import asyncio
import binascii
import ipaddress
import json
import struct
import time
from typing import Any

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.padding import PKCS7

PORT = 6668
TIMEOUT = 4
MAX_FRAME = 4096
MAX_FRAMES = 6

PREFIX = 0x000055AA
SUFFIX = 0x0000AA55
CMD_CONTROL = 0x07
CMD_STATUS = 0x08
CMD_QUERY = 0x0A
CMD_CONTROL_NEW = 0x0D
VERSION_HEADER = b"3.3" + bytes(12)


class LampError(Exception):
    """The lamp did not answer correctly."""


class LampKeyError(LampError):
    """The answer could not be decrypted: the key is probably wrong."""


def is_local(host: str) -> bool:
    """Only accept a plain IPv4 address inside the home network."""
    try:
        address = ipaddress.IPv4Address(host)
    except ValueError:
        return False
    return address.is_private and not (
        address.is_loopback
        or address.is_unspecified
        or address.is_link_local
        or address.is_reserved
    )


class Lamp:
    """One lamp."""

    def __init__(
        self, device_id: str, host: str, local_key: str, query: tuple[str, ...]
    ) -> None:
        if not is_local(host):
            raise LampError("no local address")
        self._id = device_id
        self._host = host
        self._cipher = Cipher(algorithms.AES(local_key.encode()), modes.ECB())
        self._query = query
        self._query_by_dp = False

    # -- frames ----------------------------------------------------------------
    def _encode(self, command: int, body: dict[str, Any]) -> bytes:
        padder = PKCS7(128).padder()
        plain = json.dumps(body, separators=(",", ":")).encode()
        padded = padder.update(plain) + padder.finalize()
        encryptor = self._cipher.encryptor()
        payload = encryptor.update(padded) + encryptor.finalize()
        if command != CMD_QUERY:
            payload = VERSION_HEADER + payload
        frame = struct.pack(">IIII", PREFIX, 1, command, len(payload) + 8) + payload
        return frame + struct.pack(">II", binascii.crc32(frame), SUFFIX)

    def _decrypt(self, payload: bytes) -> str:
        if payload.startswith(b"3.3"):
            payload = payload[len(VERSION_HEADER) :]
        if not payload:
            return ""
        try:
            decryptor = self._cipher.decryptor()
            padded = decryptor.update(payload) + decryptor.finalize()
            unpadder = PKCS7(128).unpadder()
            return (unpadder.update(padded) + unpadder.finalize()).decode()
        except ValueError as err:
            raise LampKeyError("answer not readable") from err

    async def _receive(self, reader: asyncio.StreamReader) -> tuple[int, int, str]:
        """Return (command, return code, text)."""
        header = await reader.readexactly(16)
        prefix, _, command, length = struct.unpack(">IIII", header)
        if prefix != PREFIX or not 8 <= length <= MAX_FRAME:
            raise LampError("invalid answer")
        rest = await reader.readexactly(length)
        crc, suffix = struct.unpack(">II", rest[-8:])
        payload = rest[:-8]
        if suffix != SUFFIX or crc != binascii.crc32(header + payload):
            raise LampError("invalid answer")
        code = 0
        if len(payload) >= 4 and payload[:3] == b"\0\0\0":
            code, payload = payload[3], payload[4:]
        return command, code, self._decrypt(payload)

    async def _exchange(self, command: int, body: dict[str, Any], done) -> Any:
        """Send one frame and read until done(command, code, text) has an answer."""
        writer = None
        try:
            async with asyncio.timeout(TIMEOUT):
                reader, writer = await asyncio.open_connection(self._host, PORT)
                writer.write(self._encode(command, body))
                await writer.drain()
                for _ in range(MAX_FRAMES):
                    answer = done(*await self._receive(reader))
                    if answer is not None:
                        return answer
            raise LampError("no usable answer")
        except TimeoutError as err:
            raise LampError("timeout") from err
        except (OSError, asyncio.IncompleteReadError) as err:
            raise LampError("no connection") from err
        finally:
            if writer is not None:
                writer.close()

    # -- actions ---------------------------------------------------------------
    async def read(self) -> dict[str, Any]:
        """Read the status."""
        if not self._query_by_dp:
            now = str(int(time.time()))
            body = {"gwId": self._id, "devId": self._id, "uid": self._id, "t": now}
            answer = await self._exchange(CMD_QUERY, body, self._status_answer)
            if answer:
                return answer
            # Some firmware only answers when asked for each value by number.
            self._query_by_dp = True
        answer = await self._exchange(
            CMD_CONTROL_NEW, self._body(dict.fromkeys(self._query)), self._status_answer
        )
        if not answer:
            raise LampError("status refused")
        return answer

    async def write(self, values: dict[str, Any]) -> None:
        """Change values."""
        await self._exchange(CMD_CONTROL, self._body(values), self._write_answer)

    def _body(self, values: dict[str, Any]) -> dict[str, Any]:
        now = str(int(time.time()))
        return {"devId": self._id, "uid": self._id, "t": now, "dps": values}

    @staticmethod
    def _status_answer(command: int, code: int, text: str) -> dict[str, Any] | None:
        """The values, {} when refused, or None to keep reading."""
        if not text:
            return None
        if "data unvalid" in text:
            return {}
        try:
            values = json.loads(text)["dps"]
            return {str(k): v for k, v in values.items()} or None
        except (ValueError, KeyError, TypeError, AttributeError) as err:
            raise LampError("invalid status") from err

    @staticmethod
    def _write_answer(command: int, code: int, text: str) -> bool | None:
        if command == CMD_CONTROL:
            if code:
                raise LampError("command refused")
            return True
        return True if command == CMD_STATUS else None
