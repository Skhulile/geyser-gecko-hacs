"""Temperature target controls for Geyser Gecko Cloud."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import GeckoConfigEntry
from .entity import GeckoEntity, first_value


class GeckoTargetNumber(GeckoEntity, NumberEntity):
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator, serial: str, target: str) -> None:
        super().__init__(coordinator, serial, f"{target}_target")
        self.target = target
        self._attr_native_min_value = 10
        self._attr_native_max_value = 60 if target == "ac" else 65
        self._attr_name = "AC target temperature" if target == "ac" else "PV target temperature"
        self._attr_icon = (
            "mdi:thermometer-chevron-down"
            if target == "ac"
            else "mdi:thermometer-chevron-up"
        )

    @property
    def native_value(self) -> float | None:
        value = first_value(
            self.device_data, "acMaxTemp" if self.target == "ac" else "pvMaxTemp"
        )
        return float(value) if value is not None else None

    async def async_set_native_value(self, value: float) -> None:
        ac_value = first_value(self.device_data, "acMaxTemp")
        pv_value = first_value(self.device_data, "pvMaxTemp")
        if ac_value is None or pv_value is None:
            raise HomeAssistantError("Current Gecko temperature targets are unavailable")

        ac_max = float(value) if self.target == "ac" else float(ac_value)
        pv_max = float(value) if self.target == "pv" else float(pv_value)
        await self.coordinator.async_set_temperature(
            self.serial, ac_max=ac_max, pv_max=pv_max
        )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GeckoConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data.coordinator
    known: set[str] = set()

    def add_new_devices() -> None:
        serials = set(coordinator.data) - known
        if not serials:
            return
        known.update(serials)
        async_add_entities(
            GeckoTargetNumber(coordinator, serial, target)
            for serial in serials
            for target in ("ac", "pv")
        )

    add_new_devices()
    entry.async_on_unload(coordinator.async_add_listener(add_new_devices))
