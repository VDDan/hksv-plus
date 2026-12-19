"""Reversible adapter for the built-in HomeKit Bridge config entry."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from homeassistant.config_entries import SOURCE_IMPORT, ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import (
    CAMERA_MODE_SECURE_VIDEO,
    CONF_CAMERA_MODE,
    CONF_ENTITY_CONFIG,
    DOMAIN,
    HOMEKIT_DOMAIN,
    STORE_KEY,
    STORE_VERSION,
)
from .models import BindingSnapshot
from .options_logic import (
    OriginalLinkedMotion,
    bind_linked_motion_sensor,
    get_linked_motion_sensor,
    is_accessory_camera_options,
    restore_linked_motion_sensor,
)


class HomeKitBindingError(RuntimeError):
    """Raised when a safe HomeKit binding cannot be made."""


class HomeKitAdapter:
    """Find and safely update existing built-in HomeKit entries."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(
            hass, STORE_VERSION, f"{DOMAIN}.{STORE_KEY}"
        )
        self._snapshots: dict[str, BindingSnapshot] = {}
        self._reloaded_entry_ids: set[str] = set()

    async def async_initialize(self) -> None:
        """Load the rollback journal."""
        stored = await self._store.async_load() or {}
        raw_snapshots = stored.get("snapshots", {})
        self._snapshots = {
            key: BindingSnapshot.from_dict(value)
            for key, value in raw_snapshots.items()
            if isinstance(value, dict)
        }

    @staticmethod
    def _snapshot_key(camera_entity_id: str) -> str:
        return camera_entity_id

    async def _async_save(self) -> None:
        await self._store.async_save(
            {
                "snapshots": {
                    key: snapshot.as_dict() for key, snapshot in self._snapshots.items()
                }
            }
        )

    def async_compatible_entries(self, camera_entity_id: str) -> list[ConfigEntry]:
        """Return UI-managed accessory entries for exactly this camera."""
        compatible: list[ConfigEntry] = []
        for entry in self.hass.config_entries.async_entries(HOMEKIT_DOMAIN):
            if entry.source == SOURCE_IMPORT or entry.disabled_by is not None:
                continue
            options = dict(entry.options)
            if is_accessory_camera_options(options, camera_entity_id):
                compatible.append(entry)
        return compatible

    def _get_single_entry(self, camera_entity_id: str) -> ConfigEntry:
        entries = self.async_compatible_entries(camera_entity_id)
        if not entries:
            raise HomeKitBindingError(
                "No UI-managed accessory-mode HomeKit entry contains "
                f"{camera_entity_id}"
            )
        if len(entries) > 1:
            raise HomeKitBindingError(
                f"More than one HomeKit entry contains {camera_entity_id}"
            )
        return entries[0]

    async def async_bind(
        self, camera_entity_id: str, sensor_entity_id: str
    ) -> BindingSnapshot:
        """Bind our virtual sensor while preserving the original option."""
        sensor_state = self.hass.states.get(sensor_entity_id)
        if sensor_state is None or sensor_state.state in ("unknown", "unavailable"):
            raise HomeKitBindingError(
                f"Virtual sensor is not ready: {sensor_entity_id}"
            )

        entry = self._get_single_entry(camera_entity_id)
        key = self._snapshot_key(camera_entity_id)
        existing_snapshot = self._snapshots.get(key)
        current_options = dict(entry.options)
        entity_config = current_options.get(CONF_ENTITY_CONFIG)
        if not isinstance(entity_config, dict):
            raise HomeKitBindingError("HomeKit entity_config is missing")
        camera_config = entity_config.get(camera_entity_id)
        if not isinstance(camera_config, dict):
            raise HomeKitBindingError("HomeKit camera configuration is missing")
        if camera_config.get(CONF_CAMERA_MODE) != CAMERA_MODE_SECURE_VIDEO:
            raise HomeKitBindingError(
                "Enable HomeKit Secure Video mode on the camera entry first"
            )

        if existing_snapshot is not None:
            current = get_linked_motion_sensor(current_options, camera_entity_id)
            if current == sensor_entity_id:
                # HomeKit usually starts before this integration. Reload once after
                # our sensor is registered so an existing binding is usable again.
                if entry.entry_id not in self._reloaded_entry_ids:
                    await self.hass.config_entries.async_reload(entry.entry_id)
                    self._reloaded_entry_ids.add(entry.entry_id)
                return existing_snapshot
            raise HomeKitBindingError(
                "A rollback snapshot already exists but HomeKit has a different value"
            )

        updated_options, original = bind_linked_motion_sensor(
            current_options, camera_entity_id, sensor_entity_id
        )
        snapshot = BindingSnapshot(
            homekit_entry_id=entry.entry_id,
            camera_entity_id=camera_entity_id,
            original_exists=original.exists,
            original_value=original.value,
            applied_value=sensor_entity_id,
            status="prepared",
        )
        self._snapshots[key] = snapshot
        await self._async_save()

        self.hass.config_entries.async_update_entry(entry, options=updated_options)
        snapshot.status = "applied"
        await self._async_save()
        return snapshot

    async def async_restore(self, camera_entity_id: str) -> tuple[bool, str]:
        """Restore one camera if its current value still belongs to us."""
        key = self._snapshot_key(camera_entity_id)
        snapshot = self._snapshots.get(key)
        if snapshot is None:
            return False, "snapshot_missing"

        entry = self.hass.config_entries.async_get_entry(snapshot.homekit_entry_id)
        if entry is None:
            return False, "homekit_entry_missing"

        updated, restored, reason = restore_linked_motion_sensor(
            dict(entry.options),
            camera_entity_id,
            applied_value=snapshot.applied_value,
            original=OriginalLinkedMotion(
                exists=snapshot.original_exists, value=snapshot.original_value
            ),
        )
        if not restored:
            snapshot.status = f"conflict:{reason}"
            await self._async_save()
            return False, reason

        snapshot.status = "restoring"
        await self._async_save()
        self.hass.config_entries.async_update_entry(entry, options=updated)
        self._snapshots.pop(key, None)
        await self._async_save()
        return True, reason

    async def async_restore_many(
        self, camera_entity_ids: Iterable[str]
    ) -> dict[str, tuple[bool, str]]:
        """Restore several cameras."""
        return {
            camera: await self.async_restore(camera) for camera in camera_entity_ids
        }

    async def async_forget_many(self, camera_entity_ids: Iterable[str]) -> None:
        """Clear rollback records after the integration itself is deleted."""
        changed = False
        for camera in camera_entity_ids:
            if self._snapshots.pop(self._snapshot_key(camera), None) is not None:
                changed = True
        if changed:
            await self._async_save()

    def diagnostic_snapshots(self) -> list[dict[str, Any]]:
        """Return non-secret rollback state for diagnostics."""
        return [snapshot.as_dict() for snapshot in self._snapshots.values()]

