"""Pure trigger-decision and migration helpers."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from .const import (
    CONF_CAMERAS,
    CONF_ENABLED,
    CONF_RULE_ID,
    CONF_RULE_NAME,
    CONF_SOURCE_ENTITIES,
    CONF_TARGET_CAMERAS,
    CONF_TRIGGER_ENTITIES,
    CONF_TRIGGER_MODE,
    CONF_TRIGGER_STATE,
    TRIGGER_MODE_AUTO,
    TRIGGER_MODE_CHANGE,
    TRIGGER_MODE_OFF,
    TRIGGER_MODE_ON,
    TRIGGER_MODE_STATE,
)

INVALID_STATES = {"unknown", "unavailable"}
ON_DOMAINS = {"binary_sensor", "light", "switch", "input_boolean"}


def should_trigger_rule(
    domain: str,
    old_state: str,
    new_state: str,
    mode: str,
    target_state: str | None = None,
) -> bool:
    """Return whether a transition matches a configured trigger mode."""
    if old_state == new_state or new_state in INVALID_STATES:
        return False
    if mode == TRIGGER_MODE_AUTO:
        return new_state == "on" if domain in ON_DOMAINS else True
    if mode == TRIGGER_MODE_ON:
        return new_state == "on"
    if mode == TRIGGER_MODE_OFF:
        return new_state == "off"
    if mode == TRIGGER_MODE_CHANGE:
        return True
    if mode == TRIGGER_MODE_STATE:
        return target_state is not None and new_state == target_state
    return False


def legacy_default_rule(settings: dict[str, Any]) -> dict[str, Any]:
    """Convert the original all-to-all settings into one named rule."""
    return {
        CONF_RULE_ID: "default",
        CONF_RULE_NAME: "預設規則",
        CONF_TRIGGER_ENTITIES: list(settings.get(CONF_SOURCE_ENTITIES, [])),
        CONF_TARGET_CAMERAS: list(settings.get(CONF_CAMERAS, [])),
        CONF_TRIGGER_MODE: TRIGGER_MODE_AUTO,
        CONF_TRIGGER_STATE: None,
        CONF_ENABLED: True,
    }


def merge_unique_targets(groups: Iterable[Iterable[str]]) -> list[str]:
    """Merge matched rule targets without triggering a camera twice."""
    return list(dict.fromkeys(item for group in groups for item in group))


def should_trigger_source(domain: str, old_state: str, new_state: str) -> bool:
    """Compatibility wrapper for the original automatic behavior."""
    return should_trigger_rule(domain, old_state, new_state, TRIGGER_MODE_AUTO)
