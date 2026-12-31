"""Fake lamp speaks via tinytuya's own framing, so both sides are independent."""

import asyncio
import base64
import hashlib
import json
import time
from unittest.mock import patch

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
)
from tinytuya.core import message_helper as mh
from tinytuya.core.crypto_helper import AESCipher

from custom_components.maxicosi_soothe import api, cloud, config_flow, finder
from custom_components.maxicosi_soothe.const import PRODUCT_ID

KEY = "0123456789abcde'"
ID = "bf00000000000000000abc"
D = "maxicosi_soothe"
START = {
    "20": False,
    "21": "white",
    "22": 880,
    "23": 0,
    "24": "003c03e803e8",
    "101": False,
    "102": False,
    "104": "5",
    "105": 39,
    "106": "cycle",
    "107": "lullabies",
    "109": False,
    "111": "none",
}


class Fake:
    def __init__(s):
        s.dps = dict(START)
        s.key = KEY
        s.log = []
        s.by_dp = False
        s.refuse = 0
        s.conns = 0
        s.junk = None

    def frame(s, cmd, obj, hdr=False, code=0):
        p = (
            AESCipher(s.key.encode()).encrypt(
                json.dumps(obj).encode() if not isinstance(obj, bytes) else obj,
                use_base64=False,
            )
            if obj is not None
            else b""
        )
        if hdr:
            p = b"3.3" + bytes(12) + p
        return mh.pack_message(
            mh.TuyaMessage(
                1,
                cmd,
                None,
                (b"" if hdr else code.to_bytes(4, "big")) + p,
                0,
                True,
                mh.H.PREFIX_55AA_VALUE
                if hasattr(mh.H, "PREFIX_55AA_VALUE")
                else 0x55AA,
                False,
            )
        )

    async def handle(s, r, w):
        s.conns += 1
        try:
            if s.junk is not None:
                w.write(s.junk)
                await w.drain()
                await r.read()
                return
            h = await r.readexactly(16)
            n = int.from_bytes(h[12:], "big")
            raw = h + await r.readexactly(n)
            m = mh.unpack_message(raw, no_retcode=True)
            assert m.crc_good
            pl = m.payload
            if pl.startswith(b"3.3"):
                pl = pl[15:]
            try:
                body = json.loads(
                    AESCipher(s.key.encode()).decrypt(pl, use_base64=False)
                )
            except Exception:
                w.write(s.frame(m.cmd, b"data format error", code=1))
                await w.drain()
                return
            if m.cmd == 10:
                if s.by_dp:
                    w.write(s.frame(10, b"json obj data unvalid", code=1))
                else:
                    w.write(s.frame(10, {"devId": ID, "dps": s.dps}))
            elif m.cmd == 13:
                w.write(s.frame(13, None))
                w.write(
                    s.frame(
                        8,
                        {"dps": {k: v for k, v in s.dps.items() if k in body["dps"]}},
                        hdr=True,
                    )
                )
            elif m.cmd == 7:
                s.log.append(body["dps"])
                if s.refuse:
                    w.write(s.frame(7, None, code=1))
                else:
                    if body["dps"].get("103"):
                        s.dps["104"] = str(int(s.dps["104"]) + 1)
                    else:
                        s.dps.update(body["dps"])
                    w.write(s.frame(7, None))
                    w.write(s.frame(8, {"dps": body["dps"]}, hdr=True))
            await w.drain()
        except asyncio.IncompleteReadError:
            pass
        finally:
            w.close()


@pytest.fixture(autouse=True)
def _on(enable_custom_integrations, socket_enabled):
    yield


@pytest.fixture
async def lamp():
    f = Fake()
    srv = await asyncio.start_server(f.handle, "127.0.0.1", 0)
    port = srv.sockets[0].getsockname()[1]
    real = asyncio.open_connection
    f.port = port
    f.up = True

    async def oc(h, p):
        assert p == 6668 and h.startswith("192.168.1.")
        if h != "192.168.1.50":
            raise OSError
        if not f.up:
            raise OSError
        return await real("127.0.0.1", port)

    with patch.object(api.asyncio, "open_connection", oc):
        yield f
    srv.close()


async def setup(hass):
    e = MockConfigEntry(
        domain=D,
        unique_id=ID,
        title="Maxi-Cosi Soothe",
        data={"device_id": ID, "host": "192.168.1.50", "local_key": KEY},
    )
    e.add_to_hass(hass)
    await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    return e


