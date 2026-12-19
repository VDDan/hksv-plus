"""Config flow for HKSV Plus."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_AUTO_BIND,
    CONF_CAMERAS,
    CONF_DEFAULT_HOLD_SECONDS,
    CONF_SOURCE_ENTITIES,
    DEFAULT_HOLD_SECONDS,
    DOMAIN,
    MAX_HOLD_SECONDS,
    MIN_HOLD_SECONDS,
)

CAMERA_DOMAIN = "camera"


def _schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    values = defaults or {}
    return vol.Schema(
        {
            vol.Required(
                CONF_CAMERAS, default=values.get(CONF_CAMERAS, [])
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain=CAMERA_DOMAIN,
                    multiple=True,
                )
            ),
            vol.Required(
                CONF_AUTO_BIND, default=values.get(CONF_AUTO_BIND, False)
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_SOURCE_ENTITIES,
                default=values.get(CONF_SOURCE_ENTITIES, []),
            ): selector.EntitySelector(selector.EntitySelectorConfig(multiple=True)),
            vol.Required(
                CONF_DEFAULT_HOLD_SECONDS,
                default=values.get(CONF_DEFAULT_HOLD_SECONDS, DEFAULT_HOLD_SECONDS),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=MIN_HOLD_SECONDS,
                    max=MAX_HOLD_SECONDS,
                    step=1,
                    mode=selector.NumberSelectorMode.BOX,
                    unit_of_measurement="s",
                )
            ),
        }
    )


class HKSVPlusConfigFlow(ConfigFlow, domain=DOMAIN):
    """Configure HKSV Plus."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Create the single HKSV Plus config entry."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        if user_input is not None:
            cameras = user_input[CONF_CAMERAS]
            if not cameras:
                return self.async_show_form(
                    step_id="user",
                    data_schema=_schema(user_input),
                    errors={CONF_CAMERAS: "camera_required"},
                )
            return self.async_create_entry(
                title="HKSV Plus",
                data={CONF_NAME: "HKSV Plus", **user_input},
            )
        return self.async_show_form(step_id="user", data_schema=_schema())

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return HKSVPlusOptionsFlow()


class HKSVPlusOptionsFlow(OptionsFlow):
    """Update cameras and binding behavior."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage options."""
        current = dict(self.config_entry.data)
        current.update(self.config_entry.options)

        if user_input is not None:
            if not user_input[CONF_CAMERAS]:
                return self.async_show_form(
                    step_id="init",
                    data_schema=_schema(user_input),
                    errors={CONF_CAMERAS: "camera_required"},
                )

            previous_cameras = set(current[CONF_CAMERAS])
            next_cameras = set(user_input[CONF_CAMERAS])
            restore_targets = previous_cameras - next_cameras
            if current.get(CONF_AUTO_BIND, False) and not user_input[CONF_AUTO_BIND]:
                restore_targets |= previous_cameras
            if restore_targets:
                await self.config_entry.runtime_data.manager.async_restore(
                    restore_targets
                )
            return self.async_create_entry(data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(_schema(), current),
        )
