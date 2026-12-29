"""Standalone coordinator resilience tests without Home Assistant installed."""

from __future__ import annotations

import asyncio
from enum import Enum
import importlib.util
from pathlib import Path
import sys
from types import ModuleType
import unittest


ROOT = Path(__file__).parents[1]
COMPONENT = ROOT / "custom_components" / "geyser_gecko"


class _GeckoError(Exception):
    pass


class _GeckoInvalidAuth(_GeckoError):
    pass


class _ConfigEntryAuthFailed(Exception):
    pass


class _UpdateFailed(Exception):
    pass


class _DataUpdateCoordinator:
    def __init__(self, *_args, **_kwargs) -> None:
        self.data = None

    def __class_getitem__(cls, _item):
        return cls


def _load_coordinator_module():
    """Load the coordinator with minimal dependency stubs."""
    homeassistant = ModuleType("homeassistant")
    ha_config_entries = ModuleType("homeassistant.config_entries")
    ha_core = ModuleType("homeassistant.core")
    ha_exceptions = ModuleType("homeassistant.exceptions")
    ha_helpers = ModuleType("homeassistant.helpers")
    ha_update = ModuleType("homeassistant.helpers.update_coordinator")
    ha_const = ModuleType("homeassistant.const")

    class Platform(str, Enum):
        SENSOR = "sensor"
        BINARY_SENSOR = "binary_sensor"
        SELECT = "select"
        NUMBER = "number"

    ha_config_entries.ConfigEntry = object
    ha_config_entries.ConfigEntryAuthFailed = _ConfigEntryAuthFailed
    ha_core.HomeAssistant = object
    ha_exceptions.HomeAssistantError = Exception
    ha_update.DataUpdateCoordinator = _DataUpdateCoordinator
    ha_update.UpdateFailed = _UpdateFailed
    ha_const.Platform = Platform

    sys.modules["homeassistant"] = homeassistant
    sys.modules["homeassistant.config_entries"] = ha_config_entries
    sys.modules["homeassistant.core"] = ha_core
    sys.modules["homeassistant.exceptions"] = ha_exceptions
    sys.modules["homeassistant.helpers"] = ha_helpers
    sys.modules["homeassistant.helpers.update_coordinator"] = ha_update
    sys.modules["homeassistant.const"] = ha_const

    package = ModuleType("custom_components")
    package.__path__ = []
    component_package = ModuleType("custom_components.geyser_gecko")
    component_package.__path__ = [str(COMPONENT)]
    sys.modules["custom_components"] = package
    sys.modules["custom_components.geyser_gecko"] = component_package

    api = ModuleType("custom_components.geyser_gecko.api")
    api.GeckoCloudClient = object
    api.GeckoError = _GeckoError
    api.GeckoInvalidAuth = _GeckoInvalidAuth
    sys.modules["custom_components.geyser_gecko.api"] = api

    for module_name in ("const", "coordinator"):
        qualified = f"custom_components.geyser_gecko.{module_name}"
        spec = importlib.util.spec_from_file_location(
            qualified, COMPONENT / f"{module_name}.py"
        )
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        sys.modules[qualified] = module
        spec.loader.exec_module(module)

    return sys.modules["custom_components.geyser_gecko.coordinator"]


coordinator_module = _load_coordinator_module()


class _FakeClient:
    def __init__(self, outcomes) -> None:
        self.outcomes = list(outcomes)

    async def async_get_snapshot(self):
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class _FakePerformanceClient:
    def __init__(self, outcome) -> None:
        self.outcome = outcome

    async def async_get_performance_history(self, _serial):
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


class CoordinatorResilienceTests(unittest.TestCase):
    def _coordinator(self, outcomes):
        entry = type("Entry", (), {})()
        return coordinator_module.GeckoDataCoordinator(
            object(), entry, _FakeClient(outcomes)
        )

    def test_two_failures_retain_data_and_third_marks_unavailable(self) -> None:
        coordinator = self._coordinator(
            [_GeckoError("one"), _GeckoError("two"), _GeckoError("three")]
        )
        previous = {"device": {"isOnline": True, "temperature": 58.0}}
        coordinator.data = previous

        self.assertIs(asyncio.run(coordinator._async_update_data()), previous)
        self.assertIs(asyncio.run(coordinator._async_update_data()), previous)
        with self.assertRaises(_UpdateFailed):
            asyncio.run(coordinator._async_update_data())

    def test_success_resets_failure_counter_and_replaces_data(self) -> None:
        coordinator = self._coordinator(
            [
                _GeckoError("temporary"),
                {"device": {"temperature": 59.0}},
                _GeckoError("temporary again"),
            ]
        )
        coordinator.data = {"device": {"geckoOnline": True, "latestTemp": 58.0}}

        asyncio.run(coordinator._async_update_data())
        snapshot = asyncio.run(coordinator._async_update_data())
        coordinator.data = snapshot
        retained = asyncio.run(coordinator._async_update_data())

        self.assertEqual(snapshot, {"device": {"temperature": 59.0}})
        self.assertIs(retained, snapshot)

    def test_initial_failure_is_not_hidden(self) -> None:
        coordinator = self._coordinator([_GeckoError("startup")])
        with self.assertRaises(_UpdateFailed):
            asyncio.run(coordinator._async_update_data())

    def test_authentication_failure_is_not_hidden(self) -> None:
        coordinator = self._coordinator([_GeckoInvalidAuth("expired")])
        coordinator.data = {"device": {"isOnline": True}}
        with self.assertRaises(_ConfigEntryAuthFailed):
            asyncio.run(coordinator._async_update_data())

    def test_performance_history_is_keyed_by_serial(self) -> None:
        history = {"acUsageWeek": 120, "pvOutkWhMonth": 42.5}
        coordinator = coordinator_module.GeckoPerformanceCoordinator(
            object(),
            _FakePerformanceClient(history),
            "a1b2c3d4e5f6",
        )

        self.assertEqual(
            asyncio.run(coordinator._async_update_data()),
            {"a1b2c3d4e5f6": history},
        )

    def test_performance_history_keeps_device_metadata(self) -> None:
        history = {"acUsageWeek": 120}
        coordinator = coordinator_module.GeckoPerformanceCoordinator(
            object(),
            _FakePerformanceClient(history),
            "a1b2c3d4e5f6",
            {"friendlyName": "Home Geyser", "rssi": -52},
        )

        self.assertEqual(
            asyncio.run(coordinator._async_update_data()),
            {
                "a1b2c3d4e5f6": {
                    "friendlyName": "Home Geyser",
                    "rssi": -52,
                    **history,
                }
            },
        )

    def test_performance_failure_does_not_use_live_snapshot_grace(self) -> None:
        coordinator = coordinator_module.GeckoPerformanceCoordinator(
            object(),
            _FakePerformanceClient(_GeckoError("history unavailable")),
            "a1b2c3d4e5f6",
        )

        with self.assertRaises(_UpdateFailed):
            asyncio.run(coordinator._async_update_data())


if __name__ == "__main__":
    unittest.main()
