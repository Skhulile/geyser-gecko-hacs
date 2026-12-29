"""Official SevenLabs cloud API client for Geyser Gecko."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import OFFICIAL_API_URL


class GeckoError(Exception):
    """Base Gecko client exception."""


class GeckoCannotConnect(GeckoError):
    """Raised when the Gecko cloud cannot be reached."""


class GeckoInvalidAuth(GeckoError):
    """Raised when the Gecko cloud rejects authentication."""


class GeckoProtocolError(GeckoError):
    """Raised for an unexpected cloud protocol response."""


class GeckoCloudClient:
    """Client for SevenLabs' official Gecko API."""

    def __init__(self, session: ClientSession, *, api_key: str, serial: str) -> None:
        self._session = session
        self.api_key = api_key
        self.serial = serial

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: Mapping[str, Any] | None = None,
        params: Mapping[str, Any] | None = None,
    ) -> Any:
        try:
            async with self._session.request(
                method,
                OFFICIAL_API_URL + path,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                json=json_body,
                params=params,
                timeout=ClientTimeout(total=20),
            ) as response:
                if response.status in (401, 403):
                    raise GeckoInvalidAuth("The official Gecko API rejected the API key")
                if response.status == 503:
                    raise GeckoCannotConnect(
                        "The Gecko is offline and no cached status is available"
                    )
                if response.status < 200 or response.status >= 300:
                    body = (await response.text())[:300]
                    raise GeckoProtocolError(
                        f"Official Gecko API returned HTTP {response.status}: {body}"
                    )
                body = await response.text()
                if not body.strip():
                    return {}
                try:
                    return json.loads(body)
                except json.JSONDecodeError as err:
                    raise GeckoProtocolError(
                        "Official Gecko API returned invalid JSON"
                    ) from err
        except GeckoError:
            raise
        except (ClientError, TimeoutError, asyncio.TimeoutError) as err:
            raise GeckoCannotConnect("Unable to reach the official Gecko API") from err

    async def async_get_snapshot(self) -> dict[str, dict[str, Any]]:
        """Get the official status for the configured Gecko."""
        result = await self._request(
            "GET", "/getStatus", params={"geckoSerialNumber": self.serial}
        )
        if not isinstance(result, dict):
            raise GeckoProtocolError("Official Gecko status was not an object")
        return {self.serial: dict(result)}

    async def async_set_mode(self, serial: str, mode: str) -> None:
        """Set the Gecko operating mode."""
        await self._request(
            "POST",
            "/setMode",
            json_body={"geckoMode": mode, "geckoSerialNumber": serial},
        )

    async def async_set_temperature(
        self, serial: str, *, ac_max: float, pv_max: float
    ) -> None:
        """Set the Gecko AC and PV target temperatures."""
        await self._request(
            "POST",
            "/setTemperature",
            json_body={
                "acMax": ac_max,
                "pvMax": pv_max,
                "geckoSerialNumber": serial,
            },
        )

    async def async_get_performance_history(self, serial: str) -> dict[str, Any]:
        """Return the Gecko performance history."""
        return await self._request_object(
            "GET", "/getPerformanceHistory", params={"geckoSerialNumber": serial}
        )

    async def async_get_timers(self, serial: str) -> dict[str, Any]:
        """Return the configured Gecko timers."""
        return await self._request_object(
            "GET", "/getTimers", params={"geckoSerialNumber": serial}
        )

    async def async_set_timers(
        self, serial: str, timer_list: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """Replace all configured Gecko timers."""
        return await self._request_object(
            "POST",
            "/setTimers",
            json_body={"geckoSerialNumber": serial, "timerList": timer_list},
        )

    async def async_rs485_read_holding_registers(
        self,
        serial: str,
        *,
        device_id: int,
        starting_address: int,
        num_registers: int,
        baud_rate: int | None = None,
        rs485_mode: str | None = None,
    ) -> dict[str, Any]:
        """Read holding registers through the Gecko RS485 interface."""
        return await self._request_object(
            "POST",
            "/rs485/readHoldingRegisters",
            json_body=self._rs485_body(
                serial,
                device_id=device_id,
                baud_rate=baud_rate,
                rs485_mode=rs485_mode,
                startingAddress=starting_address,
                numRegisters=num_registers,
            ),
        )

    async def async_rs485_write_single_register(
        self,
        serial: str,
        *,
        device_id: int,
        starting_address: int,
        register_value: int,
        baud_rate: int | None = None,
        rs485_mode: str | None = None,
    ) -> dict[str, Any]:
        """Write one holding register through RS485."""
        return await self._request_object(
            "POST",
            "/rs485/writeSingleRegister",
            json_body=self._rs485_body(
                serial,
                device_id=device_id,
                baud_rate=baud_rate,
                rs485_mode=rs485_mode,
                startingAddress=starting_address,
                registerValue=register_value,
            ),
        )

    async def async_rs485_write_multiple_registers(
        self,
        serial: str,
        *,
        device_id: int,
        starting_address: int,
        register_values: list[int],
        baud_rate: int | None = None,
        rs485_mode: str | None = None,
    ) -> dict[str, Any]:
        """Write multiple holding registers through RS485."""
        return await self._request_object(
            "POST",
            "/rs485/writeMultipleRegisters",
            json_body=self._rs485_body(
                serial,
                device_id=device_id,
                baud_rate=baud_rate,
                rs485_mode=rs485_mode,
                startingAddress=starting_address,
                numRegisters=len(register_values),
                registerValues=register_values,
            ),
        )

    async def async_rs485_write_raw(
        self,
        serial: str,
        *,
        device_id: int,
        function_code: int,
        data_upper_word: int,
        data_lower_word: int,
        baud_rate: int | None = None,
        rs485_mode: str | None = None,
    ) -> dict[str, Any]:
        """Send a raw two-word Modbus message through RS485."""
        return await self._request_object(
            "POST",
            "/rs485/writeRaw",
            json_body=self._rs485_body(
                serial,
                device_id=device_id,
                baud_rate=baud_rate,
                rs485_mode=rs485_mode,
                functionCode=function_code,
                dataUpperWord=data_upper_word,
                dataLowerWord=data_lower_word,
            ),
        )

    async def async_rs485_write_bytes(
        self,
        serial: str,
        *,
        device_id: int,
        function_code: int,
        data_bytes: list[int],
        baud_rate: int | None = None,
        rs485_mode: str | None = None,
    ) -> dict[str, Any]:
        """Send raw Modbus byte data through RS485."""
        return await self._request_object(
            "POST",
            "/rs485/writeBytes",
            json_body=self._rs485_body(
                serial,
                device_id=device_id,
                baud_rate=baud_rate,
                rs485_mode=rs485_mode,
                functionCode=function_code,
                dataBytes=data_bytes,
            ),
        )

    async def async_set_energy_limit(
        self, serial: str, *, kwh_limit: float, clear: bool
    ) -> dict[str, Any]:
        """Set or clear the GeckoSwitch user energy limit."""
        return await self._request_object(
            "POST",
            "/setEnergyLimit",
            json_body={
                "geckoSerialNumber": serial,
                "kWhLimit": kwh_limit,
                "clear": 1 if clear else 0,
            },
        )

    async def _request_object(
        self,
        method: str,
        path: str,
        *,
        json_body: Mapping[str, Any] | None = None,
        params: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Perform an API request whose response must be a JSON object."""
        result = await self._request(
            method, path, json_body=json_body, params=params
        )
        if not isinstance(result, dict):
            raise GeckoProtocolError(f"Official Gecko endpoint {path} returned no object")
        return dict(result)

    @staticmethod
    def _rs485_body(
        serial: str,
        *,
        device_id: int,
        baud_rate: int | None,
        rs485_mode: str | None,
        **values: Any,
    ) -> dict[str, Any]:
        """Build an official RS485 request body without null optional fields."""
        body: dict[str, Any] = {
            "geckoSerialNumber": serial,
            "deviceID": device_id,
            **values,
        }
        if baud_rate is not None:
            body["baudRate"] = baud_rate
        if rs485_mode is not None:
            body["rs485Mode"] = rs485_mode
        return body
