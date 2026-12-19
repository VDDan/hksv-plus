"""Virtual motion state and trigger timing for HKSV Plus."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from functools import partial
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
)

from .homekit_adapter import HomeKitAdapter, HomeKitBindingError
from .trigger_logic import should_trigger_source

if TYPE_CHECKING:
    from .binary_sensor import HKSVPlusMotionSensor


class HKSVPlusManager:
    """Manage one virtual motion sensor per camera."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        cameras: list[str],
        *,
        source_entities: list[str],
        default_hold_seconds: int,
        auto_bind: bool,
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.cameras = cameras
        self.source_entities = source_entities
        self.default_hold_seconds = default_hold_seconds
        self.auto_bind = auto_bind
        self.adapter = HomeKitAdapter(hass)
        self._outputs: dict[str, HKSVPlusMotionSensor] = {}
        self._cancel_timers: dict[str, Callable[[], None]] = {}
        self._source_unsubs: list[Callable[[], None]] = []
        self.ignored_sources: list[str] = []
        self.binding_errors: dict[str, str] = {}

    @callback
    def async_register_output(
        self, camera_entity_id: str, entity: HKSVPlusMotionSensor
    ) -> None:
        """Register an entity after Home Assistant assigns its entity ID."""
        self._outputs[camera_entity_id] = entity

    @callback
    def async_unregister_output(self, camera_entity_id: str) -> None:
        """Unregister an entity being removed."""
        self._outputs.pop(camera_entity_id, None)

    async def async_start(self) -> None:
        """Load the journal and optionally bind ready virtual sensors."""
        await self.adapter.async_initialize()
        output_entity_ids = {
            output.entity_id for output in self._outputs.values() if output.entity_id
        }
        safe_sources = [
            source for source in self.source_entities if source not in output_entity_ids
        ]
        self.ignored_sources = [
            source for source in self.source_entities if source in output_entity_ids
        ]
        if safe_sources:
            self._source_unsubs.append(
                async_track_state_change_event(
                    self.hass,
                    safe_sources,
                    self._async_source_changed,
                )
            )
        if not self.auto_bind:
            return
        for camera in self.cameras:
            output = self._outputs.get(camera)
            if output is None or output.entity_id is None:
                self.binding_errors[camera] = "virtual_sensor_not_registered"
                continue
            try:
                await self.adapter.async_bind(camera, output.entity_id)
            except HomeKitBindingError as err:
                self.binding_errors[camera] = str(err)

    @callback
    def _async_source_changed(self, event: Any) -> None:
        """Convert useful entity transitions into a motion trigger."""
        old_state = event.data.get("old_state")
        new_state = event.data.get("new_state")
        if old_state is None or new_state is None:
            return
        # Attribute-only changes must not wake the HKSV motion output.
        if old_state.state == new_state.state:
            return

        domain = new_state.entity_id.split(".", 1)[0]
        if not should_trigger_source(domain, old_state.state, new_state.state):
            return

        self.entry.async_create_task(
            self.hass,
            self.async_trigger(source=new_state.entity_id),
            f"hksv_plus.trigger.{new_state.entity_id}",
        )

    @callback
    def _async_motion_off(self, camera_entity_id: str, _now: datetime) -> None:
        self._cancel_timers.pop(camera_entity_id, None)
        if output := self._outputs.get(camera_entity_id):
            output.async_set_motion(False)

    async def async_trigger(
        self,
        cameras: Iterable[str] | None = None,
        *,
        hold_seconds: int | None = None,
        source: str = "manual",
    ) -> dict[str, str]:
        """Turn target motion sensors on and extend their off timer."""
        duration = hold_seconds or self.default_hold_seconds
        targets = list(cameras) if cameras else list(self.cameras)
        results: dict[str, str] = {}

        for camera in targets:
            output = self._outputs.get(camera)
            if output is None:
                results[camera] = "not_configured"
                continue
            if cancel := self._cancel_timers.pop(camera, None):
                cancel()
            output.async_set_motion(
                True,
                source=source,
                triggered_at=datetime.now(UTC),
            )
            self._cancel_timers[camera] = async_call_later(
                self.hass,
                duration,
                partial(self._async_motion_off, camera),
            )
            results[camera] = "triggered"
        return results

    async def async_restore(self, cameras: Iterable[str] | None = None) -> Any:
        """Restore original HomeKit linked motion settings."""
        targets = list(cameras) if cameras else list(self.cameras)
        return await self.adapter.async_restore_many(targets)

    async def async_shutdown(self) -> None:
        """Cancel timers and turn virtual motion off."""
        for unsubscribe in self._source_unsubs:
            unsubscribe()
        self._source_unsubs.clear()
        for cancel in self._cancel_timers.values():
            cancel()
        self._cancel_timers.clear()
        for output in self._outputs.values():
            output.async_set_motion(False)

    def diagnostics(self) -> dict[str, Any]:
        """Return non-secret runtime state."""
        return {
            "cameras": list(self.cameras),
            "source_entities": list(self.source_entities),
            "ignored_sources": list(self.ignored_sources),
            "outputs": {
                camera: {
                    "entity_id": output.entity_id,
                    "is_on": output.is_on,
                }
                for camera, output in self._outputs.items()
            },
            "binding_errors": dict(self.binding_errors),
            "bindings": self.adapter.diagnostic_snapshots(),
        }
