"""Data coordinator for Geyser Gecko Cloud."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryAuthFailed
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import GeckoCloudClient, GeckoError, GeckoInvalidAuth
from .const import (
    DOMAIN,
    PERFORMANCE_UPDATE_INTERVAL,
    TRANSIENT_FAILURE_GRACE_POLLS,
    UPDATE_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)


class GeckoDataCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Coordinate Gecko cloud snapshots."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: GeckoCloudClient,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self._hass = hass
        self._entry = entry
        self.client = client
        self._consecutive_update_failures = 0

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        try:
            snapshot = await self.client.async_get_snapshot()
        except GeckoInvalidAuth as err:
            raise ConfigEntryAuthFailed from err
        except GeckoError as err:
            self._consecutive_update_failures += 1
            if (
                self.data
                and self._consecutive_update_failures
                <= TRANSIENT_FAILURE_GRACE_POLLS
            ):
                _LOGGER.warning(
                    "Gecko telemetry refresh failed (%d/%d); retaining the "
                    "last successful snapshot: %s",
                    self._consecutive_update_failures,
                    TRANSIENT_FAILURE_GRACE_POLLS,
                    err,
                )
                return self.data
            raise UpdateFailed(str(err)) from err

        if self._consecutive_update_failures:
            _LOGGER.info(
                "Gecko telemetry recovered after %d failed refresh attempt(s)",
                self._consecutive_update_failures,
            )
        self._consecutive_update_failures = 0
        return snapshot

    async def async_set_mode(self, serial: str, mode: str) -> None:
        try:
            await self.client.async_set_mode(serial, mode)
        except GeckoInvalidAuth as err:
            self._entry.async_start_reauth(self._hass)
            raise HomeAssistantError(
                "Gecko login expired; Home Assistant has started reauthentication"
            ) from err
        except GeckoError as err:
            raise HomeAssistantError(f"Unable to change Gecko mode: {err}") from err
        await asyncio.sleep(2)
        await self.async_request_refresh()

    async def async_set_temperature(
        self, serial: str, *, ac_max: float, pv_max: float
    ) -> None:
        try:
            await self.client.async_set_temperature(
                serial, ac_max=ac_max, pv_max=pv_max
            )
        except GeckoInvalidAuth as err:
            self._entry.async_start_reauth(self._hass)
            raise HomeAssistantError(
                "Gecko login expired; Home Assistant has started reauthentication"
            ) from err
        except GeckoError as err:
            raise HomeAssistantError(
                f"Unable to change Gecko temperature targets: {err}"
            ) from err
        await asyncio.sleep(2)
        await self.async_request_refresh()


class GeckoPerformanceCoordinator(
    DataUpdateCoordinator[dict[str, dict[str, Any]]]
):
    """Coordinate slow-moving Gecko performance summaries."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: GeckoCloudClient,
        serial: str,
        device_metadata: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_performance",
            update_interval=PERFORMANCE_UPDATE_INTERVAL,
        )
        self.client = client
        self.serial = serial
        self.device_metadata = device_metadata or {}

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        try:
            history = await self.client.async_get_performance_history(self.serial)
        except GeckoError as err:
            # Performance summaries are supplementary. A failure here must not
            # make the 30-second live status coordinator unavailable.
            raise UpdateFailed(str(err)) from err
        return {self.serial: {**self.device_metadata, **history}}
