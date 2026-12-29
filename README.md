# Geyser Gecko Cloud for Home Assistant

An independent Home Assistant custom integration created and maintained by
**Sikhulile Mdaka** for SevenLabs Geyser Gecko controllers. Version 0.2 uses
SevenLabs' official personal-key API.

This project is not an official SevenLabs product. SevenLabs Technology remains
identified as the device manufacturer in Home Assistant.

## Status and controls

The integration polls `/getStatus` every **30 seconds** and exposes:

- water temperature, configured hysteresis, online state and Wi-Fi signal;
- AC and PV availability;
- output state, including **Heating from PV** and **Heating from AC**;
- Mix, PV only, AC only and All off modes;
- AC and PV target temperatures; and
- product-specific GeckoSwitch measurements only when the API actually returns
  them: output voltage/current/power, accumulated energy, user energy, energy
  limit and system error.

Fields not supplied for the configured product are not created as entities, so
a normal Gecko no longer gets a page full of `Unknown` GeckoSwitch values.

`Last seen` remains available as a diagnostic entity but is disabled by
default. Its timestamp changes on every successful status poll, so enabling it
also creates a new Home Assistant state-history record roughly every 30
seconds.

## Performance summaries

`/getPerformanceHistory` is fetched by a separate **hourly** coordinator. It
does not alter the 30-second live-status interval and a history-endpoint failure
does not make the live Gecko entities unavailable.

Rolling 7-day and 31-day summary entities are enabled by default for:

- AC and PV runtime;
- AC energy;
- PV input energy; and
- PV output energy.

The equivalent 366-day entities are created but disabled by default. They can
be enabled from the Gecko device's entity list. The raw detailed history,
including `weeklyACUsage`, remains available through the
`geyser_gecko.get_performance_history` action for dashboards or bespoke
automation processing.

## Complete official API coverage

Every operation in the authoritative official API specification is covered.
Frequently used mode and temperature operations are normal Home Assistant
entities. Operations that return bulk data or perform specialist work are
on-demand Home Assistant actions:

| Official operation | Home Assistant interface |
|---|---|
| `getStatus` | 30-second coordinator and entities |
| `setMode` | Operating mode select entity |
| `setTemperature` | AC and PV target number entities |
| `getPerformanceHistory` | Hourly summary entities and `geyser_gecko.get_performance_history` |
| `getTimers` | `geyser_gecko.get_timers` |
| `setTimers` | `geyser_gecko.set_timers` |
| `rs485/readHoldingRegisters` | `geyser_gecko.rs485_read_holding_registers` |
| `rs485/writeSingleRegister` | `geyser_gecko.rs485_write_single_register` |
| `rs485/writeMultipleRegisters` | `geyser_gecko.rs485_write_multiple_registers` |
| `rs485/writeRaw` | `geyser_gecko.rs485_write_raw` |
| `rs485/writeBytes` | `geyser_gecko.rs485_write_bytes` |
| `setEnergyLimit` | `geyser_gecko.set_energy_limit` |

Detailed history, timer and RS485 calls run only when requested. The hourly
performance summaries are the sole additional background API call. Gecko's own
timer operations are intentionally actions rather than timer entities: Home
Assistant automations remain the recommended scheduler, while the actions make
it possible to inspect or manage timers stored on the controller itself.

The RS485 actions are expert controls. Use them only with the
register/protocol documentation for the attached device.

## Installation with HACS (recommended)

Prerequisites: a working Home Assistant installation with HACS installed and
an authorised personal API key for your own Gecko controller, issued by SevenLabs.
HACS only installs the community integration; it does not supply the API key.

[Open in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=Skhulile&repository=geyser-gecko-hacs&category=integration)

Alternatively:

1. In Home Assistant, open HACS and use the three-dot menu → Custom repositories.
2. Add `https://github.com/Skhulile/geyser-gecko-hacs` and select **Integration**.
3. Open **Geyser Gecko Cloud**, select Download, and restart Home Assistant.
4. Open Settings → Devices & services → Add integration → Geyser Gecko Cloud.
5. Enter your own key and serial, and verify status and temperatures before
   enabling automations. Do not share your key or device identifier.

HACS is a community package manager; this project is not part of Home
Assistant Core or an official SevenLabs integration. Support is on a best-effort basis
via this repository's issue tracker. Report API key provisioning and device issues
to SevenLabs; report integration issues with redacted logs.

