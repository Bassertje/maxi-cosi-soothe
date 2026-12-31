"""Set up the lamp with its local address and key. No account, no cloud."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_DEVICE_ID, CONF_HOST
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import Lamp, LampError, LampKeyError, is_local
from .const import ALL_DPS, CONF_LOCAL_KEY, DOMAIN, DP_LIGHT, DP_PLAY

KEY_FIELD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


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


class SootheConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config flow."""

    VERSION = 1

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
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
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_DEVICE_ID, default=known.get(CONF_DEVICE_ID, "")
                    ): str,
                    vol.Required(CONF_HOST, default=known.get(CONF_HOST, "")): str,
                    vol.Required(CONF_LOCAL_KEY): KEY_FIELD,
                }
            ),
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input=None) -> ConfigFlowResult:
        """The lamp has another IP address."""
        return await self._change("reconfigure", CONF_HOST, str, user_input)

    async def async_step_reauth(self, entry_data) -> ConfigFlowResult:
        """The lamp was paired again and has a new key."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None) -> ConfigFlowResult:
        return await self._change(
            "reauth_confirm", CONF_LOCAL_KEY, KEY_FIELD, user_input
        )

    async def _change(self, step, field, selector, user_input) -> ConfigFlowResult:
        entry = (
            self._get_reauth_entry()
            if step == "reauth_confirm"
            else self._get_reconfigure_entry()
        )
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
