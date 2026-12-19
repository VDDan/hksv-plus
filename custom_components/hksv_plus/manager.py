"""Virtual motion state, named rules, and trigger timing for HKSV Plus."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
)

from .homekit_adapter import HomeKitAdapter, HomeKitBindingError
from .models import TriggerRule
from .trigger_logic import merge_unique_targets, should_trigger_rule

if TYPE_CHECKING:
    from .binary_sensor import HKSVPlusMotionSensor


class HKSVPlusManager:
    """Map named trigger rules to one virtual motion sensor per camera."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        rules: list[TriggerRule],
        *,
        default_hold_seconds: int,
        auto_bind: bool,
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.rules = rules
        self.default_hold_seconds = default_hold_seconds
        self.auto_bind = auto_bind
        self.cameras = list(
            dict.fromkeys(
                camera for rule in rules for camera in rule.target_cameras
            )
        )
        self.source_entities = list(
            dict.fromkeys(
                entity for rule in rules for entity in rule.trigger_entities
            )
        )
        self.adapter = HomeKitAdapter(hass)
        self._outputs: dict[str, HKSVPlusMotionSensor] = {}
        self._cancel_timers: dict[str, Callable[[], None]] = {}
        self._motion_until: dict[str, datetime] = {}
        self._source_unsubs: list[Callable[[], None]] = []
        self.ignored_sources: list[str] = []
        self.binding_errors: dict[str, str] = {}
        self.restore_errors: dict[str, str] = {}
        self._rule_last_trigger: dict[str, dict[str, Any]] = {}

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
        """Load the journal, track rule inputs, and bind ready sensors."""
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
                self.binding_errors.pop(camera, None)
            except HomeKitBindingError as err:
                self.binding_errors[camera] = str(err)

    @callback
    def _async_source_changed(self, event: Any) -> None:
        """Evaluate all rules that use the changed entity."""
        old_state = event.data.get("old_state")
        new_state = event.data.get("new_state")
        if old_state is None or new_state is None:
            return
        if old_state.state == new_state.state:
            return

        entity_id = new_state.entity_id
        domain = entity_id.split(".", 1)[0]
        matched = [
            rule
            for rule in self.rules
            if rule.enabled
            and entity_id in rule.trigger_entities
            and should_trigger_rule(
                domain,
                old_state.state,
                new_state.state,
                rule.trigger_mode,
                rule.trigger_state,
            )
        ]
        if not matched:
            return

        targets = merge_unique_targets(
            rule.target_cameras for rule in matched
        )
        now = datetime.now(UTC)
        for rule in matched:
            self._rule_last_trigger[rule.rule_id] = {
                "source": entity_id,
                "triggered_at": now,
            }
        rule_names = ", ".join(rule.name for rule in matched)
        self.entry.async_create_task(
            self.hass,
            self.async_trigger(
                targets,
                source=entity_id,
                rule=rule_names,
            ),
            f"hksv_plus.trigger.{entity_id}",
        )

    @callback
    def _async_motion_off(self, camera_entity_id: str, _now: datetime) -> None:
        self._cancel_timers.pop(camera_entity_id, None)
        self._motion_until.pop(camera_entity_id, None)
        if output := self._outputs.get(camera_entity_id):
            output.async_set_motion(False)

    async def async_trigger(
        self,
        cameras: Iterable[str] | None = None,
        *,
        hold_seconds: int | None = None,
        source: str = "manual",
        rule: str | None = None,
    ) -> dict[str, str]:
        """Turn target motion sensors on and extend their off timer."""
        duration = (
            hold_seconds
            if hold_seconds is not None
            else self.default_hold_seconds
        )
        targets = list(cameras) if cameras else list(self.cameras)
        results: dict[str, str] = {}
        triggered_at = datetime.now(UTC)

        for camera in dict.fromkeys(targets):
            output = self._outputs.get(camera)
            if output is None:
                results[camera] = "not_configured"
                continue
            if cancel := self._cancel_timers.pop(camera, None):
                cancel()
            output.async_set_motion(
                True,
                source=source,
                rule=rule,
                triggered_at=triggered_at,
            )
            self._motion_until[camera] = triggered_at + timedelta(seconds=duration)
            self._cancel_timers[camera] = async_call_later(
                self.hass,
                duration,
                partial(self._async_motion_off, camera),
            )
            results[camera] = "triggered"
        return results

    async def async_trigger_rule(
        self,
        rule_reference: str,
        *,
        hold_seconds: int | None = None,
        source: str = "automation",
    ) -> dict[str, str]:
        """Execute one enabled rule by ID or user-visible name."""
        rule = next(
            (
                candidate
                for candidate in self.rules
                if candidate.enabled
                and rule_reference in (candidate.rule_id, candidate.name)
            ),
            None,
        )
        if rule is None:
            return {"rule": "not_found_or_disabled"}
        now = datetime.now(UTC)
        self._rule_last_trigger[rule.rule_id] = {
            "source": source,
            "triggered_at": now,
        }
        return await self.async_trigger(
            rule.target_cameras,
            hold_seconds=hold_seconds,
            source=source,
            rule=rule.name,
        )

    async def async_restore(self, cameras: Iterable[str] | None = None) -> Any:
        """Restore original HomeKit linked motion settings."""
        targets = list(cameras) if cameras else list(self.cameras)
        results = await self.adapter.async_restore_many(targets)
        self.restore_errors = {
            camera: reason
            for camera, (restored, reason) in results.items()
            if not restored and reason != "snapshot_missing"
        }
        return results

    async def async_shutdown(self) -> None:
        """Cancel timers and turn virtual motion off."""
        for unsubscribe in self._source_unsubs:
            unsubscribe()
        self._source_unsubs.clear()
        for cancel in self._cancel_timers.values():
            cancel()
        self._cancel_timers.clear()
        self._motion_until.clear()
        for output in self._outputs.values():
            output.async_set_motion(False)

    def diagnostics(self) -> dict[str, Any]:
        """Return runtime state for the privacy filter."""
        return {
            "cameras": list(self.cameras),
            "source_entities": list(self.source_entities),
            "ignored_sources": list(self.ignored_sources),
            "rules": [
                {
                    **rule.as_dict(),
                    "last_trigger": self._rule_last_trigger.get(rule.rule_id),
                }
                for rule in self.rules
            ],
            "outputs": {
                camera: {
                    "entity_id": output.entity_id,
                    "is_on": output.is_on,
                    "motion_until": self._motion_until.get(camera),
                }
                for camera, output in self._outputs.items()
            },
            "binding_errors": dict(self.binding_errors),
            "restore_errors": dict(self.restore_errors),
            "bindings": self.adapter.diagnostic_snapshots(),
        }
