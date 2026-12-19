# HKSV Plus — HomeKit Secure Video Trigger Enhancement

[繁體中文](README.md) | English

## What Does HKSV Plus Do?

HKSV Plus works like an “alarm clock” for your camera: when an event occurs, it tells the camera to “wake up.” However, whether it actually “goes to work”—that is, saves and uploads a video clip—is still determined by the Apple Home hub based on visible activity and your recording settings.

A successful sensor trigger does not guarantee that Apple will save a recording.


HKSV Plus is a fully local Home Assistant custom integration. It lets sensors,
buttons, feeders, lights, events, and automation actions wake HomeKit Secure
Video (HKSV). It creates one virtual motion binary sensor per camera and links
that sensor to the built-in HomeKit Bridge.

The minimum supported version is Home Assistant Core 2026.12. HKSV Plus does
not replace HomeKit Bridge, video streaming, Apple Home, or iCloud. Apple Home
hubs still decide whether to retain a clip based on visible activity and the
user's HKSV settings.

## Validation status

A single-camera physical test has verified that existing pairing, rooms, and
Apple Home automations can be retained without re-pairing. External motion and
contact sensors, a light, and manual actions woke HKSV successfully. Clips were
retained when visible activity occurred; Apple sometimes discarded recordings
when no meaningful activity was visible.

Restoring the original motion link worked, but Apple may clear the camera's
existing HKSV recording history during restore. Multiple camera entries are
covered by automated tests, and two independent camera entries have passed
physical validation.

## Installation

1. Add https://github.com/VDDan/hksv-plus as a custom Integration repository
   in HACS / Marketplace.
2. Install HKSV Plus and restart Home Assistant.
3. Open Settings → Devices & services → Add integration and search for
   HKSV Plus.
4. Initially leave Connect to Apple Home recording disabled and verify that the virtual
   motion sensor changes off → on → off.
5. Enable the connection only after reading the recording-history warning.

The camera must already be a UI-managed, single-camera HomeKit accessory with
HKSV enabled. The built-in HomeKit Bridge remains responsible for accessory
creation and pairing.

## Required setup

- Use a separate HomeKit Bridge camera accessory and enable HKSV mode.
- In Apple Home, choose Stream & Allow Recording for both home and away states.
- Select the people, animal, vehicle, or package detection types you need.
- Confirm that the iCloud+ plan has an available HKSV camera slot.

HKSV Plus acts like an alarm clock: it wakes the camera to inspect the video,
but Apple Home decides whether to retain and upload a clip. A successful motion
signal does not guarantee a saved recording.

On first connection or after rebuilding it, a clip may take about 7–20 minutes
to appear in the Apple Home timeline. Later clips are normally faster. The
default ten-second notification also does not limit clip length; Apple may
extend or merge clips while visible activity continues.

If a clip does not appear, check the connection, virtual motion sensor, HomeKit
Bridge HKSV mode, Apple Home recording permission, and detection types. Wait up
to about 20 minutes on first use. Then reload the camera's HKSV Plus entry,
followed by its HomeKit Bridge entry. Re-pairing is not required.

## One entry per camera

Each HKSV Plus entry manages exactly one camera and uses the camera name as its
title. Add HKSV Plus again to configure another camera.

Each camera can have several named recording conditions. A condition chooses
what event should notify the camera, when it should notify it, and whether the
condition is enabled:

| Mode | Behavior |
|---|---|
| Automatic (recommended) | Motion sensors, lights, and switches notify when on; buttons, events, and ordinary sensors notify after a valid state change |
| When it turns on | The new state is on |
| When it turns off | The new state is off |
| When its state changes | Any actual state change notifies the camera |
| When it becomes a specified state | The new state equals the user-entered value |

Every mode ignores a new state of unknown or unavailable. To notify several
cameras from the same sensor, add that sensor to a recording condition in each
camera entry.

Home Assistant Button entities update their state to the latest pressed
timestamp. Therefore a button such as button.pet_food_out can use Automatic
mode to notify immediately when pressed. This confirms that the command was
sent; it does not prove that food physically dispensed.

Legacy single-camera settings migrate to a Default recording condition.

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

Start recording conditions with the same name:

~~~yaml
action: hksv_plus.trigger_rule
data:
  rule: Feeder
  source: feeder_button
~~~

Repeated triggers restart the timer. The default ten-second duration controls
only the virtual motion signal; Apple determines the actual clip length.

## Restore and removal warning

> **Warning:** Do not stop a connected HKSV Plus entry. Its virtual sensor
> becomes unavailable, Apple Home recording options and extra accessories may
> disappear, and Apple may clear previously uploaded HKSV history. Disable an
> individual recording condition instead.

Explicit restore requires confirm: true:

~~~yaml
action: hksv_plus.restore_original
data:
  confirm: true
~~~

Disconnecting Apple Home recording or deleting that camera's HKSV Plus entry
may cause Apple to clear existing HKSV clips. Deleting a recording condition
does not disconnect the camera. Deleting the entry attempts to restore its HomeKit link and
remove virtual sensors. If somebody changed the HomeKit setting after HKSV Plus
bound it, restoration stops instead of overwriting that change.

## Privacy

HKSV Plus does not transport video, use an external cloud, or overwrite Home
Assistant Core. Exported diagnostics anonymize cameras, event entities, recording condition
names, HomeKit entries, and error text. They do not contain IP addresses,
tokens, passwords, or pairing material.

See [Architecture](docs/ARCHITECTURE.md) and
[Isolation test plan](docs/TEST_PLAN.md).

