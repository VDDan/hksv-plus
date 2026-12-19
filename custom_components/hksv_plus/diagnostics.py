"""Privacy-preserving diagnostics for HKSV Plus."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .models import RuntimeData


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry[RuntimeData]
) -> dict[str, Any]:
    """Return anonymized diagnostics without private identifiers."""

    runtime = entry.runtime_data.manager.diagnostics()
    aliases: dict[str, str] = {}

    def anonymize(value: Any) -> str | None:
        if value is None:
            return None
        key = str(value)
        if key not in aliases:
            aliases[key] = f"entity_{len(aliases) + 1}"
        return aliases[key]

    return {
        "entry": {
            "version": entry.version,
            "state": entry.state.value,
        },
        "runtime": {
            "cameras": [
                anonymize(value)
                for value in runtime["cameras"]
            ],
            "source_entities": [
                anonymize(value)
                for value in runtime["source_entities"]
            ],
            "ignored_sources": [
                anonymize(value)
                for value in runtime["ignored_sources"]
            ],
            "outputs": {
                anonymize(camera): {
                    "entity_id": anonymize(output["entity_id"]),
                    "is_on": output["is_on"],
                }
                for camera, output in runtime["outputs"].items()
            },
            "binding_errors": {
                anonymize(camera): "redacted"
                for camera in runtime["binding_errors"]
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
