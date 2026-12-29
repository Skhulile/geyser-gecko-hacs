"""Home Assistant actions for the full official Gecko API."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from .api import GeckoError, GeckoInvalidAuth
from .const import DOMAIN

CONF_CONFIG_ENTRY_ID = "config_entry_id"

SERVICE_GET_PERFORMANCE_HISTORY = "get_performance_history"
SERVICE_GET_TIMERS = "get_timers"
SERVICE_SET_TIMERS = "set_timers"
SERVICE_RS485_READ = "rs485_read_holding_registers"
SERVICE_RS485_WRITE_SINGLE = "rs485_write_single_register"
SERVICE_RS485_WRITE_MULTIPLE = "rs485_write_multiple_registers"
SERVICE_RS485_WRITE_RAW = "rs485_write_raw"
SERVICE_RS485_WRITE_BYTES = "rs485_write_bytes"
SERVICE_SET_ENERGY_LIMIT = "set_energy_limit"

MODES = ("AC_AND_PV", "PV_ONLY", "ALL_OFF", "AC_ONLY", "TEMP_MANAGED")
DAY_VALUE = vol.All(vol.Coerce(int), vol.In((0, 1)))
WORD = vol.All(vol.Coerce(int), vol.Range(min=0, max=65535))
BYTE = vol.All(vol.Coerce(int), vol.Range(min=0, max=255))
BASE_SCHEMA = {vol.Required(CONF_CONFIG_ENTRY_ID): str}

TIMER_SCHEMA = vol.Schema(
    {
        vol.Required("mon"): DAY_VALUE,
        vol.Required("tue"): DAY_VALUE,
        vol.Required("wed"): DAY_VALUE,
        vol.Required("thur"): DAY_VALUE,
        vol.Required("fri"): DAY_VALUE,
        vol.Required("sat"): DAY_VALUE,
        vol.Required("sun"): DAY_VALUE,
        vol.Required("h"): vol.All(vol.Coerce(int), vol.Range(min=0, max=23)),
        vol.Required("m"): vol.All(vol.Coerce(int), vol.In((0, 1, 2, 3))),
        vol.Required("mode"): vol.In(MODES),
        vol.Required("temp"): vol.All(vol.Coerce(float), vol.Range(min=10, max=65)),
    }
)

RS485_BASE_SCHEMA = {
    **BASE_SCHEMA,
    vol.Required("device_id"): vol.All(
        vol.Coerce(int), vol.Range(min=0, max=255)
    ),
    vol.Optional("baud_rate"): vol.All(vol.Coerce(int), vol.Range(min=1)),
    # The official specification defines this only as a three-character
    # serial-mode string (for example, 8N1). Do not impose an undocumented
    # parity/data-bits enum here; the Gecko API remains the authority.
    vol.Optional("rs485_mode"): vol.All(str, vol.Length(min=3, max=3)),
}


def _schema(extra: dict | None = None) -> vol.Schema:
    """Build a strict action schema."""
    return vol.Schema({**BASE_SCHEMA, **(extra or {})}, extra=vol.PREVENT_EXTRA)


def _rs485_schema(extra: dict) -> vol.Schema:
    """Build a strict RS485 action schema."""
    return vol.Schema({**RS485_BASE_SCHEMA, **extra}, extra=vol.PREVENT_EXTRA)


async def _entry_objects(hass: HomeAssistant, call: ServiceCall):
    """Resolve a loaded Gecko config entry and its runtime objects."""
    entry = hass.config_entries.async_get_entry(call.data[CONF_CONFIG_ENTRY_ID])
    if entry is None or entry.domain != DOMAIN or not hasattr(entry, "runtime_data"):
        raise ServiceValidationError(
            "Select a loaded Geyser Gecko Cloud configuration entry"
        )
    return entry, entry.runtime_data.client, entry.runtime_data.coordinator


def _optional_rs485(data: dict[str, Any]) -> dict[str, Any]:
    """Extract optional RS485 settings."""
    return {
        "baud_rate": data.get("baud_rate"),
        "rs485_mode": data.get("rs485_mode"),
    }


async def async_setup_services(hass: HomeAssistant) -> None:
    """Register all on-demand operations in the official API specification."""

    def register(
        name: str,
        schema: vol.Schema,
        operation: Callable[[Any, str, dict[str, Any]], Awaitable[dict[str, Any]]],
        *,
        response: SupportsResponse,
        refresh: bool = False,
    ) -> None:
        async def handle(call: ServiceCall) -> dict[str, Any]:
            entry, client, coordinator = await _entry_objects(hass, call)
            serial = entry.data["serial_number"]
            data = dict(call.data)
            data.pop(CONF_CONFIG_ENTRY_ID)
            try:
                result = await operation(client, serial, data)
            except GeckoInvalidAuth as err:
                entry.async_start_reauth(hass)
                raise HomeAssistantError(
                    "The Gecko API key was rejected; reauthentication has started"
                ) from err
            except GeckoError as err:
                raise HomeAssistantError(f"Gecko API action failed: {err}") from err
            if refresh:
                await coordinator.async_request_refresh()
            return result

        hass.services.async_register(
            DOMAIN,
            name,
            handle,
            schema=schema,
            supports_response=response,
        )

    async def get_history(client, serial, _data):
        return await client.async_get_performance_history(serial)

    async def get_timers(client, serial, _data):
        return await client.async_get_timers(serial)

    async def set_timers(client, serial, data):
        return await client.async_set_timers(serial, data["timers"])

    async def rs485_read(client, serial, data):
        return await client.async_rs485_read_holding_registers(
            serial,
            device_id=data["device_id"],
            starting_address=data["starting_address"],
            num_registers=data["num_registers"],
            **_optional_rs485(data),
        )

    async def rs485_write_single(client, serial, data):
        return await client.async_rs485_write_single_register(
            serial,
            device_id=data["device_id"],
            starting_address=data["starting_address"],
            register_value=data["register_value"],
            **_optional_rs485(data),
        )

    async def rs485_write_multiple(client, serial, data):
        return await client.async_rs485_write_multiple_registers(
            serial,
            device_id=data["device_id"],
            starting_address=data["starting_address"],
            register_values=data["register_values"],
            **_optional_rs485(data),
        )

    async def rs485_write_raw(client, serial, data):
        return await client.async_rs485_write_raw(
            serial,
            device_id=data["device_id"],
            function_code=data["function_code"],
            data_upper_word=data["data_upper_word"],
            data_lower_word=data["data_lower_word"],
            **_optional_rs485(data),
        )

    async def rs485_write_bytes(client, serial, data):
        return await client.async_rs485_write_bytes(
            serial,
            device_id=data["device_id"],
            function_code=data["function_code"],
            data_bytes=data["data_bytes"],
            **_optional_rs485(data),
        )

    async def set_energy_limit(client, serial, data):
        return await client.async_set_energy_limit(
            serial,
            kwh_limit=data["kwh_limit"],
            clear=data["clear"],
        )

    register(
        SERVICE_GET_PERFORMANCE_HISTORY,
        _schema(),
        get_history,
        response=SupportsResponse.ONLY,
    )
    register(
        SERVICE_GET_TIMERS,
        _schema(),
        get_timers,
        response=SupportsResponse.ONLY,
    )
    register(
        SERVICE_SET_TIMERS,
        _schema(
            {
                vol.Required("timers"): vol.All(
                    [TIMER_SCHEMA], vol.Length(max=10)
                )
            }
        ),
        set_timers,
        response=SupportsResponse.OPTIONAL,
    )
    register(
        SERVICE_RS485_READ,
        _rs485_schema(
            {
                vol.Required("starting_address"): WORD,
                vol.Required("num_registers"): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=65535)
                ),
            }
        ),
        rs485_read,
        response=SupportsResponse.ONLY,
    )
    register(
        SERVICE_RS485_WRITE_SINGLE,
        _rs485_schema(
            {
                vol.Required("starting_address"): WORD,
                vol.Required("register_value"): WORD,
            }
        ),
        rs485_write_single,
        response=SupportsResponse.OPTIONAL,
    )
    register(
        SERVICE_RS485_WRITE_MULTIPLE,
        _rs485_schema(
            {
                vol.Required("starting_address"): WORD,
                vol.Required("register_values"): vol.All(
                    [WORD], vol.Length(min=1)
                ),
            }
        ),
        rs485_write_multiple,
        response=SupportsResponse.OPTIONAL,
    )
    register(
        SERVICE_RS485_WRITE_RAW,
        _rs485_schema(
            {
                vol.Required("function_code"): BYTE,
                vol.Required("data_upper_word"): WORD,
                vol.Required("data_lower_word"): WORD,
            }
        ),
        rs485_write_raw,
        response=SupportsResponse.ONLY,
    )
    register(
        SERVICE_RS485_WRITE_BYTES,
        _rs485_schema(
            {
                vol.Required("function_code"): BYTE,
                vol.Required("data_bytes"): vol.All(
                    [BYTE], vol.Length(min=1)
                ),
            }
        ),
        rs485_write_bytes,
        response=SupportsResponse.ONLY,
    )
    register(
        SERVICE_SET_ENERGY_LIMIT,
        _schema(
            {
                vol.Required("kwh_limit"): vol.All(
                    vol.Coerce(float), vol.Range(min=0)
                ),
                vol.Required("clear", default=False): bool,
            }
        ),
        set_energy_limit,
        response=SupportsResponse.OPTIONAL,
        refresh=True,
    )
