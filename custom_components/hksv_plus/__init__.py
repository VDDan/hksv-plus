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
    CONF_CAMERA,
    CONF_DEFAULT_HOLD_SECONDS,
    CONF_RISK_ACKNOWLEDGED,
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
from .entry_logic import entry_camera, migrated_rules, rules_from_settings
from .homekit_adapter import HomeKitAdapter
from .manager import HKSVPlusManager
from .models import RuntimeData

_LOGGER = logging.getLogger(__name__)
DATA_MANAGERS = "managers"
DATA_ADAPTER = "adapter"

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


def _camera_title(hass: HomeAssistant, camera: str) -> str:
    state = hass.states.get(camera)
    name = state.name if state is not None else camera
    return f"{name} · HKSV Plus"


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Register actions once for all camera entries."""
    domain_data = hass.data.setdefault(
        DOMAIN,
        {
            DATA_MANAGERS: {},
            DATA_ADAPTER: HomeKitAdapter(hass),
        },
    )
    managers: dict[str, HKSVPlusManager] = domain_data[DATA_MANAGERS]
    await domain_data[DATA_ADAPTER].async_initialize()

    async def async_handle_trigger(call: ServiceCall) -> None:
        requested = set(call.data.get(ATTR_CAMERAS, []))
        for manager in list(managers.values()):
            if requested and manager.camera not in requested:
                continue
            await manager.async_trigger(
                hold_seconds=call.data.get(ATTR_HOLD_SECONDS),
                source=call.data[ATTR_SOURCE],
            )

    async def async_handle_trigger_rule(call: ServiceCall) -> None:
        for manager in list(managers.values()):
            await manager.async_trigger_rule(
                call.data[ATTR_RULE],
                hold_seconds=call.data.get(ATTR_HOLD_SECONDS),
                source=call.data[ATTR_SOURCE],
            )

    async def async_handle_restore(call: ServiceCall) -> None:
        requested = set(call.data.get(ATTR_CAMERAS, []))
        for manager in list(managers.values()):
            if requested and manager.camera not in requested:
                continue
            results = await manager.async_restore()
            options = dict(manager.entry.options)
            options[CONF_AUTO_BIND] = False
            hass.config_entries.async_update_entry(
                manager.entry, options=options
            )
            for camera, (restored, reason) in results.items():
                if not restored:
                    _LOGGER.warning(
                        "Did not restore %s HomeKit motion link: %s",
                        camera,
                        reason,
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


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate a legacy single-camera entry to one-camera-per-entry storage."""
    if entry.version >= 3:
        return True

    settings = _entry_settings(entry)
    camera = entry_camera(settings)
    if camera is None:
        _LOGGER.error(
            "Cannot automatically split a legacy multi-camera HKSV Plus entry; "
            "remove it and add one entry per camera"
        )
        return False

    rules = migrated_rules(settings, camera)
    data = {
        CONF_CAMERA: camera,
        CONF_RULES: rules,
        CONF_AUTO_BIND: bool(settings.get(CONF_AUTO_BIND, False)),
        CONF_DEFAULT_HOLD_SECONDS: int(
            settings.get(
                CONF_DEFAULT_HOLD_SECONDS, DEFAULT_HOLD_SECONDS
            )
        ),
    }
    if CONF_RISK_ACKNOWLEDGED in settings:
        data[CONF_RISK_ACKNOWLEDGED] = bool(
            settings[CONF_RISK_ACKNOWLEDGED]
        )

    hass.config_entries.async_update_entry(
        entry,
        data=data,
        options={},
        version=3,
        unique_id=camera,
        title=_camera_title(hass, camera),
    )
    _LOGGER.info("Migrated HKSV Plus to one camera per entry")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up one HKSV Plus camera entry."""
    settings = _entry_settings(entry)
    camera = entry_camera(settings)
    if camera is None:
        _LOGGER.error("HKSV Plus entry does not contain exactly one camera")
        return False

    manager = HKSVPlusManager(
        hass,
        entry,
        camera,
        rules_from_settings(settings, camera),
        default_hold_seconds=int(
            settings.get(CONF_DEFAULT_HOLD_SECONDS, DEFAULT_HOLD_SECONDS)
        ),
        auto_bind=bool(settings.get(CONF_AUTO_BIND, False)),
        adapter=hass.data[DOMAIN][DATA_ADAPTER],
    )
    entry.runtime_data = RuntimeData(manager=manager)
    hass.data[DOMAIN][DATA_MANAGERS][entry.entry_id] = manager
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def async_start_manager(_hass: HomeAssistant) -> None:
        """Start after all startup config entries had a chance to load."""
        await manager.async_start()

    entry.async_on_unload(async_at_started(hass, async_start_manager))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload one camera when its settings change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload one camera without altering its persistent HomeKit binding."""
    await entry.runtime_data.manager.async_shutdown()
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data.get(DOMAIN, {}).get(DATA_MANAGERS, {}).pop(
            entry.entry_id, None
        )
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Restore and clear data for only the deleted camera entry."""
    settings = _entry_settings(entry)
    camera = entry_camera(settings)
    if camera is None:
        return

    domain_data = hass.data.get(DOMAIN, {})
    adapter = domain_data.get(DATA_ADAPTER)
    if adapter is None:
        adapter = HomeKitAdapter(hass)
        await adapter.async_initialize()
    restored, reason = await adapter.async_restore(camera)
    if not restored and reason != "snapshot_missing":
        _LOGGER.warning(
            "HomeKit binding for %s was not restored: %s", camera, reason
        )
    await adapter.async_forget_many([camera])

