"""Pure trigger-policy helpers."""

from __future__ import annotations


def should_trigger_source(domain: str, old_state: str, new_state: str) -> bool:
    """Return whether a real state transition should trigger motion."""
    if old_state == new_state:
        return False
    if new_state in {"unknown", "unavailable"}:
        return False
    if domain in {"binary_sensor", "light", "switch", "input_boolean"}:
        return new_state == "on"
    return True
