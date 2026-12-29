"""Base entity for Geyser Gecko Cloud."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator

from .const import DOMAIN


def first_value(data: dict[str, Any], *keys: str) -> Any:
    """Return the first present, non-None value."""
    for key in keys:
        if key in data and data[key] is not None:
            return data[key]
    return None


class GeckoEntity(CoordinatorEntity[DataUpdateCoordinator[dict[str, dict[str, Any]]]]):
    """Base entity associated with one Gecko controller."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: DataUpdateCoordinator[dict[str, dict[str, Any]]],
        serial: str,
        entity_key: str,
    ) -> None:
        super().__init__(coordinator)
        self.serial = serial
        self._attr_unique_id = f"{serial}_{entity_key}"

    @property
    def device_data(self) -> dict[str, Any]:
        return self.coordinator.data.get(self.serial, {})

    @property
    def available(self) -> bool:
        # The official API deliberately returns cached status while a Gecko is
        # offline. Keep those values visible; the connectivity entity reports
        # the actual controller status separately.
        return bool(self.coordinator.last_update_success and self.device_data)

    @property
    def device_info(self) -> DeviceInfo:
        data = self.device_data
        return DeviceInfo(
            identifiers={(DOMAIN, self.serial)},
            name=first_value(data, "friendlyName") or f"Gecko {self.serial[-4:]}",
            manufacturer="SevenLabs Technology",
            model=first_value(data, "productName") or "Gecko",
        )
