"""Sensor entities for Geyser Gecko Cloud."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import (
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import GeckoConfigEntry
from .entity import GeckoEntity, first_value


@dataclass(frozen=True)
class GeckoSensorDescription:
    """Describe an official Gecko status sensor."""

    key: str
    name: str
    source_keys: tuple[str, ...]
    native_unit: str | None = None
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = None
    category: EntityCategory | None = None
    icon: str | None = None
    converter: Callable[[Any], Any] | None = None
    enabled_by_default: bool = True


def _current_magnitude(value: Any) -> float:
    """Represent signed output current as a load magnitude."""
    return round(abs(float(value)), 2)


def _timestamp(value: Any):
    """Parse an API ISO timestamp for Home Assistant's timestamp sensor."""
    return dt_util.parse_datetime(str(value))


CORE_DESCRIPTIONS = (
    GeckoSensorDescription(
        "water_temperature",
        "Water temperature",
        ("latestTemp",),
        UnitOfTemperature.CELSIUS,
        SensorDeviceClass.TEMPERATURE,
        SensorStateClass.MEASUREMENT,
    ),
    GeckoSensorDescription(
        "operating_state",
        "Operating state",
        ("outputState",),
        icon="mdi:state-machine",
    ),
    GeckoSensorDescription(
        "hysteresis",
        "Temperature hysteresis",
        ("hysteresis",),
        UnitOfTemperature.CELSIUS,
        SensorDeviceClass.TEMPERATURE,
        category=EntityCategory.DIAGNOSTIC,
    ),
    GeckoSensorDescription(
        "rssi",
        "Wi-Fi signal",
        ("rssi",),
        SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        SensorDeviceClass.SIGNAL_STRENGTH,
        SensorStateClass.MEASUREMENT,
        EntityCategory.DIAGNOSTIC,
    ),
    GeckoSensorDescription(
        "last_seen",
        "Last seen",
        ("lastSeen",),
        device_class=SensorDeviceClass.TIMESTAMP,
        category=EntityCategory.DIAGNOSTIC,
        converter=_timestamp,
        enabled_by_default=False,
    ),
)

# These fields are product-dependent in the official API. An entity is created
# only when the configured Gecko actually returns a non-null value.
OPTIONAL_DESCRIPTIONS = (
    GeckoSensorDescription(
        "current_draw",
        "Load current",
        ("acOutCurrent",),
        UnitOfElectricCurrent.AMPERE,
        SensorDeviceClass.CURRENT,
        SensorStateClass.MEASUREMENT,
        converter=_current_magnitude,
    ),
    GeckoSensorDescription(
        "ac_output_voltage",
        "AC output voltage",
        ("acOutVoltage",),
        UnitOfElectricPotential.VOLT,
        SensorDeviceClass.VOLTAGE,
        SensorStateClass.MEASUREMENT,
    ),
    GeckoSensorDescription(
        "ac_output_power",
        "AC output power",
        ("acOutPower",),
        UnitOfPower.WATT,
        SensorDeviceClass.POWER,
        SensorStateClass.MEASUREMENT,
    ),
    GeckoSensorDescription(
        "ac_energy",
        "AC energy",
        ("ackWh",),
        UnitOfEnergy.KILO_WATT_HOUR,
        SensorDeviceClass.ENERGY,
        SensorStateClass.TOTAL_INCREASING,
    ),
    GeckoSensorDescription(
        "ac_energy_user",
        "User AC energy",
        ("ackWhUser",),
        UnitOfEnergy.KILO_WATT_HOUR,
        SensorDeviceClass.ENERGY,
        SensorStateClass.TOTAL_INCREASING,
    ),
    GeckoSensorDescription(
        "energy_limit",
        "Energy limit",
        ("ackWhUserLimit",),
        UnitOfEnergy.KILO_WATT_HOUR,
        SensorDeviceClass.ENERGY,
        SensorStateClass.MEASUREMENT,
    ),
)

