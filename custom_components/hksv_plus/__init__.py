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
    ATTR_CONFIRM,
    ATTR_HOLD_SECONDS,
    ATTR_RULE,
    ATTR_SOURCE,
    CONF_AUTO_BIND,
    CONF_DEFAULT_HOLD_SECONDS,
    CONF_RULES,
    DEFAULT_HOLD_SECONDS,
    DOMAIN,
    MAX_HOLD_SECONDS,
    MIN_HOLD_SECONDS,
    PLATFORMS,
    SERVICE_RESTORE,
    SERVICE_TRIGGER,
    SERVICE_TRIGGER_RULE,
)
from .homekit_adapter import HomeKitAdapter
from .manager import HKSVPlusManager
from .models import RuntimeData, TriggerRule
from .trigger_logic import legacy_default_rule

_LOGGER = logging.getLogger(__name__)

HOLD_SECONDS_SCHEMA = vol.All(
    vol.Coerce(int),
    vol.Range(min=MIN_HOLD_SECONDS, max=MAX_HOLD_SECONDS),
)

TRIGGER_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CAMERAS): cv.entity_ids,
        vol.Optional(ATTR_HOLD_SECONDS): HOLD_SECONDS_SCHEMA,
        vol.Optional(ATTR_SOURCE, default="automation"): cv.string,
    }
)

TRIGGER_RULE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_RULE): cv.string,
        vol.Optional(ATTR_HOLD_SECONDS): HOLD_SECONDS_SCHEMA,
        vol.Optional(ATTR_SOURCE, default="automation"): cv.string,
    }
)

RESTORE_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CAMERAS): cv.entity_ids,
        vol.Required(ATTR_CONFIRM): vol.In([True]),
    }
)


def _entry_settings(entry: ConfigEntry) -> dict[str, Any]:
    """Return effective settings with options taking precedence."""
    settings = dict(entry.data)
    settings.update(entry.options)
    return settings


def _rules_from_settings(settings: dict[str, Any]) -> list[TriggerRule]:
    """Return rules, including compatibility with the development preview."""
    raw_rules = settings.get(CONF_RULES)
    if not isinstance(raw_rules, list):
        raw_rules = [legacy_default_rule(settings)]
    return [
        TriggerRule.from_dict(rule)
        for rule in raw_rules
        if isinstance(rule, dict)
    ]


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate original all-to-all settings into one named rule."""
    if entry.version >= 2:
        return True
    settings = _entry_settings(entry)
    data = dict(entry.data)
    data[CONF_RULES] = [
        rule.as_dict() for rule in _rules_from_settings(settings)
    ]
    hass.config_entries.async_update_entry(entry, data=data, version=2)
    _LOGGER.info("Migrated HKSV Plus settings to named trigger rules")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up HKSV Plus."""
    settings = _entry_settings(entry)
    manager = HKSVPlusManager(
        hass,
        entry,
        _rules_from_settings(settings),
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
        await manager.async_trigger(
            call.data.get(ATTR_CAMERAS),
            hold_seconds=call.data.get(ATTR_HOLD_SECONDS),
            source=call.data[ATTR_SOURCE],
        )

    async def async_handle_trigger_rule(call: ServiceCall) -> None:
        await manager.async_trigger_rule(
            call.data[ATTR_RULE],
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
        DOMAIN,
        SERVICE_TRIGGER_RULE,
        async_handle_trigger_rule,
        schema=TRIGGER_RULE_SCHEMA,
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
        hass.services.async_remove(DOMAIN, SERVICE_TRIGGER_RULE)
        hass.services.async_remove(DOMAIN, SERVICE_RESTORE)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Restore HomeKit and clear the rollback journal during deletion."""
    settings = _entry_settings(entry)
    cameras = list(
        dict.fromkeys(
            camera
            for rule in _rules_from_settings(settings)
            for camera in rule.target_cameras
        )
    )
    adapter = HomeKitAdapter(hass)
    await adapter.async_initialize()
    results = await adapter.async_restore_many(cameras)
    conflicts = {
        camera: reason
        for camera, (restored, reason) in results.items()
        if not restored and reason != "snapshot_missing"
    }
    if conflicts:
        _LOGGER.warning("Some HomeKit bindings were not restored: %s", conflicts)
    await adapter.async_forget_many(cameras)