L = "light.maxi_cosi_soothe"


def ids(hass):
    return {s.entity_id for s in hass.states.async_all()}


async def call(hass, d, s, **k):
    await hass.services.async_call(d, s, k, blocking=True)
    await hass.async_block_till_done()


async def test_all(hass, lamp):
    e = await setup(hass)
    assert e.state is ConfigEntryState.LOADED
    print(ids(hass))
    mp = next(i for i in ids(hass) if i.startswith("media_player"))
    sw = next(i for i in ids(hass) if i.startswith("switch"))
    se = next(i for i in ids(hass) if i.startswith("select"))
    assert hass.states.get(L).state == "off"
    await call(hass, "light", "turn_on", entity_id=L)
    assert lamp.log[-1] == {"20": True, "101": True}
    st = hass.states.get(L)
    assert st.state == "on" and st.attributes["color_mode"] == "white"
    await call(hass, "light", "turn_on", entity_id=L, brightness=255)
    assert lamp.dps["22"] == 1000
    await call(hass, "light", "turn_on", entity_id=L, brightness=1)
    assert lamp.dps["22"] == 10
    await call(
        hass, "light", "turn_on", entity_id=L, hs_color=[113, 79.8], brightness=255
    )
    assert lamp.dps["24"] == "0071031e03e8" and lamp.dps["21"] == "colour"
    assert hass.states.get(L).attributes["hs_color"] == (113, 79.8)
    await call(hass, "light", "turn_on", entity_id=L, brightness=128)
    assert (
        lamp.dps["24"].startswith("0071031e")
        and 128 == hass.states.get(L).attributes["brightness"]
    )
    await call(hass, "light", "turn_on", entity_id=L, white=200)
    assert lamp.dps["21"] == "white"
    await call(hass, "media_player", "media_play", entity_id=mp)
    assert hass.states.get(mp).state == "playing"
    await call(hass, "light", "turn_off", entity_id=L)
    assert lamp.log[-1] == {"20": False}
    await call(hass, "media_player", "volume_set", entity_id=mp, volume_level=0.29)
    assert lamp.dps["105"] == 29
    await call(hass, "media_player", "media_next_track", entity_id=mp)
    assert hass.states.get(mp).attributes["source"] == "6"
    await call(hass, "media_player", "select_source", entity_id=mp, source="20")
    assert lamp.dps["104"] == "20"
    await call(
        hass, "media_player", "select_sound_mode", entity_id=mp, sound_mode="soothing"
    )
    assert lamp.dps["107"] == "soothing"
    await call(hass, "media_player", "shuffle_set", entity_id=mp, shuffle=True)
    assert lamp.dps["106"] == "random"
    await call(hass, "media_player", "media_pause", entity_id=mp)
    assert hass.states.get(mp).state == "idle"
    await call(hass, "switch", "turn_on", entity_id=sw)
    assert lamp.dps["109"] is True
    await call(hass, "select", "select_option", entity_id=se, option="scene_2")
    assert lamp.dps["111"] == "scene_2"
    lamp.refuse = 1
    with pytest.raises(Exception):
        await call(hass, "light", "turn_on", entity_id=L)
    assert hass.states.get(L).state == "off"
    assert await hass.config_entries.async_unload(e.entry_id)


async def poll(hass, e, n=1):
    for _ in range(n):
        await e.runtime_data.async_refresh()
        await hass.async_block_till_done()


async def test_offline(hass, lamp):
    e = await setup(hass)
    lamp.up = False
    await poll(hass, e, 2)
    assert hass.states.get(L).state == "off"
    await poll(hass, e, 1)
    assert hass.states.get(L).state == "unavailable"
    assert e.runtime_data.update_interval.seconds == 60
    lamp.up = True
    await poll(hass, e)
    assert hass.states.get(L).state == "off"
    assert e.runtime_data.update_interval.seconds == 15
    lamp.dps["20"] = lamp.dps["101"] = True
    await poll(hass, e)
    assert hass.states.get(L).state == "on"


async def test_by_dp(hass, lamp):
    lamp.by_dp = True
    e = await setup(hass)
    assert hass.states.get(L).state == "off"
    n = lamp.conns
    await poll(hass, e)
    assert lamp.conns == n + 1