### Manual installation (without HACS)

1. Copy `custom_components/geyser_gecko` to Home Assistant's
   `/config/custom_components/` directory.
2. Restart Home Assistant.
3. Open **Settings → Devices & services → Add integration**.
4. Search for **Geyser Gecko Cloud**.
5. Enter the personal API key supplied by SevenLabs and the Gecko serial number.

The Gecko serial expected by the official API is the lowercase identifier such
as `a1b2c3d4e5f6`, not the longer installation serial printed elsewhere.
Colon- or hyphen-separated forms are normalized automatically. The example is
fictional; use the serial and personal API key issued for your own controller.
Never share an API key, your real serial, Home Assistant `.storage` files,
`secrets.yaml`, unredacted diagnostics, or backups. Each tester needs their own
authorised key.

### Upgrading from 0.1.3

Version 0.1.3 used an unofficial mobile-cloud stream. Version 0.2 moves to
the supported API and removes legacy-only entity registry entries during
migration. PV/MPPT voltage, controller temperature, duty cycle, relay flags and
firmware diagnostics remain available only in 0.1.3 because the official API
does not provide them for a normal Gecko.

Equivalent official entities retain their unique IDs, including water
temperature, operating state, mode, target temperatures and—on products that
return it—load current.

If a separate v0.2 entry was added while an old v0.1 entry was awaiting
reauthentication, remove the old entry shown under **Needs attention** after
confirming that the new official hub works. Do not keep both entries.

When upgrading an existing v0.2 installation to 0.2.2, Home Assistant preserves
the existing entity-registry preference for `Last seen`. Disable that entity
manually if it was already enabled and you do not want its 30-second timestamp
updates recorded.

### Backup and rollback

Before upgrading, make a private Home Assistant backup and keep a copy of the
previous integration directory. If an upgrade fails, restore the backup using
Home Assistant's recovery procedure, or restore the previous integration files
and restart. A migration from 0.1.x can change config entries and the entity
registry, so restoring only the code may not restore the previous configuration.
Verify entity availability and read-only temperatures before enabling or
changing heating automations.

## Action examples

Retrieve performance history and keep the returned object in an automation:

```yaml
- action: geyser_gecko.get_performance_history
  data:
    config_entry_id: 01EXAMPLECONFIGENTRYID
  response_variable: gecko_history
```

Retrieve the Gecko's own stored timers:

```yaml
- action: geyser_gecko.get_timers
  data:
    config_entry_id: 01EXAMPLECONFIGENTRYID
  response_variable: gecko_timers
```

Replace all stored timers with a weekday 06:00 temperature-managed timer:

```yaml
- action: geyser_gecko.set_timers
  data:
    config_entry_id: 01EXAMPLECONFIGENTRYID
    timers:
      - mon: 1
        tue: 1
        wed: 1
        thur: 1
        fri: 1
        sat: 0
        sun: 0
        h: 6
        m: 0
        mode: TEMP_MANAGED
        temp: 55
```

`set_timers` replaces the entire timer list. Passing `timers: []` clears it.
The minute field is a quarter-hour index: `0=00`, `1=15`, `2=30`, `3=45`.

All actions appear in **Developer tools → Actions**, where Home Assistant shows
the fields and descriptions from `services.yaml`.

## Reliability and safety

- Current status is polled every 30 seconds; commands are sent immediately and
  followed by a refresh.
- Two transient API failures retain the last successful snapshot. A third
  consecutive failure marks coordinator entities unavailable.
- An offline Gecko may still have cached status returned by the official API;
  the Cloud connection entity reflects `geckoOnline`.
- AC and PV targets must remain at least 3 °C apart.
- API access does not replace breakers, isolation or thermostatic safety.
  Distribution-board changes must be performed by a qualified electrician.

## Troubleshooting

```yaml
logger:
  logs:
    custom_components.geyser_gecko: debug
```

Then inspect **Settings → System → Logs**. API keys are not intentionally
written to the integration log, but server error messages and Home Assistant
logs may contain device identifiers or other private details. Redact logs before
sharing. Do not send a Home Assistant configuration backup as a support artifact.

## Development

```bash
pytest -q
```

The confidential API specification and personal API keys are intentionally not
included in this repository. The implementation exposes the operations and
field names needed for interoperability without redistributing the source
documentation.
