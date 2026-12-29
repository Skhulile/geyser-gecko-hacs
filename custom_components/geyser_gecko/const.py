"""Constants for the Geyser Gecko Cloud integration."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.const import Platform

DOMAIN = "geyser_gecko"

OFFICIAL_API_URL = "https://geckows.co.za/api/v1"

CONF_API_KEY = "api_key"
CONF_SERIAL_NUMBER = "serial_number"

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.SELECT, Platform.NUMBER]
UPDATE_INTERVAL = timedelta(seconds=30)
PERFORMANCE_UPDATE_INTERVAL = timedelta(hours=1)
TRANSIENT_FAILURE_GRACE_POLLS = 2

# Entity keys that were supplied by the unofficial v0.1.3 mobile-cloud stream.
# v0.2.1 removes them when migrating to the official API so they do not remain
# attached to the device with an Unknown state.
LEGACY_ENTITY_KEYS = {
    "pv_voltage",
    "mppt_voltage",
    "controller_temperature",
    "duty_cycle",
    "temperature_error",
    "temperature_sensor_problem",
    "box_temperature_error",
    "controller_temperature_problem",
    "mppt_active",
    "safety_timer",
    "ac_relay",
    "acdc_relay",
    "ac_dc_relay",
}

# Official fields can vary by Gecko product. These entities are retained only
# when the configured device actually supplies the corresponding field.
OPTIONAL_OFFICIAL_ENTITY_FIELDS = {
    "current_draw": ("acOutCurrent",),
    "ac_output_voltage": ("acOutVoltage",),
    "ac_output_power": ("acOutPower",),
    "ac_energy": ("ackWh",),
    "ac_energy_user": ("ackWhUser",),
    "energy_limit": ("ackWhUserLimit",),
    "system_error": ("systemError",),
}

MODE_MIX = "AC_AND_PV"
MODE_PV_ONLY = "PV_ONLY"
MODE_AC_ONLY = "AC_ONLY"
MODE_ALL_OFF = "ALL_OFF"

OPTION_MIX = "Mix"
OPTION_PV_ONLY = "PV only"
OPTION_AC_ONLY = "AC only"
OPTION_ALL_OFF = "All off"

MODE_TO_OPTION = {
    MODE_MIX: OPTION_MIX,
    MODE_PV_ONLY: OPTION_PV_ONLY,
    MODE_AC_ONLY: OPTION_AC_ONLY,
    MODE_ALL_OFF: OPTION_ALL_OFF,
    "TEMP_MANAGED": OPTION_MIX,
    0: OPTION_MIX,
    1: OPTION_PV_ONLY,
    2: OPTION_AC_ONLY,
    3: OPTION_ALL_OFF,
}

OPTION_TO_MODE = {
    OPTION_MIX: MODE_MIX,
    OPTION_PV_ONLY: MODE_PV_ONLY,
    OPTION_AC_ONLY: MODE_AC_ONLY,
    OPTION_ALL_OFF: MODE_ALL_OFF,
}
