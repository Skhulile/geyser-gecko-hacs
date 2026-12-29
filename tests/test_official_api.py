"""Standalone tests for the official SevenLabs Gecko API client."""

from __future__ import annotations

import asyncio
import importlib.util
import json
from pathlib import Path
import sys
import types


ROOT = Path(__file__).parents[1]
COMPONENT = ROOT / "custom_components" / "geyser_gecko"


def _load_api_module():
    aiohttp = types.ModuleType("aiohttp")
    aiohttp.ClientError = type("ClientError", (Exception,), {})
    aiohttp.ClientResponse = object
    aiohttp.ClientSession = object
    aiohttp.ClientTimeout = lambda **kwargs: kwargs
    sys.modules["aiohttp"] = aiohttp

    package = types.ModuleType("custom_components")
    package.__path__ = []
    component = types.ModuleType("custom_components.geyser_gecko")
    component.__path__ = [str(COMPONENT)]
    sys.modules["custom_components"] = package
    sys.modules["custom_components.geyser_gecko"] = component

    const = types.ModuleType("custom_components.geyser_gecko.const")
    const.OFFICIAL_API_URL = "https://geckows.co.za/api/v1"
    sys.modules[const.__name__] = const

    spec = importlib.util.spec_from_file_location(
        "custom_components.geyser_gecko.api", COMPONENT / "api.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


api = _load_api_module()


class _Response:
    def __init__(self, status: int = 200, body: object | None = None) -> None:
        self.status = status
        self._body = {} if body is None else body

    async def text(self) -> str:
        if isinstance(self._body, str):
            return self._body
        return json.dumps(self._body)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False


class _Session:
    def __init__(self, responses: list[_Response] | None = None) -> None:
        self.responses = list(responses or [])
        self.calls: list[dict] = []

    def request(self, method, url, **kwargs):
        self.calls.append({"method": method, "url": url, **kwargs})
        return self.responses.pop(0) if self.responses else _Response()


def _client(session: _Session):
    return api.GeckoCloudClient(session, api_key="secret", serial="a1b2c3d4e5f6")


def test_status_is_preserved_and_uses_bearer_authentication():
    status = {
        "geckoOnline": True,
        "geckoMode": "PV_ONLY",
        "outputState": "pv_out",
        "latestTemp": 53.2,
        "acMaxTemp": 48,
        "pvMaxTemp": 65,
    }
    session = _Session([_Response(body=status)])

    result = asyncio.run(_client(session).async_get_snapshot())

    assert result == {"a1b2c3d4e5f6": status}
    call = session.calls[0]
    assert call["method"] == "GET"
    assert call["url"].endswith("/getStatus")
    assert call["params"] == {"geckoSerialNumber": "a1b2c3d4e5f6"}
    assert call["headers"]["Authorization"] == "Bearer secret"


def test_control_and_supplemental_endpoints_match_the_openapi_contract():
    session = _Session()
    client = _client(session)

    async def run_calls():
        await client.async_set_mode("a1b2c3d4e5f6", "AC_AND_PV")
        await client.async_set_temperature(
            "a1b2c3d4e5f6", ac_max=48, pv_max=65
        )
        await client.async_get_performance_history("a1b2c3d4e5f6")
        await client.async_get_timers("a1b2c3d4e5f6")
        await client.async_set_timers(
            "a1b2c3d4e5f6",
            [
                {
                    "mon": 1,
                    "tue": 0,
                    "wed": 1,
                    "thur": 0,
                    "fri": 1,
                    "sat": 0,
                    "sun": 0,
                    "h": 4,
                    "m": 0,
                    "mode": "AC_AND_PV",
                    "temp": 48,
                }
            ],
        )
        await client.async_rs485_read_holding_registers(
            "a1b2c3d4e5f6",
            device_id=1,
            starting_address=100,
            num_registers=4,
            baud_rate=9600,
            rs485_mode="8N1",
        )
        await client.async_rs485_write_single_register(
            "a1b2c3d4e5f6",
            device_id=1,
            starting_address=100,
            register_value=42,
        )
        await client.async_rs485_write_multiple_registers(
            "a1b2c3d4e5f6",
            device_id=1,
            starting_address=100,
            register_values=[1, 2, 3],
        )
        await client.async_rs485_write_raw(
            "a1b2c3d4e5f6",
            device_id=1,
            function_code=3,
            data_upper_word=100,
            data_lower_word=2,
        )
        await client.async_rs485_write_bytes(
            "a1b2c3d4e5f6",
            device_id=1,
            function_code=16,
            data_bytes=[0, 1, 255],
        )
        await client.async_set_energy_limit(
            "a1b2c3d4e5f6", kwh_limit=25.5, clear=False
        )

    asyncio.run(run_calls())

    assert [call["url"].rsplit("/api/v1", 1)[1] for call in session.calls] == [
        "/setMode",
        "/setTemperature",
        "/getPerformanceHistory",
        "/getTimers",
        "/setTimers",
        "/rs485/readHoldingRegisters",
        "/rs485/writeSingleRegister",
        "/rs485/writeMultipleRegisters",
        "/rs485/writeRaw",
        "/rs485/writeBytes",
        "/setEnergyLimit",
    ]
    assert session.calls[0]["json"] == {
        "geckoMode": "AC_AND_PV",
        "geckoSerialNumber": "a1b2c3d4e5f6",
    }
    assert session.calls[1]["json"] == {
        "acMax": 48,
        "pvMax": 65,
        "geckoSerialNumber": "a1b2c3d4e5f6",
    }
    assert session.calls[2]["params"] == {
        "geckoSerialNumber": "a1b2c3d4e5f6"
    }
    assert session.calls[4]["json"]["timerList"][0]["h"] == 4
    assert session.calls[5]["json"] == {
        "geckoSerialNumber": "a1b2c3d4e5f6",
        "deviceID": 1,
        "startingAddress": 100,
        "numRegisters": 4,
        "baudRate": 9600,
        "rs485Mode": "8N1",
    }
    assert session.calls[7]["json"]["numRegisters"] == 3
    assert session.calls[9]["json"]["dataBytes"] == [0, 1, 255]
    assert session.calls[10]["json"] == {
        "geckoSerialNumber": "a1b2c3d4e5f6",
        "kWhLimit": 25.5,
        "clear": 0,
    }


def test_authentication_and_offline_errors_are_distinct():
    for status, error_type in ((403, api.GeckoInvalidAuth), (503, api.GeckoCannotConnect)):
        session = _Session([_Response(status=status)])
        try:
            asyncio.run(_client(session).async_get_snapshot())
        except error_type:
            pass
        else:
            raise AssertionError(f"HTTP {status} did not raise {error_type.__name__}")
