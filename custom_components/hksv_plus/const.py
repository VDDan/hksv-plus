"""Constants for HKSV Plus."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "hksv_plus"
PLATFORMS: Final = ["binary_sensor"]

CONF_CAMERAS: Final = "cameras"
CONF_CAMERA: Final = "camera"
CONF_SOURCE_ENTITIES: Final = "source_entities"
CONF_AUTO_BIND: Final = "auto_bind"
CONF_DEFAULT_HOLD_SECONDS: Final = "default_hold_seconds"
CONF_RULES: Final = "rules"
CONF_RULE_ID: Final = "id"
CONF_RULE_NAME: Final = "name"
CONF_TRIGGER_ENTITIES: Final = "trigger_entities"
CONF_TARGET_CAMERAS: Final = "target_cameras"
CONF_TRIGGER_MODE: Final = "trigger_mode"
CONF_TRIGGER_STATE: Final = "trigger_state"
CONF_ENABLED: Final = "enabled"
CONF_RISK_ACKNOWLEDGED: Final = "risk_acknowledged"

TRIGGER_MODE_AUTO: Final = "auto"
TRIGGER_MODE_ON: Final = "on"
TRIGGER_MODE_OFF: Final = "off"
TRIGGER_MODE_CHANGE: Final = "change"
TRIGGER_MODE_STATE: Final = "state"
TRIGGER_MODES: Final = (
    TRIGGER_MODE_AUTO,
    TRIGGER_MODE_ON,
    TRIGGER_MODE_OFF,
    TRIGGER_MODE_CHANGE,
    TRIGGER_MODE_STATE,
)

DEFAULT_HOLD_SECONDS: Final = 10
MIN_HOLD_SECONDS: Final = 1
MAX_HOLD_SECONDS: Final = 300

SERVICE_TRIGGER: Final = "trigger"
SERVICE_TRIGGER_RULE: Final = "trigger_rule"
SERVICE_RESTORE: Final = "restore_original"

ATTR_CAMERAS: Final = "cameras"
ATTR_HOLD_SECONDS: Final = "hold_seconds"
ATTR_SOURCE: Final = "source"
ATTR_RULE: Final = "rule"
ATTR_CONFIRM: Final = "confirm"

HOMEKIT_DOMAIN: Final = "homekit"
HOMEKIT_MODE_ACCESSORY: Final = "accessory"
CONF_HOMEKIT_MODE: Final = "mode"
CONF_ENTITY_CONFIG: Final = "entity_config"
CONF_FILTER: Final = "filter"
CONF_INCLUDE_ENTITIES: Final = "include_entities"
CONF_LINKED_MOTION_SENSOR: Final = "linked_motion_sensor"
CONF_CAMERA_MODE: Final = "camera_mode"
CAMERA_MODE_SECURE_VIDEO: Final = "secure_video"

STORE_KEY: Final = "hksv_plus.bindings"
STORE_VERSION: Final = 1

