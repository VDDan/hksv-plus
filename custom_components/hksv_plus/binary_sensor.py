"""Virtual HKSV motion sensors."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import slugify

from .models import RuntimeData


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[RuntimeData],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up one virtual motion sensor per selected camera."""
    manager = entry.runtime_data.manager
    async_add_entities(
        HKSVPlusMotionSensor(entry.entry_id, camera, manager)
        for camera in manager.cameras
    )


class HKSVPlusMotionSensor(BinarySensorEntity):
    """Aggregated motion output consumed by HomeKit Bridge."""

    _attr_device_class = BinarySensorDeviceClass.MOTION
    _attr_should_poll = False

    def __init__(self, entry_id: str, camera_entity_id: str, manager: Any) -> None:
        self.camera_entity_id = camera_entity_id
        self.manager = manager
        self._attr_unique_id = f"{entry_id}:{camera_entity_id}:motion"
        camera_name = camera_entity_id.split(".", 1)[-1].replace("_", " ").title()
        self._attr_name = f"{camera_name} HKSV Plus Motion"
        self.entity_id = f"binary_sensor.hksv_plus_{slugify(camera_entity_id)}_motion"
        self._attr_is_on = False
        self._last_source: str | None = None
        self._last_rule: str | None = None
        self._last_triggered_at: datetime | None = None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose useful local diagnostics."""
        return {
            "camera_entity_id": self.camera_entity_id,
            "last_source": self._last_source,
            "last_rule": self._last_rule,
            "last_triggered_at": self._last_triggered_at,
        }

    async def async_added_to_hass(self) -> None:
        """Register the output after the entity ID is final."""
        await super().async_added_to_hass()
        self.manager.async_register_output(self.camera_entity_id, self)
        self.async_write_ha_state()

    async def async_will_remove_from_hass(self) -> None:
        """Unregister the output."""
        self.manager.async_unregister_output(self.camera_entity_id)
        await super().async_will_remove_from_hass()

    @callback
    def async_set_motion(
        self,
        detected: bool,
        *,
        source: str | None = None,
        rule: str | None = None,
        triggered_at: datetime | None = None,
    ) -> None:
        """Update the virtual motion state."""
        self._attr_is_on = detected
        if detected:
            self._last_source = source
            self._last_rule = rule
            self._last_triggered_at = triggered_at
        self.async_write_ha_state()

