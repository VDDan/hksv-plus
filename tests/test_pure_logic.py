"""Tests that run without a Home Assistant installation."""

from __future__ import annotations

import importlib.util
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
PACKAGE_PATH = ROOT / "custom_components" / "hksv_plus"
PACKAGE_NAME = "custom_components.hksv_plus"


def _load_module(name: str):
    full_name = f"{PACKAGE_NAME}.{name}"
    spec = importlib.util.spec_from_file_location(
        full_name, PACKAGE_PATH / f"{name}.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[full_name] = module
    spec.loader.exec_module(module)
    return module


package = types.ModuleType(PACKAGE_NAME)
package.__path__ = [str(PACKAGE_PATH)]
sys.modules.setdefault("custom_components", types.ModuleType("custom_components"))
sys.modules[PACKAGE_NAME] = package
_load_module("const")
options_logic = _load_module("options_logic")
trigger_logic = _load_module("trigger_logic")
_load_module("models")
entry_logic = _load_module("entry_logic")


class OptionsLogicTests(unittest.TestCase):
    """Verify reversible HomeKit option edits."""

    def setUp(self) -> None:
        self.camera = "camera.test"
        self.options = {
            "mode": "accessory",
            "filter": {"include_entities": [self.camera]},
            "entity_config": {
                self.camera: {
                    "camera_mode": "secure_video",
                    "video_codec": "copy",
                }
            },
        }

    def test_accessory_camera_match_is_exact(self) -> None:
        self.assertTrue(
            options_logic.is_accessory_camera_options(self.options, self.camera)
        )
        bridged = {**self.options, "mode": "bridge"}
        self.assertFalse(
            options_logic.is_accessory_camera_options(bridged, self.camera)
        )

    def test_bind_and_restore_missing_original(self) -> None:
        sensor = "binary_sensor.hksv_plus_test_motion"
        bound, original = options_logic.bind_linked_motion_sensor(
            self.options, self.camera, sensor
        )
        self.assertEqual(
            options_logic.get_linked_motion_sensor(bound, self.camera), sensor
        )
        self.assertFalse(original.exists)
        self.assertNotIn(
            "linked_motion_sensor", self.options["entity_config"][self.camera]
        )

        restored, changed, reason = options_logic.restore_linked_motion_sensor(
            bound,
            self.camera,
            applied_value=sensor,
            original=original,
        )
        self.assertTrue(changed)
        self.assertEqual(reason, "restored")
        self.assertIsNone(options_logic.get_linked_motion_sensor(restored, self.camera))
        self.assertEqual(restored["entity_config"][self.camera]["video_codec"], "copy")

    def test_restore_original_sensor(self) -> None:
        original_sensor = "binary_sensor.original_motion"
        self.options["entity_config"][self.camera]["linked_motion_sensor"] = (
            original_sensor
        )
        applied = "binary_sensor.hksv_plus_test_motion"
        bound, original = options_logic.bind_linked_motion_sensor(
            self.options, self.camera, applied
        )
        restored, changed, _ = options_logic.restore_linked_motion_sensor(
            bound,
            self.camera,
            applied_value=applied,
            original=original,
        )
        self.assertTrue(changed)
        self.assertEqual(
            options_logic.get_linked_motion_sensor(restored, self.camera),
            original_sensor,
        )

    def test_restore_refuses_to_overwrite_user_change(self) -> None:
        applied = "binary_sensor.hksv_plus_test_motion"
        bound, original = options_logic.bind_linked_motion_sensor(
            self.options, self.camera, applied
        )
        bound["entity_config"][self.camera]["linked_motion_sensor"] = (
            "binary_sensor.user_changed_it"
        )
        restored, changed, reason = options_logic.restore_linked_motion_sensor(
            bound,
            self.camera,
            applied_value=applied,
            original=original,
        )
        self.assertFalse(changed)
        self.assertEqual(reason, "current_value_changed")
        self.assertEqual(
            options_logic.get_linked_motion_sensor(restored, self.camera),
            "binary_sensor.user_changed_it",
        )


class TriggerLogicTests(unittest.TestCase):
    """Verify source transition behavior."""

    def test_binary_sensor_only_triggers_on(self) -> None:
        self.assertTrue(
            trigger_logic.should_trigger_source("binary_sensor", "off", "on")
        )
        self.assertFalse(
            trigger_logic.should_trigger_source("binary_sensor", "on", "off")
        )

    def test_light_only_triggers_when_turned_on(self) -> None:
        self.assertTrue(trigger_logic.should_trigger_source("light", "off", "on"))
        self.assertFalse(trigger_logic.should_trigger_source("light", "on", "off"))

    def test_sensor_value_change_triggers(self) -> None:
        self.assertTrue(trigger_logic.should_trigger_source("sensor", "2", "3"))
        self.assertFalse(trigger_logic.should_trigger_source("sensor", "3", "3"))
        self.assertFalse(
            trigger_logic.should_trigger_source("sensor", "3", "unavailable")
        )

    def test_all_five_trigger_modes(self) -> None:
        check = trigger_logic.should_trigger_rule
        self.assertTrue(check("switch", "off", "on", "auto"))
        self.assertFalse(check("switch", "on", "off", "auto"))
        self.assertTrue(check("light", "off", "on", "on"))
        self.assertTrue(check("light", "on", "off", "off"))
        self.assertTrue(check("sensor", "idle", "feeding", "change"))
        self.assertTrue(
            check("sensor", "idle", "feeding", "state", "feeding")
        )
        self.assertFalse(
            check("sensor", "idle", "done", "state", "feeding")
        )

    def test_button_press_timestamp_triggers_in_auto_mode(self) -> None:
        self.assertTrue(
            trigger_logic.should_trigger_rule(
                "button",
                "2026-12-19T01:00:00+00:00",
                "2026-12-19T01:00:05+00:00",
                "auto",
            )
        )

    def test_invalid_new_state_is_always_ignored(self) -> None:
        for mode in ("auto", "on", "off", "change", "state"):
            self.assertFalse(
                trigger_logic.should_trigger_rule(
                    "sensor", "ready", "unavailable", mode, "unavailable"
                )
            )

    def test_legacy_settings_migrate_to_default_rule(self) -> None:
        rule = trigger_logic.legacy_default_rule(
            {
                "cameras": ["camera.test"],
                "source_entities": ["button.feed"],
            }
        )
        self.assertEqual(rule["name"], "預設規則")
        self.assertEqual(rule["target_cameras"], ["camera.test"])
        self.assertEqual(rule["trigger_entities"], ["button.feed"])
        self.assertEqual(rule["trigger_mode"], "auto")

    def test_multi_rule_targets_are_deduplicated(self) -> None:
        self.assertEqual(
            trigger_logic.merge_unique_targets(
                (["camera.one", "camera.two"], ["camera.two", "camera.three"])
            ),
            ["camera.one", "camera.two", "camera.three"],
        )


class EntryLogicTests(unittest.TestCase):
    """Verify one-camera-per-entry storage and migration."""

    def test_legacy_single_camera_can_migrate(self) -> None:
        settings = {
            "cameras": ["camera.test"],
            "source_entities": ["button.feed"],
        }
        camera = entry_logic.entry_camera(settings)
        self.assertEqual(camera, "camera.test")
        rules = entry_logic.migrated_rules(settings, camera)
        self.assertEqual(rules[0]["name"], "預設錄影條件")
        self.assertEqual(rules[0]["target_cameras"], ["camera.test"])

    def test_legacy_multi_camera_is_not_silently_split(self) -> None:
        settings = {
            "rules": [
                {
                    "id": "old",
                    "name": "Old",
                    "trigger_entities": ["binary_sensor.motion"],
                    "target_cameras": ["camera.one", "camera.two"],
                    "trigger_mode": "auto",
                    "enabled": True,
                }
            ]
        }
        self.assertIsNone(entry_logic.entry_camera(settings))

    def test_camera_entry_remains_valid_without_conditions(self) -> None:
        settings = {"camera": "camera.test", "rules": []}
        self.assertEqual(entry_logic.entry_camera(settings), "camera.test")
        self.assertEqual(
            entry_logic.rules_from_settings(settings, "camera.test"), []
        )


if __name__ == "__main__":
    unittest.main()

