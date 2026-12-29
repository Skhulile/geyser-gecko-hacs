"""Binary sensor entities for Geyser Gecko Cloud."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import GeckoConfigEntry
from .entity import GeckoEntity, first_value


def _truthy(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() not in {"", "0", "false", "off", "no"}
    return bool(value)


def _heating(value: Any) -> bool:
    return str(value) in {"ac_out", "pv_out"}


def _system_error(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() not in {
            "", "0", "false", "none", "no error", "ok", "normal"
        }
    return bool(value)


@dataclass(frozen=True)
class GeckoBinaryDescription:
    """Describe an official Gecko binary status value."""

    key: str
    name: str
    source_keys: tuple[str, ...]
    device_class: BinarySensorDeviceClass | None
    converter: Callable[[Any], bool] = _truthy
    category: EntityCategory | None = None


CORE_DESCRIPTIONS = (
    GeckoBinaryDescription(
        "ac_available", "AC available", ("acInStatus",), BinarySensorDeviceClass.POWER
    ),
    GeckoBinaryDescription(
        "pv_available", "PV available", ("pvInStatus",), BinarySensorDeviceClass.POWER
    ),
    GeckoBinaryDescription(
        "heating", "Heating", ("outputState",), BinarySensorDeviceClass.HEAT, _heating
    ),
)

OPTIONAL_DESCRIPTIONS = (
    GeckoBinaryDescription(
        "system_error",
        "System problem",
        ("systemError",),
        BinarySensorDeviceClass.PROBLEM,
        converter=_system_error,
        category=EntityCategory.DIAGNOSTIC,
    ),
)


def _is_supported(data: dict[str, Any], description: GeckoBinaryDescription) -> bool:
    return first_value(data, *description.source_keys) is not None


class GeckoBinarySensor(GeckoEntity, BinarySensorEntity):
    """Represent one official Gecko binary status value."""

    def __init__(self, coordinator, serial: str, description: GeckoBinaryDescription) -> None:
        super().__init__(coordinator, serial, description.key)
        self.description = description
        self._attr_name = description.name
        self._attr_device_class = description.device_class
        self._attr_entity_category = description.category

    @property
    def available(self) -> bool:
        return super().available and _is_supported(self.device_data, self.description)

    @property
    def is_on(self) -> bool | None:
        value = first_value(self.device_data, *self.description.source_keys)
        return None if value is None else self.description.converter(value)


class GeckoOnlineBinarySensor(GeckoEntity, BinarySensorEntity):
    """Report the controller's online state from the official API."""

    _attr_name = "Cloud connection"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, serial: str) -> None:
        super().__init__(coordinator, serial, "online")

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success and "geckoOnline" in self.device_data

    @property
    def is_on(self) -> bool:
        return bool(self.device_data.get("geckoOnline"))


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GeckoConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data.coordinator
    known: set[tuple[str, str]] = set()

    def add_new_devices() -> None:
        entities = []
        for serial, data in coordinator.data.items():
            online_id = (serial, "online")
            if online_id not in known:
                known.add(online_id)
                entities.append(GeckoOnlineBinarySensor(coordinator, serial))

            for description in CORE_DESCRIPTIONS:
                entity_id = (serial, description.key)
                if entity_id not in known:
                    known.add(entity_id)
                    entities.append(
                        GeckoBinarySensor(coordinator, serial, description)
                    )

            for description in OPTIONAL_DESCRIPTIONS:
                entity_id = (serial, description.key)
                if entity_id not in known and _is_supported(data, description):
                    known.add(entity_id)
                    entities.append(
                        GeckoBinarySensor(coordinator, serial, description)
                    )

        if entities:
            async_add_entities(entities)

    add_new_devices()
    entry.async_on_unload(coordinator.async_add_listener(add_new_devices))
