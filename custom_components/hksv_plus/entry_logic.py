"""Pure config-entry helpers for one-camera-per-entry storage."""

from __future__ import annotations

from typing import Any

from .const import (
    CONF_CAMERA,
    CONF_RULE_NAME,
    CONF_RULES,
    CONF_TARGET_CAMERAS,
)
from .models import TriggerRule
from .trigger_logic import legacy_default_rule


def rules_from_settings(
    settings: dict[str, Any],
    camera: str | None = None,
) -> list[TriggerRule]:
    """Return recording conditions, optionally forced to one camera."""
    raw_rules = settings.get(CONF_RULES)
    if not isinstance(raw_rules, list):
        raw_rules = [legacy_default_rule(settings)]
    rules: list[TriggerRule] = []
    for raw_rule in raw_rules:
        if not isinstance(raw_rule, dict):
            continue
        data = dict(raw_rule)
        if camera is not None:
            data[CONF_TARGET_CAMERAS] = [camera]
        rules.append(TriggerRule.from_dict(data))
    return rules


def entry_camera(settings: dict[str, Any]) -> str | None:
    """Return the only configured camera, or None for an ambiguous entry."""
    camera = settings.get(CONF_CAMERA)
    if isinstance(camera, str) and camera:
        return camera
    cameras = {
        target
        for rule in rules_from_settings(settings)
        for target in rule.target_cameras
    }
    if len(cameras) == 1:
        return cameras.pop()
    return None


def migrated_rules(
    settings: dict[str, Any],
    camera: str,
) -> list[dict[str, Any]]:
    """Create one-camera recording conditions from legacy settings."""
    rules: list[dict[str, Any]] = []
    for rule in rules_from_settings(settings, camera):
        data = rule.as_dict()
        if data[CONF_RULE_NAME] == "預設規則":
            data[CONF_RULE_NAME] = "預設錄影條件"
        rules.append(data)
    return rules

