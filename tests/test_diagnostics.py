"""Verify privacy-preserving diagnostics."""

import asyncio
import importlib.util
import json
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch


class DiagnosticsTests(unittest.TestCase):
    def test_private_data_is_anonymized(self):
        root = Path(__file__).resolve().parents[1]
        package = "custom_components.hksv_plus"
        name = f"{package}.diagnostics"

        modules = {
            key: ModuleType(key)
            for key in (
                "homeassistant",
                "homeassistant.config_entries",
                "homeassistant.core",
                package,
                f"{package}.models",
            )
        }

        modules["homeassistant.config_entries"].ConfigEntry = object
        modules["homeassistant.core"].HomeAssistant = object
        modules[f"{package}.models"].RuntimeData = object

        with patch.dict(sys.modules, modules):
            spec = importlib.util.spec_from_file_location(
                name,
                root / "custom_components/hksv_plus/diagnostics.py",
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

        camera = "camera.private_test"
        source = "binary_sensor.private_source"
        output = "binary_sensor.private_output"

        runtime = {
            "cameras": [camera],
            "source_entities": [source],
            "ignored_sources": [],
            "rules": [
                {
                    "id": "private_rule_id",
                    "name": "Private room rule",
                    "trigger_entities": [source],
                    "target_cameras": [camera],
                    "trigger_mode": "auto",
                    "trigger_state": None,
                    "enabled": True,
                    "last_trigger": {
                        "source": source,
                        "triggered_at": None,
                    },
                }
            ],
            "outputs": {
                camera: {
                    "entity_id": output,
                    "is_on": True,
                },
            },
            "binding_errors": {
                camera: "Private address 192.0.2.10",
            },
            "restore_errors": {},
            "bindings": [
                {
                    "homekit_entry_id": "private_homekit_id",
                    "camera_entity_id": camera,
                    "original_exists": True,
                    "original_value": source,
                    "applied_value": output,
                    "status": "applied",
                },
            ],
        }

        entry = SimpleNamespace(
            entry_id="private_entry_id",
            version=1,
            state=SimpleNamespace(value="loaded"),
            runtime_data=SimpleNamespace(
                manager=SimpleNamespace(
                    diagnostics=lambda: runtime,
                ),
            ),
        )

        result = asyncio.run(
            module.async_get_config_entry_diagnostics(None, entry)
        )

        serialized = json.dumps(result)

        for secret in (
            camera,
            source,
            output,
            "192.0.2.10",
            "private_homekit_id",
            "private_entry_id",
            "private_rule_id",
            "Private room rule",
        ):
            self.assertNotIn(secret, serialized)

        data = result["runtime"]
        alias = data["cameras"][0]
        self.assertTrue(data["outputs"][alias]["is_on"])
        self.assertEqual(
            data["bindings"][0]["camera_entity_id"], alias
        )
        self.assertEqual(
            data["bindings"][0]["applied_value"],
            data["outputs"][alias]["entity_id"],
        )
        self.assertEqual(
            data["binding_errors"][alias], "redacted"
        )


if __name__ == "__main__":
    unittest.main()

