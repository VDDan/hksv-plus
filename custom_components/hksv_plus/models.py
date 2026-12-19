"""Runtime models for HKSV Plus."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .manager import HKSVPlusManager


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
