"""Config flow for HKSV Plus named trigger rules."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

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
    CONF_DEFAULT_HOLD_SECONDS,
    CONF_ENABLED,
    CONF_RISK_ACKNOWLEDGED,
    CONF_RULE_ID,
    CONF_RULE_NAME,
    CONF_RULES,
    CONF_TARGET_CAMERAS,
    CONF_TRIGGER_ENTITIES,
    CONF_TRIGGER_MODE,
    CONF_TRIGGER_STATE,
    DEFAULT_HOLD_SECONDS,
    DOMAIN,
    MAX_HOLD_SECONDS,
    MIN_HOLD_SECONDS,
    TRIGGER_MODE_AUTO,
    TRIGGER_MODE_STATE,
    TRIGGER_MODES,
)
from .trigger_logic import legacy_default_rule

CAMERA_DOMAIN = "camera"
SELECTED_RULE = "selected_rule"


def _rule_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    values = defaults or {}
    return vol.Schema(
        {
            vol.Required(
                CONF_RULE_NAME, default=values.get(CONF_RULE_NAME, "預設規則")
            ): selector.TextSelector(),
            vol.Required(
                CONF_TRIGGER_ENTITIES,
                default=values.get(CONF_TRIGGER_ENTITIES, []),
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(multiple=True)
            ),
            vol.Required(
                CONF_TARGET_CAMERAS,
                default=values.get(CONF_TARGET_CAMERAS, []),
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain=CAMERA_DOMAIN,
                    multiple=True,
                )
            ),
            vol.Required(
                CONF_TRIGGER_MODE,
                default=values.get(CONF_TRIGGER_MODE, TRIGGER_MODE_AUTO),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=list(TRIGGER_MODES),
                    translation_key="trigger_mode",
                )
            ),
            vol.Optional(
                CONF_TRIGGER_STATE,
                default=values.get(CONF_TRIGGER_STATE, ""),
            ): selector.TextSelector(),
            vol.Required(
                CONF_ENABLED, default=values.get(CONF_ENABLED, True)
            ): selector.BooleanSelector(),
        }
    )


def _global_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    values = defaults or {}
    return vol.Schema(
        {
            vol.Required(
                CONF_AUTO_BIND, default=values.get(CONF_AUTO_BIND, False)
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_RISK_ACKNOWLEDGED,
                default=values.get(CONF_RISK_ACKNOWLEDGED, False),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_DEFAULT_HOLD_SECONDS,
                default=values.get(
                    CONF_DEFAULT_HOLD_SECONDS, DEFAULT_HOLD_SECONDS
                ),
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


def _user_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    return _rule_schema(defaults).extend(_global_schema(defaults).schema)


def _rule_errors(data: dict[str, Any]) -> dict[str, str]:
    errors: dict[str, str] = {}
    if not data.get(CONF_TRIGGER_ENTITIES):
        errors[CONF_TRIGGER_ENTITIES] = "trigger_required"
    if not data.get(CONF_TARGET_CAMERAS):
        errors[CONF_TARGET_CAMERAS] = "camera_required"
    if (
        data.get(CONF_TRIGGER_MODE) == TRIGGER_MODE_STATE
        and not str(data.get(CONF_TRIGGER_STATE, "")).strip()
    ):
        errors[CONF_TRIGGER_STATE] = "state_required"
    return errors


def _make_rule(data: dict[str, Any], rule_id: str | None = None) -> dict[str, Any]:
    return {
        CONF_RULE_ID: rule_id or uuid4().hex,
        CONF_RULE_NAME: str(data[CONF_RULE_NAME]).strip(),
        CONF_TRIGGER_ENTITIES: list(data[CONF_TRIGGER_ENTITIES]),
        CONF_TARGET_CAMERAS: list(data[CONF_TARGET_CAMERAS]),
        CONF_TRIGGER_MODE: data[CONF_TRIGGER_MODE],
        CONF_TRIGGER_STATE: (
            str(data.get(CONF_TRIGGER_STATE, "")).strip() or None
        ),
        CONF_ENABLED: bool(data[CONF_ENABLED]),
    }


def _camera_set(rules: list[dict[str, Any]]) -> set[str]:
    return {
        camera
        for rule in rules
        for camera in rule.get(CONF_TARGET_CAMERAS, [])
    }


class HKSVPlusConfigFlow(ConfigFlow, domain=DOMAIN):
    """Configure HKSV Plus."""

    VERSION = 2

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Create HKSV Plus with its first named rule."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        if user_input is not None:
            errors = _rule_errors(user_input)
            if user_input[CONF_AUTO_BIND] and not user_input[
                CONF_RISK_ACKNOWLEDGED
            ]:
                errors[CONF_RISK_ACKNOWLEDGED] = "risk_ack_required"
            if errors:
                return self.async_show_form(
                    step_id="user",
                    data_schema=_user_schema(user_input),
                    errors=errors,
                )
            rule = _make_rule(user_input)
            return self.async_create_entry(
                title="HKSV Plus",
                data={
                    CONF_NAME: "HKSV Plus",
                    CONF_RULES: [rule],
                    CONF_AUTO_BIND: user_input[CONF_AUTO_BIND],
                    CONF_RISK_ACKNOWLEDGED: user_input[
                        CONF_RISK_ACKNOWLEDGED
                    ],
                    CONF_DEFAULT_HOLD_SECONDS: user_input[
                        CONF_DEFAULT_HOLD_SECONDS
                    ],
                },
            )
        return self.async_show_form(step_id="user", data_schema=_user_schema())

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return HKSVPlusOptionsFlow()


class HKSVPlusOptionsFlow(OptionsFlow):
    """Manage named rules and global binding behavior."""

    def __init__(self) -> None:
        self._selected_rule_id: str | None = None

    def _settings(self) -> dict[str, Any]:
        current = dict(self.config_entry.data)
        current.update(self.config_entry.options)
        if not isinstance(current.get(CONF_RULES), list):
            current[CONF_RULES] = [legacy_default_rule(current)]
        return current

    def _rules(self) -> list[dict[str, Any]]:
        return [
            dict(rule)
            for rule in self._settings()[CONF_RULES]
            if isinstance(rule, dict)
        ]

    def _result_data(
        self,
        settings: dict[str, Any],
        rules: list[dict[str, Any]],
    ) -> dict[str, Any]:
        return {
            CONF_RULES: rules,
            CONF_AUTO_BIND: bool(settings.get(CONF_AUTO_BIND, False)),
            CONF_RISK_ACKNOWLEDGED: bool(
                settings.get(CONF_RISK_ACKNOWLEDGED, False)
            ),
            CONF_DEFAULT_HOLD_SECONDS: int(
                settings.get(
                    CONF_DEFAULT_HOLD_SECONDS, DEFAULT_HOLD_SECONDS
                )
            ),
        }

    async def _async_save_rules(
        self, rules: list[dict[str, Any]]
    ) -> ConfigFlowResult:
        settings = self._settings()
        removed_cameras = _camera_set(self._rules()) - _camera_set(rules)
        if removed_cameras:
            await self.config_entry.runtime_data.manager.async_restore(
                removed_cameras
            )
        return self.async_create_entry(data=self._result_data(settings, rules))

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the options menu."""
        return self.async_show_menu(
            step_id="init",
            menu_options=["general", "add_rule", "edit_rule", "delete_rule"],
        )

    async def async_step_general(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Update hold time and automatic HomeKit binding."""
        settings = self._settings()
        if user_input is not None:
            if user_input[CONF_AUTO_BIND] and not user_input[
                CONF_RISK_ACKNOWLEDGED
            ]:
                return self.async_show_form(
                    step_id="general",
                    data_schema=_global_schema(user_input),
                    errors={
                        CONF_RISK_ACKNOWLEDGED: "risk_ack_required"
                    },
                )
            if settings.get(CONF_AUTO_BIND, False) and not user_input[
                CONF_AUTO_BIND
            ]:
                await self.config_entry.runtime_data.manager.async_restore()
            settings.update(user_input)
            return self.async_create_entry(
                data=self._result_data(settings, self._rules())
            )
        return self.async_show_form(
            step_id="general",
            data_schema=self.add_suggested_values_to_schema(
                _global_schema(), settings
            ),
        )

    async def async_step_add_rule(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a named trigger rule."""
        if user_input is not None:
            errors = _rule_errors(user_input)
            if errors:
                return self.async_show_form(
                    step_id="add_rule",
                    data_schema=_rule_schema(user_input),
                    errors=errors,
                )
            return await self._async_save_rules(
                [*self._rules(), _make_rule(user_input)]
            )
        return self.async_show_form(
            step_id="add_rule", data_schema=_rule_schema()
        )

    def _rule_picker_schema(self) -> vol.Schema:
        options = [
            {
                "value": rule[CONF_RULE_ID],
                "label": rule[CONF_RULE_NAME],
            }
            for rule in self._rules()
        ]
        return vol.Schema(
            {
                vol.Required(SELECTED_RULE): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options)
                )
            }
        )

    async def async_step_edit_rule(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose a rule to edit."""
        if user_input is not None:
            self._selected_rule_id = user_input[SELECTED_RULE]
            return await self.async_step_edit_rule_form()
        return self.async_show_form(
            step_id="edit_rule", data_schema=self._rule_picker_schema()
        )

    async def async_step_edit_rule_form(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit the chosen rule."""
        rules = self._rules()
        selected = next(
            rule
            for rule in rules
            if rule[CONF_RULE_ID] == self._selected_rule_id
        )
        if user_input is not None:
            errors = _rule_errors(user_input)
            if errors:
                return self.async_show_form(
                    step_id="edit_rule_form",
                    data_schema=_rule_schema(user_input),
                    errors=errors,
                )
            updated = [
                _make_rule(user_input, rule[CONF_RULE_ID])
                if rule[CONF_RULE_ID] == self._selected_rule_id
                else rule
                for rule in rules
            ]
            return await self._async_save_rules(updated)
        return self.async_show_form(
            step_id="edit_rule_form",
            data_schema=self.add_suggested_values_to_schema(
                _rule_schema(), selected
            ),
        )

    async def async_step_delete_rule(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Delete a rule and restore cameras no longer used by another rule."""
        rules = self._rules()
        if len(rules) <= 1:
            return self.async_abort(reason="last_rule_cannot_be_deleted")
        if user_input is not None:
            selected = user_input[SELECTED_RULE]
            return await self._async_save_rules(
                [rule for rule in rules if rule[CONF_RULE_ID] != selected]
            )
        return self.async_show_form(
            step_id="delete_rule", data_schema=self._rule_picker_schema()
        )
