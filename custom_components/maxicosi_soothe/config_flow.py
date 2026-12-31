"""Set up the lamp: log in once, or enter the details by hand."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    SOURCE_REAUTH,
    ConfigFlow,
    ConfigFlowResult,
)
from homeassistant.const import CONF_DEVICE_ID, CONF_EMAIL, CONF_HOST, CONF_PASSWORD
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import Lamp, LampError, LampKeyError, is_local
from .cloud import TuyaCloud, TuyaCloudError
from .const import ALL_DPS, CONF_LOCAL_KEY, DOMAIN, DP_LIGHT, DP_PLAY, PRODUCT_ID
from .finder import async_find_lamp

_LOGGER = logging.getLogger(__name__)

SECRET = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
EMAIL = TextSelector(TextSelectorConfig(type=TextSelectorType.EMAIL))
CONF_COUNTRY = "country_code"


async def _check(data: dict[str, Any]) -> str | None:
    """Read the lamp once. Returns an error or None."""
    if not is_local(data[CONF_HOST]):
        return "not_local"
    if len(data[CONF_LOCAL_KEY].encode()) != 16:
        return "invalid_key"
    try:
        lamp = Lamp(
            data[CONF_DEVICE_ID], data[CONF_HOST], data[CONF_LOCAL_KEY], ALL_DPS
        )
        values = await lamp.read()
    except LampKeyError:
        return "invalid_key"
    except LampError:
        return "cannot_connect"
    return None if DP_LIGHT in values and DP_PLAY in values else "not_soothe"


def _device_id(device: dict[str, Any]) -> str:
    return device.get("devId") or device.get("deviceId") or ""


class SootheConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config flow. The password only lives in memory until the login is done."""

    VERSION = 1

    def __init__(self) -> None:
        self._cloud: TuyaCloud | None = None
        self._login: tuple[str, str] = ("", "")
        self._devices: dict[str, dict[str, Any]] = {}
        self._found: dict[str, str] = {}

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="user", menu_options=["login", "manual"])

    # -- log in ----------------------------------------------------------------
    async def async_step_login(self, user_input=None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        known = user_input or {}
        if user_input is not None:
            country = user_input[CONF_COUNTRY].strip().lstrip("+0")
            self._cloud = TuyaCloud(async_get_clientsession(self.hass), country)
            self._login = (user_input[CONF_EMAIL].strip(), user_input[CONF_PASSWORD])
            error = await self._try_login()
            if error is None:
                return await self._async_logged_in()
            if error == "code_needed":
                try:
                    await self._cloud.send_mfa(*self._login)
                except Exception as err:  # noqa: BLE001
                    _LOGGER.warning("Asking for a code failed: %s", type(err).__name__)
                    error = "no_cloud"
                else:
                    return await self.async_step_code()
            errors["base"] = error
        return self.async_show_form(
            step_id="login",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_EMAIL, default=known.get(CONF_EMAIL, "")): EMAIL,
                    vol.Required(CONF_PASSWORD): SECRET,
                    vol.Required(
                        CONF_COUNTRY, default=known.get(CONF_COUNTRY, "31")
                    ): str,
                }
            ),
            errors=errors,
        )

    async def async_step_code(self, user_input=None) -> ConfigFlowResult:
        """Some accounts need a code from an email."""
        errors: dict[str, str] = {}
        if user_input is not None:
            error = await self._try_login(user_input["code"].strip())
            if error is None:
                return await self._async_logged_in()
            errors["base"] = "invalid_auth" if error == "code_needed" else error
        return self.async_show_form(
            step_id="code",
            data_schema=vol.Schema({vol.Required("code"): str}),
            errors=errors,
        )

    async def _try_login(self, code: str = "") -> str | None:
        assert self._cloud is not None
        try:
            await self._cloud.login(*self._login, code)
        except TuyaCloudError as err:
            if "MFA" in err.code.upper():
                return "code_needed"
            _LOGGER.warning("Maxi-Cosi refused the login: %s", err.code)
            return "invalid_auth"
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Maxi-Cosi login failed: %s", type(err).__name__)
            return "no_cloud"
        self._login = ("", "")
        return None

    async def _async_logged_in(self) -> ConfigFlowResult:
        assert self._cloud is not None
        try:
            devices = await self._cloud.list_devices()
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Reading the devices failed: %s", type(err).__name__)
            return self.async_abort(reason="no_cloud")
        finally:
            self._cloud = None
        usable = {_device_id(d): d for d in devices if d.get("localKey")}
        if self.source == SOURCE_REAUTH:
            entry = self._get_reauth_entry()
            device = usable.get(entry.data[CONF_DEVICE_ID])
            if device is None:
                return self.async_abort(reason="no_devices")
            return self.async_update_reload_and_abort(
                entry, data_updates={CONF_LOCAL_KEY: device["localKey"]}
            )
        soothes = {i: d for i, d in usable.items() if d.get("productId") == PRODUCT_ID}
        self._devices = soothes or usable
        if not self._devices:
            return self.async_abort(reason="no_devices")
        return await self.async_step_device()

    async def async_step_device(self, user_input=None) -> ConfigFlowResult:
        """Only asks something when there is more than one lamp."""
        if len(self._devices) == 1:
            user_input = {"device": next(iter(self._devices))}
        if user_input is None:
            names = {i: d.get("name") or i for i, d in self._devices.items()}
            return self.async_show_form(
                step_id="device",
                data_schema=vol.Schema({vol.Required("device"): vol.In(names)}),
            )
        device_id = user_input["device"]
        await self.async_set_unique_id(device_id, raise_on_progress=False)
        self._abort_if_unique_id_configured()
        key = self._devices[device_id]["localKey"]
        self._devices = {}
        self._found = {CONF_DEVICE_ID: device_id, CONF_LOCAL_KEY: key}
        if host := await async_find_lamp(self.hass, device_id, key):
            return await self.async_step_address({CONF_HOST: host})
        return await self.async_step_address()

    async def async_step_address(self, user_input=None) -> ConfigFlowResult:
        """Only shown when the lamp was not found by itself."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**self._found, CONF_HOST: user_input[CONF_HOST].strip()}
            if error := await _check(data):
                errors["base"] = error
            else:
                return self.async_create_entry(title="Maxi-Cosi Soothe", data=data)
        return self.async_show_form(
            step_id="address",
            data_schema=vol.Schema({vol.Required(CONF_HOST): str}),
            errors=errors,
        )

    # -- by hand ---------------------------------------------------------------
    async def async_step_manual(self, user_input=None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {key: value.strip() for key, value in user_input.items()}
            await self.async_set_unique_id(
                data[CONF_DEVICE_ID], raise_on_progress=False
            )
            self._abort_if_unique_id_configured()
            if error := await _check(data):
                errors["base"] = error
            else:
                return self.async_create_entry(title="Maxi-Cosi Soothe", data=data)
        known = user_input or {}
        return self.async_show_form(
            step_id="manual",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_DEVICE_ID, default=known.get(CONF_DEVICE_ID, "")
                    ): str,
                    vol.Required(CONF_HOST, default=known.get(CONF_HOST, "")): str,
                    vol.Required(CONF_LOCAL_KEY): SECRET,
                }
            ),
            errors=errors,
        )

    # -- changes later ---------------------------------------------------------
    async def async_step_reconfigure(self, user_input=None) -> ConfigFlowResult:
        """The lamp has another IP address."""
        return await self._change(
            "reconfigure", self._get_reconfigure_entry(), CONF_HOST, str, user_input
        )

    async def async_step_reauth(self, entry_data) -> ConfigFlowResult:
        """The lamp was paired again and has a new key."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="reauth_confirm", menu_options=["login", "new_key"]
        )

    async def async_step_new_key(self, user_input=None) -> ConfigFlowResult:
        return await self._change(
            "new_key", self._get_reauth_entry(), CONF_LOCAL_KEY, SECRET, user_input
        )

    async def _change(
        self, step, entry, field, selector, user_input
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            change = {field: user_input[field].strip()}
            if error := await _check({**entry.data, **change}):
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(entry, data_updates=change)
        return self.async_show_form(
            step_id=step,
            data_schema=vol.Schema({vol.Required(field): selector}),
            errors=errors,
        )
