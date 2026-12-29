# Changelog

## 0.2.2

- Keep live Gecko status polling at 30 seconds.
- Add hourly rolling performance-summary sensors for AC/PV runtime, AC energy,
  PV input energy and PV output energy over 7, 31 and 366 days.
- Enable 7-day and 31-day summaries by default while keeping 366-day summaries
  opt-in.
- Isolate performance refresh failures from the live status coordinator.
- Disable the frequently changing `Last seen` diagnostic entity by default to
  avoid filling Home Assistant Activity and Recorder history every 30 seconds.
- Retain detailed performance history, Gecko timers and RS485 operations as
  explicit on-demand actions rather than adding bulk or specialist controls to
  the device page.

## 0.2.1

- Align the integration exclusively with the authoritative official API.
- Keep the live status poll at 30 seconds and preserve Heating from PV/AC.
- Remove legacy-only and unsupported product entities during migration instead
  of leaving them in Home Assistant with `Unknown` states.
- Create product-specific GeckoSwitch entities only when their official status
  fields are actually returned.
- Add on-demand Home Assistant actions for performance history, Gecko timers,
  all official RS485 operations and the GeckoSwitch energy limit.
- Expose the official temperature-hysteresis status value as a diagnostic.
- Add complete action metadata, validation and usage documentation.
- Credit Sikhulile Mdaka as the integration creator while retaining SevenLabs
  Technology as the hardware manufacturer.

## 0.2.0

- Move status, mode control and temperature control from the unofficial mobile
  stream to SevenLabs' official personal-key API.
- Add one-time migration and reauthentication from v0.1 installations.

## 0.1.3

- Retain the last successful telemetry through two consecutive cloud refresh
  failures; mark entities unavailable on the third failure.
- Continue to react immediately to explicit device-offline reports and expired
  authentication.
- Correct the PWM conversion assignment so PV duty cycle is displayed on a
  0–100% scale without altering controller temperature.

## 0.1.2

- Retain the last detailed telemetry when an individual cloud refresh returns
  only the Gecko device summary.

## 0.1.1

- Convert the firmware's 0–255 PWM duty value to a percentage.
- Display load current as a magnitude rather than signed measurement direction.

## 0.1.0

- Initial Home Assistant integration with telemetry, mode control and
  temperature-target control.