async def test_new_key(hass, lamp):
    e = await setup(hass)
    lamp.key = "fedcba9876543210"
    await poll(hass, e, 4)
    flows = hass.config_entries.flow.async_progress()
    assert len(flows) == 1 and flows[0]["step_id"] == "reauth_confirm"
    step = hass.config_entries.flow.async_configure
    flow = flows[0]["flow_id"]
    await step(flow, {"next_step_id": "new_key"})
    r = await step(flow, {"local_key": "x" * 16})
    assert r["errors"] == {"base": "invalid_key"}
    r = await step(flow, {"local_key": lamp.key})
    assert r["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert hass.states.get(L).state == "off"


async def test_manual_flow(hass, lamp):
    flow = hass.config_entries.flow

    async def go(**k):
        r = await flow.async_init(D, context={"source": SOURCE_USER})
        await flow.async_configure(r["flow_id"], {"next_step_id": "manual"})
        data = {"device_id": ID, "host": "192.168.1.50", "local_key": KEY, **k}
        return await flow.async_configure(r["flow_id"], data)

    for host in ("8.8.8.8", "example.com", "127.0.0.1", "169.254.169.254"):
        assert (await go(host=host))["errors"] == {"base": "not_local"}
    assert (await go(local_key="short"))["errors"] == {"base": "invalid_key"}
    assert (await go(local_key="x" * 16))["errors"] == {"base": "invalid_key"}
    lamp.up = False
    assert (await go())["errors"] == {"base": "cannot_connect"}
    lamp.up = True
    assert (await go())["type"] == "create_entry"
    await hass.async_block_till_done()
    assert (await go())["reason"] == "already_configured"
    e = hass.config_entries.async_entries(D)[0]
    r = await flow.async_init(
        D, context={"source": "reconfigure", "entry_id": e.entry_id}
    )
    r = await flow.async_configure(r["flow_id"], {"host": "192.168.1.50"})
    assert r["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()


class FakeCloud:
    """Answers like the app server, with real encryption and signatures."""

    def __init__(self):
        self.private = rsa.generate_private_key(65537, 2048)
        self.mfa = self.down = False
        self.key = KEY
        self.product = PRODUCT_ID
        self.calls = []

    def post(self, url, data, headers, timeout):
        assert url == cloud.API_HOST and url.startswith("https://")
        if self.down:
            raise OSError
        params = dict(data)
        sign = params.pop("sign")
        assert cloud._sign(params) == sign
        self.calls.append(params["a"])
        ecode = "EC" if params["sid"] else None
        rid = params["requestId"]
        body = {}
        if "postData" in params:
            body = json.loads(cloud._decrypt_result(rid, ecode, params["postData"]))
        result = self.answer(params["a"], body)
        inner = {"success": True, "result": result}
        if isinstance(result, Exception):
            inner = {"success": False, "errorCode": str(result)}
        text = cloud._encrypt_post(rid, ecode, json.dumps(inner))

        class Response:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *_):
                pass

            async def json(self, content_type=None):
                return {"success": True, "result": text}

        return Response()

    def answer(self, action, body):
        if action.endswith("token.get"):
            public = self.private.public_key().public_bytes(
                serialization.Encoding.DER,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
            return {"pbKey": base64.b64encode(public).decode(), "token": "t"}
        if action.endswith("password.login"):
            sent = self.private.decrypt(
                bytes.fromhex(body["passwd"]), padding.PKCS1v15()
            )
            if sent.decode() != hashlib.md5(b"good password").hexdigest():
                return Exception("USER_PASSWD_WRONG")
            if self.mfa and json.loads(body["options"])["mfaCode"] != "123":
                return Exception("USER_NEED_MFA")
            return {"sid": "S", "ecode": "EC"}
        if action.endswith("mfa.code.get"):
            return True
        if action == "m.life.home.space.list":
            return [{"gid": 1}]
        if action == "tuya.m.my.group.device.list":
            camera = {"devId": "cam", "name": "Camera", "localKey": "y" * 16}
            soothe = {"devId": ID, "localKey": self.key, "productId": self.product}
            return [camera, soothe]
        # A real account answers with a dict here, not with a list.
        return {"deviceRelation": [], "other": "x"}


@pytest.fixture
def account():
    fake = FakeCloud()

    def adapter(address, prefix, enabled=True):
        ipv4 = [{"address": address, "network_prefix": prefix}]
        return {"enabled": enabled, "ipv4": ipv4}

    adapters = [
        adapter("192.168.1.10", 24),
        adapter("8.8.4.4", 24),
        adapter("10.0.0.1", 8, enabled=False),
    ]
    with (
        patch.object(config_flow, "async_get_clientsession", return_value=fake),
        patch.object(finder.network, "async_get_adapters", return_value=adapters),
    ):
        yield fake


async def login(hass, password="good password"):
    flow = hass.config_entries.flow
    r = await flow.async_init(D, context={"source": SOURCE_USER})
    assert r["type"] == "menu"
    await flow.async_configure(r["flow_id"], {"next_step_id": "login"})
    data = {"email": "me@example.com", "password": password, "country_code": "+31"}
    return await flow.async_configure(r["flow_id"], data)


async def test_login(hass, lamp, account, caplog):
    r = await login(hass, "wrong password")
    assert r["errors"] == {"base": "invalid_auth"}
    account.down = True
    assert (await login(hass))["errors"] == {"base": "no_cloud"}
    account.down = False
    r = await login(hass)
    assert r["type"] == "create_entry"
    # Exactly this is stored: no email, no password, no session.
    assert r["data"] == {"device_id": ID, "host": "192.168.1.50", "local_key": KEY}
    await hass.async_block_till_done()
    assert hass.states.get(L).state == "off"
    before = len(account.calls)
    await poll(hass, hass.config_entries.async_entries(D)[0], 3)
    await call(hass, "light", "turn_on", entity_id=L)
    assert len(account.calls) == before  # nothing goes to the cloud afterwards
    for secret in ("good password", "wrong password", "me@example.com", KEY):
        assert secret not in caplog.text
    assert (await login(hass))["reason"] == "already_configured"


async def test_login_with_code_choice_and_address(hass, lamp, account):
    account.mfa = True
    account.product = "another"
    lamp.up = False
    step = hass.config_entries.flow.async_configure
    r = await login(hass)
    assert r["step_id"] == "code"
    r = await step(r["flow_id"], {"code": "999"})
    assert r["errors"] == {"base": "invalid_auth"}
    r = await step(r["flow_id"], {"code": "123"})
    assert r["step_id"] == "device"
    r = await step(r["flow_id"], {"device": ID})
    assert r["step_id"] == "address"
    lamp.up = True
    r = await step(r["flow_id"], {"host": "192.168.1.50"})
    assert r["type"] == "create_entry"
    await hass.async_block_till_done()


async def test_login_again_for_new_key(hass, lamp, account):
    e = await setup(hass)
    lamp.key = account.key = "fedcba9876543210"
    await poll(hass, e, 4)
    flow = hass.config_entries.flow.async_progress()[0]["flow_id"]
    step = hass.config_entries.flow.async_configure
    await step(flow, {"next_step_id": "login"})
    data = {"email": "a@b.c", "password": "good password", "country_code": "31"}
    r = await step(flow, data)
    assert r["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert e.data["local_key"] == lamp.key
    assert hass.states.get(L).state == "off"


@pytest.mark.parametrize(
    "junk",
    [
        b"",
        b"GET / HTTP/1.1\r\n\r\n",
        b"\0\0\x55\xaa" + bytes(8) + b"\xff" * 4,
        b"\0\0\x55\xaa" + bytes(8) + b"\0\0\0\x10" + b"A" * 16,
        "slow",
    ],
)
async def test_junk(lamp, junk):
    l = api.Lamp(ID, "192.168.1.50", KEY, ("20",))
    lamp.junk = b"" if junk == "slow" else junk
    if junk == "slow":
        with patch.object(api, "TIMEOUT", 0.3):
            t = time.monotonic()
            with pytest.raises(api.LampError):
                await l.read()
            assert time.monotonic() - t < 1
    else:
        with patch.object(api, "TIMEOUT", 0.3), pytest.raises(api.LampError):
            await l.read()


async def test_speed(lamp):
    l = api.Lamp(ID, "192.168.1.50", KEY, ("20",))
    t = time.process_time()
    for _ in range(200):
        await l.read()
    print("cpu ms per poll incl. fake lamp", (time.process_time() - t) / 200 * 1000)
