"""Config and options flows for Geyser Gecko Cloud."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    GeckoCannotConnect,
    GeckoCloudClient,
    GeckoError,
    GeckoInvalidAuth,
)
from .const import (
    CONF_API_KEY,
    CONF_SERIAL_NUMBER,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


def _official_schema(default_serial: str = "") -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_API_KEY): TextSelector(
                TextSelectorConfig(type=TextSelectorType.PASSWORD)
            ),
            vol.Required(CONF_SERIAL_NUMBER, default=default_serial): TextSelector(),
        }
    )


async def _validate_official(hass, user_input: dict[str, Any]) -> dict[str, Any]:
    # The official API uses the compact lower-case MAC-style Gecko identifier.
    # Accept common punctuation so users can paste the value shown by a router.
    serial = (
        user_input[CONF_SERIAL_NUMBER]
        .strip()
        .lower()
        .replace(":", "")
        .replace("-", "")
    )
    client = GeckoCloudClient(
        async_get_clientsession(hass),
        api_key=user_input[CONF_API_KEY].strip(),
        serial=serial,
    )
    snapshot = await client.async_get_snapshot()
    status = snapshot[serial]
    return {
        CONF_API_KEY: user_input[CONF_API_KEY].strip(),
        CONF_SERIAL_NUMBER: serial,
        "title": status.get("friendlyName") or status.get("installerFriendlyName") or "Geyser Gecko",
    }


class GeckoConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle an official Gecko API config flow."""

    VERSION = 2
    MINOR_VERSION = 1

    async def async_step_user(self, user_input=None):
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                validated = await _validate_official(self.hass, user_input)
            except GeckoInvalidAuth:
                errors["base"] = "invalid_auth"
            except GeckoCannotConnect:
                errors["base"] = "cannot_connect"
            except GeckoError:
                errors["base"] = "unknown"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected exception during Gecko API setup")
                errors["base"] = "unknown"
            else:
                serial = validated.pop(CONF_SERIAL_NUMBER)
                title = validated.pop("title")
                await self.async_set_unique_id(serial)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=title,
                    data={**validated, CONF_SERIAL_NUMBER: serial},
                )
        return self.async_show_form(
            step_id="user", data_schema=_official_schema(), errors=errors
        )

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            try:
                validated = await _validate_official(self.hass, user_input)
            except GeckoInvalidAuth:
                errors["base"] = "invalid_auth"
            except GeckoCannotConnect:
                errors["base"] = "cannot_connect"
            except GeckoError:
                errors["base"] = "unknown"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected exception during Gecko API reauthentication")
                errors["base"] = "unknown"
            else:
                serial = validated.pop(CONF_SERIAL_NUMBER)
                validated.pop("title")
                # v0.1 used the mobile device ID as unique ID. v0.2 uses the
                # Gecko serial, so migrate it when the official key is supplied.
                self.hass.config_entries.async_update_entry(entry, unique_id=serial)
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={**validated, CONF_SERIAL_NUMBER: serial},
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=_official_schema(entry.data.get(CONF_SERIAL_NUMBER, "")),
            errors=errors,
        )
