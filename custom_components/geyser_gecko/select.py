"""Mode selector for Geyser Gecko Cloud."""

from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import GeckoConfigEntry
from .const import MODE_TO_OPTION, OPTION_TO_MODE
from .entity import GeckoEntity, first_value


class GeckoModeSelect(GeckoEntity, SelectEntity):
    _attr_name = "Operating mode"
    _attr_icon = "mdi:tune-variant"
    _attr_options = list(OPTION_TO_MODE)

    def __init__(self, coordinator, serial: str) -> None:
        super().__init__(coordinator, serial, "mode")

    @property
    def current_option(self) -> str | None:
        value: Any = first_value(self.device_data, "geckoMode")
        return MODE_TO_OPTION.get(value)

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_set_mode(self.serial, OPTION_TO_MODE[option])


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GeckoConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data.coordinator
    known: set[str] = set()

    def add_new_devices() -> None:
        serials = set(coordinator.data) - known
        if serials:
            known.update(serials)
            async_add_entities(GeckoModeSelect(coordinator, serial) for serial in serials)

    add_new_devices()
    entry.async_on_unload(coordinator.async_add_listener(add_new_devices))
