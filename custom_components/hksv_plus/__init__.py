"""HKSV Plus integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.start import async_at_started

from .const import (
    ATTR_CAMERAS,
    ATTR_HOLD_SECONDS,
    ATTR_SOURCE,
    CONF_AUTO_BIND,
    CONF_CAMERAS,
    CONF_DEFAULT_HOLD_SECONDS,
    CONF_SOURCE_ENTITIES,
    DEFAULT_HOLD_SECONDS,
    DOMAIN,
    MAX_HOLD_SECONDS,
    MIN_HOLD_SECONDS,
    PLATFORMS,
    SERVICE_RESTORE,
    SERVICE_TRIGGER,
)
from .homekit_adapter import HomeKitAdapter
from .manager import HKSVPlusManager
from .models import RuntimeData

_LOGGER = logging.getLogger(__name__)

TRIGGER_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CAMERAS): cv.entity_ids,
        vol.Optional(ATTR_HOLD_SECONDS): vol.All(
            vol.Coerce(int),
            vol.Range(min=MIN_HOLD_SECONDS, max=MAX_HOLD_SECONDS),
        ),
        vol.Optional(ATTR_SOURCE, default="automation"): cv.string,
    }
)

RESTORE_SCHEMA = vol.Schema({vol.Optional(ATTR_CAMERAS): cv.entity_ids})


def _entry_settings(entry: ConfigEntry) -> dict[str, Any]:
    """Return effective settings with options taking precedence."""
    settings = dict(entry.data)
    settings.update(entry.options)
    return settings


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up HKSV Plus."""
    settings = _entry_settings(entry)
    manager = HKSVPlusManager(
        hass,
        entry,
        list(settings[CONF_CAMERAS]),
        source_entities=list(settings.get(CONF_SOURCE_ENTITIES, [])),
        default_hold_seconds=int(
            settings.get(CONF_DEFAULT_HOLD_SECONDS, DEFAULT_HOLD_SECONDS)
        ),
        auto_bind=bool(settings.get(CONF_AUTO_BIND, False)),
    )
    entry.runtime_data = RuntimeData(manager=manager)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def async_start_manager(_hass: HomeAssistant) -> None:
        """Start after all startup config entries had a chance to load."""
        await manager.async_start()

    entry.async_on_unload(async_at_started(hass, async_start_manager))

    async def async_handle_trigger(call: ServiceCall) -> None:
        cameras = call.data.get(ATTR_CAMERAS)
        await manager.async_trigger(
            cameras,
            hold_seconds=call.data.get(ATTR_HOLD_SECONDS),
            source=call.data[ATTR_SOURCE],
        )

    async def async_handle_restore(call: ServiceCall) -> None:
        results = await manager.async_restore(call.data.get(ATTR_CAMERAS))
        for camera, (restored, reason) in results.items():
            if not restored:
                _LOGGER.warning(
                    "Did not restore %s HomeKit motion link: %s", camera, reason
                )

    hass.services.async_register(
        DOMAIN, SERVICE_TRIGGER, async_handle_trigger, schema=TRIGGER_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_RESTORE, async_handle_restore, schema=RESTORE_SCHEMA
    )
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload when HKSV Plus options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload HKSV Plus without altering persistent HomeKit bindings."""
    await entry.runtime_data.manager.async_shutdown()
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.services.async_remove(DOMAIN, SERVICE_TRIGGER)
        hass.services.async_remove(DOMAIN, SERVICE_RESTORE)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Restore linked motion settings when the integration entry is deleted."""
    settings = _entry_settings(entry)
    adapter = HomeKitAdapter(hass)
    await adapter.async_initialize()
    results = await adapter.async_restore_many(settings.get(CONF_CAMERAS, []))
    conflicts = {
        camera: reason
        for camera, (restored, reason) in results.items()
        if not restored and reason != "snapshot_missing"
    }
    if conflicts:
        _LOGGER.warning("Some HomeKit bindings were not restored: %s", conflicts)
