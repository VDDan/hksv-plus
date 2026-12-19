"""Pure option patching logic used by the HomeKit adapter and unit tests."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from .const import (
    CONF_ENTITY_CONFIG,
    CONF_FILTER,
    CONF_HOMEKIT_MODE,
    CONF_INCLUDE_ENTITIES,
    CONF_LINKED_MOTION_SENSOR,
    HOMEKIT_MODE_ACCESSORY,
)


@dataclass(frozen=True, slots=True)
class OriginalLinkedMotion:
    """Original linked motion option for one camera."""

    exists: bool
    value: str | None


def is_accessory_camera_options(
    options: Mapping[str, Any], camera_entity_id: str
) -> bool:
    """Return whether options describe this camera as a standalone accessory."""
    if options.get(CONF_HOMEKIT_MODE) != HOMEKIT_MODE_ACCESSORY:
        return False
    entity_filter = options.get(CONF_FILTER)
    if not isinstance(entity_filter, Mapping):
        return False
    included = entity_filter.get(CONF_INCLUDE_ENTITIES)
    return isinstance(included, list) and included == [camera_entity_id]


def get_linked_motion_sensor(
    options: Mapping[str, Any], camera_entity_id: str
) -> str | None:
    """Read the linked motion sensor without mutating options."""
    entity_config = options.get(CONF_ENTITY_CONFIG)
    if not isinstance(entity_config, Mapping):
        return None
    camera_config = entity_config.get(camera_entity_id)
    if not isinstance(camera_config, Mapping):
        return None
    value = camera_config.get(CONF_LINKED_MOTION_SENSOR)
    return value if isinstance(value, str) else None


def bind_linked_motion_sensor(
    options: Mapping[str, Any], camera_entity_id: str, sensor_entity_id: str
) -> tuple[dict[str, Any], OriginalLinkedMotion]:
    """Return copied options with a linked sensor and the original value."""
    updated = deepcopy(dict(options))
    entity_config = updated.setdefault(CONF_ENTITY_CONFIG, {})
    if not isinstance(entity_config, dict):
        raise ValueError("HomeKit entity_config is not a mapping")
    camera_config = entity_config.setdefault(camera_entity_id, {})
    if not isinstance(camera_config, dict):
        raise ValueError("HomeKit camera entity_config is not a mapping")

    original = OriginalLinkedMotion(
        exists=CONF_LINKED_MOTION_SENSOR in camera_config,
        value=camera_config.get(CONF_LINKED_MOTION_SENSOR),
    )
    camera_config[CONF_LINKED_MOTION_SENSOR] = sensor_entity_id
    return updated, original


def restore_linked_motion_sensor(
    options: Mapping[str, Any],
    camera_entity_id: str,
    *,
    applied_value: str,
    original: OriginalLinkedMotion,
) -> tuple[dict[str, Any], bool, str]:
    """Restore our option if it has not been changed by another actor."""
    current = get_linked_motion_sensor(options, camera_entity_id)
    if current != applied_value:
        return dict(options), False, "current_value_changed"

    updated = deepcopy(dict(options))
    entity_config = updated.get(CONF_ENTITY_CONFIG)
    if not isinstance(entity_config, dict):
        return dict(options), False, "entity_config_missing"
    camera_config = entity_config.get(camera_entity_id)
    if not isinstance(camera_config, dict):
        return dict(options), False, "camera_config_missing"

    if original.exists:
        camera_config[CONF_LINKED_MOTION_SENSOR] = original.value
    else:
        camera_config.pop(CONF_LINKED_MOTION_SENSOR, None)
        if not camera_config:
            entity_config.pop(camera_entity_id, None)
        if not entity_config:
            updated.pop(CONF_ENTITY_CONFIG, None)

    return updated, True, "restored"
