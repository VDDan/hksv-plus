# HKSV Plus — HomeKit Secure Video Trigger Enhancement

[繁體中文](README.md) | English

HKSV Plus is a fully local Home Assistant custom integration. It lets sensors,
buttons, feeders, lights, events, and automation actions wake HomeKit Secure
Video (HKSV). It creates one virtual motion binary sensor per camera and links
that sensor to the built-in HomeKit Bridge.

The minimum supported version is Home Assistant Core 2026.12. HKSV Plus does
not replace HomeKit Bridge, video streaming, Apple Home, or iCloud, and it does
not depend on PR #198850. Apple Home hubs still decide whether to retain a clip
based on visible activity and the user's HKSV settings.

## Validation status

A single-camera physical test has verified that existing pairing, rooms, and
Apple Home automations can be retained without re-pairing. External motion and
contact sensors, a light, and manual actions woke HKSV successfully. Clips were
retained when visible activity occurred; Apple sometimes discarded recordings
when no meaningful activity was visible.

Restoring the original motion link worked, but Apple may clear the camera's
existing HKSV recording history during restore. Multi-camera rule handling is
covered by automated tests but still requires physical validation.

## Installation

1. Add https://github.com/VDDan/hksv-plus as a custom Integration repository
   in HACS / Marketplace.
2. Install HKSV Plus and restart Home Assistant.
3. Open Settings → Devices & services → Add integration and search for
   HKSV Plus.
4. Initially leave automatic binding disabled and verify that the virtual
   motion sensor changes off → on → off.
5. Enable automatic binding only after reading the recording-history warning.

The camera must already be a UI-managed, single-camera HomeKit accessory with
HKSV enabled. The built-in HomeKit Bridge remains responsible for accessory
creation and pairing.

## Named trigger rules

Each named rule contains one or more trigger items, one or more target cameras,
an enabled switch, and one trigger mode:

| Mode | Behavior |
|---|---|
| Automatic | Binary sensors, lights, switches, and input booleans trigger on on; buttons, events, and ordinary sensors trigger on a valid state change |
| Becomes on | The new state is on |
| Becomes off | The new state is off |
| Any valid change | Any actual state change triggers |
| Becomes specified state | The new state equals the user-entered value |

Every mode ignores a new state of unknown or unavailable. One entity may appear
in multiple rules. If one event matches several rules, target cameras are
combined and each camera timer is started only once.

Home Assistant Button entities update their state to the latest pressed
timestamp. Therefore a button such as button.pet_food_out can use Automatic
mode to trigger immediately when pressed. This confirms that the command was
sent; it does not prove that food physically dispensed.

Legacy all-to-all settings migrate to one named Default rule.

## Actions

Trigger selected cameras:

~~~yaml
action: hksv_plus.trigger
data:
  cameras:
    - camera.test
  hold_seconds: 10
  source: manual_test
~~~

Execute a named rule:

~~~yaml
action: hksv_plus.trigger_rule
data:
  rule: Feeder
  source: feeder_button
~~~

Repeated triggers restart the timer. The default ten-second duration controls
only the virtual motion signal; Apple determines the actual clip length.

## Restore and removal warning

Explicit restore requires confirm: true:

~~~yaml
action: hksv_plus.restore_original
data:
  confirm: true
~~~

Restoring, disabling automatic binding, removing the last rule that uses a
camera, or deleting the integration may cause Apple to clear existing HKSV
clips. Deleting the integration attempts to restore original HomeKit links and
remove virtual sensors. If somebody changed the HomeKit setting after HKSV Plus
bound it, restoration stops instead of overwriting that change.

## Privacy

HKSV Plus does not transport video, use an external cloud, or overwrite Home
Assistant Core. Exported diagnostics anonymize cameras, trigger entities, rule
names, HomeKit entries, and error text. They do not contain IP addresses,
tokens, passwords, or pairing material.

See [Architecture](docs/ARCHITECTURE.md) and
[Isolation test plan](docs/TEST_PLAN.md).

