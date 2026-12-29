"""Geyser Gecko Cloud integration."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry, ConfigEntryAuthFailed
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers import entity_registry as er

from .api import GeckoCloudClient
from .const import (
    CONF_API_KEY,
    CONF_SERIAL_NUMBER,
    LEGACY_ENTITY_KEYS,
    OPTIONAL_OFFICIAL_ENTITY_FIELDS,
    PLATFORMS,
)
from .coordinator import GeckoDataCoordinator, GeckoPerformanceCoordinator
from .services import async_setup_services


@dataclass
class GeckoRuntimeData:
    """Runtime objects for one Gecko config entry."""

    client: GeckoCloudClient
    coordinator: GeckoDataCoordinator
    performance_coordinator: GeckoPerformanceCoordinator


type GeckoConfigEntry = ConfigEntry[GeckoRuntimeData]


async def async_setup(hass: HomeAssistant, _config: dict) -> bool:
    """Set up integration-wide official API actions."""
    await async_setup_services(hass)
    return True


async def async_migrate_entry(
    hass: HomeAssistant, entry: GeckoConfigEntry
) -> bool:
    """Migrate pre-official-API entries without producing a migration error."""
    if entry.version > 2:
        return False
    if entry.version < 2 or getattr(entry, "minor_version", 0) < 1:
        hass.config_entries.async_update_entry(
            entry,
            version=2,
            minor_version=1,
        )
    return True


def _async_remove_unsupported_entities(
    hass: HomeAssistant,
    entry: GeckoConfigEntry,
    serial: str,
    device_data: dict,
) -> None:
    """Remove legacy and absent product-specific entities from the registry."""
    registry = er.async_get(hass)
    prefix = f"{serial}_"
    for entity_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if not entity_entry.unique_id.startswith(prefix):
            continue
        entity_key = entity_entry.unique_id[len(prefix) :]
        remove = entity_key in LEGACY_ENTITY_KEYS
        fields = OPTIONAL_OFFICIAL_ENTITY_FIELDS.get(entity_key)
        if fields is not None and not any(
            field in device_data and device_data[field] is not None for field in fields
        ):
            remove = True
        if remove:
            registry.async_remove(entity_entry.entity_id)


async def async_setup_entry(hass: HomeAssistant, entry: GeckoConfigEntry) -> bool:
    """Set up Geyser Gecko Cloud from a config entry."""
    if CONF_API_KEY not in entry.data or CONF_SERIAL_NUMBER not in entry.data:
        raise ConfigEntryAuthFailed("Official Gecko API credentials are required")
    session = async_get_clientsession(hass)
    client = GeckoCloudClient(
        session,
        api_key=entry.data[CONF_API_KEY],
        serial=entry.data[CONF_SERIAL_NUMBER],
    )
    coordinator = GeckoDataCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()

    serial = entry.data[CONF_SERIAL_NUMBER]
    performance_coordinator = GeckoPerformanceCoordinator(
        hass,
        client,
        serial,
        coordinator.data.get(serial, {}),
    )
    # Performance history is supplementary and uses its own hourly coordinator.
    # A temporary history failure must not prevent live status from loading.
    await performance_coordinator.async_refresh()

    _async_remove_unsupported_entities(
        hass,
        entry,
        serial,
        coordinator.data.get(serial, {}),
    )

    entry.runtime_data = GeckoRuntimeData(
        client=client,
        coordinator=coordinator,
        performance_coordinator=performance_coordinator,
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: GeckoConfigEntry) -> bool:
    """Unload a Gecko config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    return unloaded
