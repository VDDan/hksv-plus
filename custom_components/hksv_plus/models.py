"""Runtime models for HKSV Plus."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .manager import HKSVPlusManager

from .const import (
    CONF_ENABLED,
    CONF_RULE_ID,
    CONF_RULE_NAME,
    CONF_TARGET_CAMERAS,
    CONF_TRIGGER_ENTITIES,
    CONF_TRIGGER_MODE,
    CONF_TRIGGER_STATE,
    TRIGGER_MODE_AUTO,
)


@dataclass(slots=True)
class TriggerRule:
    """One named mapping from trigger entities to cameras."""

    rule_id: str
    name: str
    trigger_entities: tuple[str, ...]
    target_cameras: tuple[str, ...]
    trigger_mode: str = TRIGGER_MODE_AUTO
    trigger_state: str | None = None
    enabled: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TriggerRule:
        """Create a rule from config-entry data."""
        return cls(
            rule_id=str(data[CONF_RULE_ID]),
            name=str(data[CONF_RULE_NAME]),
            trigger_entities=tuple(data.get(CONF_TRIGGER_ENTITIES, [])),
            target_cameras=tuple(data.get(CONF_TARGET_CAMERAS, [])),
            trigger_mode=str(data.get(CONF_TRIGGER_MODE, TRIGGER_MODE_AUTO)),
            trigger_state=(
                str(data[CONF_TRIGGER_STATE])
                if data.get(CONF_TRIGGER_STATE) not in (None, "")
                else None
            ),
            enabled=bool(data.get(CONF_ENABLED, True)),
        )

    def as_dict(self) -> dict[str, Any]:
        """Return JSON-serializable rule data."""
        return {
            CONF_RULE_ID: self.rule_id,
            CONF_RULE_NAME: self.name,
            CONF_TRIGGER_ENTITIES: list(self.trigger_entities),
            CONF_TARGET_CAMERAS: list(self.target_cameras),
            CONF_TRIGGER_MODE: self.trigger_mode,
            CONF_TRIGGER_STATE: self.trigger_state,
            CONF_ENABLED: self.enabled,
        }


@dataclass(slots=True)
class BindingSnapshot:
    """Original HomeKit linked motion setting and the value we applied."""

    homekit_entry_id: str
    camera_entity_id: str
    original_exists: bool
    original_value: str | None
    applied_value: str
    status: str = "prepared"

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable snapshot."""
        return {
            "homekit_entry_id": self.homekit_entry_id,
            "camera_entity_id": self.camera_entity_id,
            "original_exists": self.original_exists,
            "original_value": self.original_value,
            "applied_value": self.applied_value,
            "status": self.status,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BindingSnapshot:
        """Create a snapshot from stored data."""
        return cls(
            homekit_entry_id=str(data["homekit_entry_id"]),
            camera_entity_id=str(data["camera_entity_id"]),
            original_exists=bool(data["original_exists"]),
            original_value=data.get("original_value"),
            applied_value=str(data["applied_value"]),
            status=str(data.get("status", "prepared")),
        )


@dataclass(slots=True)
class RuntimeData:
    """Config-entry runtime data."""

    manager: HKSVPlusManager
    service_unsubs: list[Any] = field(default_factory=list)