PERFORMANCE_DESCRIPTIONS = (
    GeckoSensorDescription(
        "ac_runtime_7_days",
        "AC runtime (7 days)",
        ("acUsageWeek",),
        UnitOfTime.MINUTES,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:timer-outline",
    ),
    GeckoSensorDescription(
        "ac_runtime_31_days",
        "AC runtime (31 days)",
        ("acUsageMonth",),
        UnitOfTime.MINUTES,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:timer-outline",
    ),
    GeckoSensorDescription(
        "ac_runtime_366_days",
        "AC runtime (366 days)",
        ("acUsageYear",),
        UnitOfTime.MINUTES,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:timer-outline",
        enabled_by_default=False,
    ),
    GeckoSensorDescription(
        "pv_runtime_7_days",
        "PV runtime (7 days)",
        ("pvUsageWeek",),
        UnitOfTime.MINUTES,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:timer-sun-outline",
    ),
    GeckoSensorDescription(
        "pv_runtime_31_days",
        "PV runtime (31 days)",
        ("pvUsageMonth",),
        UnitOfTime.MINUTES,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:timer-sun-outline",
    ),
    GeckoSensorDescription(
        "pv_runtime_366_days",
        "PV runtime (366 days)",
        ("pvUsageYear",),
        UnitOfTime.MINUTES,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:timer-sun-outline",
        enabled_by_default=False,
    ),
    GeckoSensorDescription(
        "ac_energy_7_days",
        "AC energy (7 days)",
        ("ackWhWeek",),
        UnitOfEnergy.KILO_WATT_HOUR,
        SensorDeviceClass.ENERGY,
        SensorStateClass.TOTAL,
    ),
    GeckoSensorDescription(
        "ac_energy_31_days",
        "AC energy (31 days)",
        ("ackWhMonth",),
        UnitOfEnergy.KILO_WATT_HOUR,
        SensorDeviceClass.ENERGY,
        SensorStateClass.TOTAL,
    ),
    GeckoSensorDescription(
        "ac_energy_366_days",
        "AC energy (366 days)",
        ("ackWhYear",),
        UnitOfEnergy.KILO_WATT_HOUR,
        SensorDeviceClass.ENERGY,
        SensorStateClass.TOTAL,
        enabled_by_default=False,
    ),
    GeckoSensorDescription(
        "pv_input_energy_7_days",
        "PV input energy (7 days)",
        ("pvInkWhWeek",),
        UnitOfEnergy.KILO_WATT_HOUR,
        SensorDeviceClass.ENERGY,
        SensorStateClass.TOTAL,
    ),
    GeckoSensorDescription(
        "pv_input_energy_31_days",
        "PV input energy (31 days)",
        ("pvInkWhMonth",),
        UnitOfEnergy.KILO_WATT_HOUR,
        SensorDeviceClass.ENERGY,
        SensorStateClass.TOTAL,
    ),
    GeckoSensorDescription(
        "pv_input_energy_366_days",
        "PV input energy (366 days)",
        ("pvInkWhYear",),
        UnitOfEnergy.KILO_WATT_HOUR,
        SensorDeviceClass.ENERGY,
        SensorStateClass.TOTAL,
        enabled_by_default=False,
    ),
    GeckoSensorDescription(
        "pv_output_energy_7_days",
        "PV output energy (7 days)",
        ("pvOutkWhWeek",),
        UnitOfEnergy.KILO_WATT_HOUR,
        SensorDeviceClass.ENERGY,
        SensorStateClass.TOTAL,
    ),
    GeckoSensorDescription(
        "pv_output_energy_31_days",
        "PV output energy (31 days)",
        ("pvOutkWhMonth",),
        UnitOfEnergy.KILO_WATT_HOUR,
        SensorDeviceClass.ENERGY,
        SensorStateClass.TOTAL,
    ),
    GeckoSensorDescription(
        "pv_output_energy_366_days",
        "PV output energy (366 days)",
        ("pvOutkWhYear",),
        UnitOfEnergy.KILO_WATT_HOUR,
        SensorDeviceClass.ENERGY,
        SensorStateClass.TOTAL,
        enabled_by_default=False,
    ),
)

OPERATING_STATE_NAMES = {
    "ac_out": "Heating from AC",
    "pv_out": "Heating from PV",
    "off": "Off",
}


def _is_supported(data: dict[str, Any], description: GeckoSensorDescription) -> bool:
    return first_value(data, *description.source_keys) is not None


class GeckoSensor(GeckoEntity, SensorEntity):
    """Represent one official Gecko status value."""

    def __init__(self, coordinator, serial: str, description: GeckoSensorDescription) -> None:
        super().__init__(coordinator, serial, description.key)
        self.description = description
        self._attr_name = description.name
        self._attr_native_unit_of_measurement = description.native_unit
        self._attr_device_class = description.device_class
        self._attr_state_class = description.state_class
        self._attr_entity_category = description.category
        self._attr_icon = description.icon
        self._attr_entity_registry_enabled_default = description.enabled_by_default

    @property
    def available(self) -> bool:
        return super().available and _is_supported(self.device_data, self.description)

    @property
    def native_value(self) -> Any:
        value = first_value(self.device_data, *self.description.source_keys)
        if self.description.key == "operating_state" and value is not None:
            # Some deployed server versions have returned JSON false for the
            # documented "off" state. Treat both forms identically.
            normalized = "off" if value is False else str(value).strip().lower()
            return OPERATING_STATE_NAMES.get(normalized, str(value))
        if value is not None and self.description.converter is not None:
            return self.description.converter(value)
        return value


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GeckoConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data.coordinator
    performance_coordinator = entry.runtime_data.performance_coordinator
    known: set[tuple[str, str]] = set()
    known_performance: set[tuple[str, str]] = set()

    def add_new_devices() -> None:
        entities = []
        for serial, data in coordinator.data.items():
            for description in CORE_DESCRIPTIONS:
                entity_id = (serial, description.key)
                if entity_id not in known:
                    known.add(entity_id)
                    entities.append(GeckoSensor(coordinator, serial, description))

            # Official status fields differ by product. Re-evaluate optional
            # descriptions on every refresh so an entity can be added if a
            # firmware/server update starts supplying the field later.
            data = coordinator.data[serial]
            for description in OPTIONAL_DESCRIPTIONS:
                entity_id = (serial, description.key)
                if entity_id not in known and _is_supported(data, description):
                    known.add(entity_id)
                    entities.append(GeckoSensor(coordinator, serial, description))

        if entities:
            async_add_entities(entities)

    add_new_devices()
    entry.async_on_unload(coordinator.async_add_listener(add_new_devices))

    def add_performance_entities() -> None:
        entities = []
        for serial, data in (performance_coordinator.data or {}).items():
            for description in PERFORMANCE_DESCRIPTIONS:
                entity_id = (serial, description.key)
                if (
                    entity_id not in known_performance
                    and _is_supported(data, description)
                ):
                    known_performance.add(entity_id)
                    entities.append(
                        GeckoSensor(performance_coordinator, serial, description)
                    )
        if entities:
            async_add_entities(entities)

    add_performance_entities()
    entry.async_on_unload(
        performance_coordinator.async_add_listener(add_performance_entities)
    )
