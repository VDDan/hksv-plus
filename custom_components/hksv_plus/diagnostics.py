"""Privacy-preserving diagnostics for HKSV Plus."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import (
    CONF_RULE_ID,
    CONF_RULE_NAME,
    CONF_TARGET_CAMERAS,
    CONF_TRIGGER_ENTITIES,
)
from .models import RuntimeData


def _serialize_time(value: Any) -> Any:
    return value.isoformat() if isinstance(value, datetime) else value


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry[RuntimeData]
) -> dict[str, Any]:
    """Return anonymized diagnostics without addresses or entity IDs."""
    runtime = entry.runtime_data.manager.diagnostics()
    aliases: dict[str, str] = {}

    def anonymize(value: Any) -> str | None:
        if value is None:
            return None
        key = str(value)
        if key not in aliases:
            aliases[key] = f"entity_{len(aliases) + 1}"
        return aliases[key]

    rules = []
    for index, rule in enumerate(runtime.get("rules", []), start=1):
        last_trigger = rule.get("last_trigger")
        rules.append(
            {
                **{
                    key: value
                    for key, value in rule.items()
                    if key
                    not in {
                        CONF_RULE_ID,
                        CONF_RULE_NAME,
                        CONF_TRIGGER_ENTITIES,
                        CONF_TARGET_CAMERAS,
                        "last_trigger",
                    }
                },
                CONF_RULE_ID: f"rule_{index}",
                CONF_RULE_NAME: f"rule_{index}",
                CONF_TRIGGER_ENTITIES: [
                    anonymize(value)
                    for value in rule.get(CONF_TRIGGER_ENTITIES, [])
                ],
                CONF_TARGET_CAMERAS: [
                    anonymize(value)
                    for value in rule.get(CONF_TARGET_CAMERAS, [])
                ],
                "last_trigger": (
                    {
                        "source": anonymize(last_trigger.get("source")),
                        "triggered_at": _serialize_time(
                            last_trigger.get("triggered_at")
                        ),
                    }
                    if last_trigger
                    else None
                ),
            }
        )

    return {
        "entry": {
            "version": entry.version,
            "state": entry.state.value,
        },
        "runtime": {
            "cameras": [anonymize(value) for value in runtime["cameras"]],
            "source_entities": [
                anonymize(value) for value in runtime["source_entities"]
            ],
            "ignored_sources": [
                anonymize(value) for value in runtime["ignored_sources"]
            ],
            "rules": rules,
            "outputs": {
                anonymize(camera): {
                    "entity_id": anonymize(output["entity_id"]),
                    "is_on": output["is_on"],
                    "motion_until": _serialize_time(
                        output.get("motion_until")
                    ),
                }
                for camera, output in runtime["outputs"].items()
            },
            "binding_errors": {
                anonymize(camera): "redacted"
                for camera in runtime["binding_errors"]
            },
            "restore_errors": {
                anonymize(camera): "redacted"
                for camera in runtime.get("restore_errors", {})
            },
            "bindings": [
                {
                    "camera_entity_id": anonymize(
                        binding["camera_entity_id"]
                    ),
                    "original_exists": binding["original_exists"],
                    "original_value": anonymize(
                        binding["original_value"]
                    ),
                    "applied_value": anonymize(
                        binding["applied_value"]
                    ),
                    "status": binding["status"],
                }
                for binding in runtime["bindings"]
            ],
        },
    }
