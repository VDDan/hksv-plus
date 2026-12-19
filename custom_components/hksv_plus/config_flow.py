"""Config flow for one-camera-per-entry HKSV Plus setup."""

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
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_AUTO_BIND,
    CONF_CAMERA,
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

CAMERA_DOMAIN = "camera"
SELECTED_CONDITION = "selected_condition"


def _condition_schema(
    defaults: dict[str, Any] | None = None,
    default_name: str = "Default condition",
) -> vol.Schema:
    values = defaults or {}
    return vol.Schema(
        {
            vol.Required(
                CONF_RULE_NAME,
                default=values.get(CONF_RULE_NAME, default_name),
            ): selector.TextSelector(),
            vol.Required(
                CONF_TRIGGER_ENTITIES,
                default=values.get(CONF_TRIGGER_ENTITIES, []),
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(multiple=True)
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


def _camera_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    values = defaults or {}
    camera_key: Any = vol.Required(CONF_CAMERA)
    if values.get(CONF_CAMERA):
        camera_key = vol.Required(
            CONF_CAMERA, default=values[CONF_CAMERA]
        )
    return vol.Schema(
        {
            camera_key: selector.EntitySelector(
                selector.EntitySelectorConfig(domain=CAMERA_DOMAIN)
            )
        }
    )


def _connection_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    values = defaults or {}
    return vol.Schema(
        {
            vol.Required(
                CONF_AUTO_BIND, default=values.get(CONF_AUTO_BIND, True)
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


def _setup_schema(
    defaults: dict[str, Any] | None = None,
    default_name: str = "Default condition",
) -> vol.Schema:
    return (
        _camera_schema(defaults)
        .extend(_condition_schema(defaults, default_name).schema)
        .extend(_connection_schema(defaults).schema)
    )


def _condition_errors(data: dict[str, Any]) -> dict[str, str]:
    errors: dict[str, str] = {}
    if not data.get(CONF_TRIGGER_ENTITIES):
        errors[CONF_TRIGGER_ENTITIES] = "trigger_required"
    if (
        data.get(CONF_TRIGGER_MODE) == TRIGGER_MODE_STATE
        and not str(data.get(CONF_TRIGGER_STATE, "")).strip()
    ):
        errors[CONF_TRIGGER_STATE] = "state_required"
    return errors


def _make_condition(
    data: dict[str, Any],
    camera: str,
    condition_id: str | None = None,
) -> dict[str, Any]:
    return {
        CONF_RULE_ID: condition_id or uuid4().hex,
        CONF_RULE_NAME: str(data[CONF_RULE_NAME]).strip(),
        CONF_TRIGGER_ENTITIES: list(data[CONF_TRIGGER_ENTITIES]),
        CONF_TARGET_CAMERAS: [camera],
        CONF_TRIGGER_MODE: data[CONF_TRIGGER_MODE],
        CONF_TRIGGER_STATE: (
            str(data.get(CONF_TRIGGER_STATE, "")).strip() or None
        ),
        CONF_ENABLED: bool(data[CONF_ENABLED]),
    }


def _camera_title(hass: Any, camera: str) -> str:
    state = hass.states.get(camera)
    name = state.name if state is not None else camera
    return f"{name} · HKSV Plus"


class HKSVPlusConfigFlow(ConfigFlow, domain=DOMAIN):
    """Configure one HKSV Plus camera."""

    VERSION = 3

    def __init__(self) -> None:
        self._pending_setup: dict[str, Any] | None = None

    def _default_condition_name(self) -> str:
        language = self.hass.config.language.lower()
        return (
            "預設錄影條件"
            if language.startswith("zh")
            else "Default condition"
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Create one camera entry and its first recording condition."""
        if user_input is not None:
            errors = _condition_errors(user_input)
            if user_input[CONF_AUTO_BIND] and not user_input[
                CONF_RISK_ACKNOWLEDGED
            ]:
                errors[CONF_RISK_ACKNOWLEDGED] = "risk_ack_required"
            if errors:
                return self.async_show_form(
                    step_id="user",
                    data_schema=_setup_schema(
                        user_input, self._default_condition_name()
                    ),
                    errors=errors,
                )

            camera = user_input[CONF_CAMERA]
            await self.async_set_unique_id(camera)
            self._abort_if_unique_id_configured()

            self._pending_setup = dict(user_input)
            return await self.async_step_confirm_setup()
        return self.async_show_form(
            step_id="user",
            data_schema=_setup_schema(
                default_name=self._default_condition_name()
            ),
        )

    async def async_step_confirm_setup(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Require a second submit before creating the camera entry."""
        if self._pending_setup is None:
            return await self.async_step_user()
        camera = self._pending_setup[CONF_CAMERA]
        if user_input is not None:
            condition = _make_condition(self._pending_setup, camera)
            return self.async_create_entry(
                title=_camera_title(self.hass, camera),
                data={
                    CONF_CAMERA: camera,
                    CONF_RULES: [condition],
                    CONF_AUTO_BIND: self._pending_setup[CONF_AUTO_BIND],
                    CONF_RISK_ACKNOWLEDGED: self._pending_setup[
                        CONF_RISK_ACKNOWLEDGED
                    ],
                    CONF_DEFAULT_HOLD_SECONDS: self._pending_setup[
                        CONF_DEFAULT_HOLD_SECONDS
                    ],
                },
            )
        return self.async_show_form(
            step_id="confirm_setup",
            data_schema=vol.Schema({}),
            description_placeholders={
                "camera_name": _camera_title(self.hass, camera).removesuffix(
                    " · HKSV Plus"
                ),
                "condition_name": str(
                    self._pending_setup[CONF_RULE_NAME]
                ),
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the camera options flow."""
        return HKSVPlusOptionsFlow()


class HKSVPlusOptionsFlow(OptionsFlow):
    """Manage one camera and its recording conditions."""

    def __init__(self) -> None:
        self._selected_condition_id: str | None = None
        self._pending_conditions: list[dict[str, Any]] | None = None
        self._pending_condition_name: str | None = None

    def _default_condition_name(self) -> str:
        language = self.hass.config.language.lower()
        return (
            "預設錄影條件"
            if language.startswith("zh")
            else "Default condition"
        )

    def _settings(self) -> dict[str, Any]:
        current = dict(self.config_entry.data)
        current.update(self.config_entry.options)
        return current

    def _camera(self) -> str:
        return str(self._settings()[CONF_CAMERA])

    def _conditions(self) -> list[dict[str, Any]]:
        rules = self._settings().get(CONF_RULES, [])
        return [dict(rule) for rule in rules if isinstance(rule, dict)]

    def _result_data(
        self,
        settings: dict[str, Any],
        conditions: list[dict[str, Any]],
    ) -> dict[str, Any]:
        return {
            CONF_CAMERA: self._camera(),
            CONF_RULES: conditions,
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

    def _camera_name(self) -> str:
        camera = self._camera()
        state = self.hass.states.get(camera)
        return state.name if state is not None else camera

    async def _async_save_conditions(
        self, conditions: list[dict[str, Any]]
    ) -> ConfigFlowResult:
        settings = self._settings()
        return self.async_create_entry(
            data=self._result_data(settings, conditions)
        )

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show an immediately understandable camera summary."""
        settings = self._settings()
        manager = self.config_entry.runtime_data.manager
        if manager.binding_errors:
            connection_status = self._translated_status(
                "⚠️ 連接異常", "⚠️ Connection problem"
            )
        elif settings.get(CONF_AUTO_BIND, False):
            connection_status = self._translated_status(
                "✅ 已連接", "✅ Connected"
            )
        else:
            connection_status = self._translated_status(
                "— 未連接 / 請先設定",
                "— Not connected; set this up first",
            )
        return self.async_show_menu(
            step_id="init",
            menu_options=[
                "camera_settings",
                "add_condition",
                "edit_condition",
                "delete_condition",
                "test_signal",
            ],
            description_placeholders={
                "camera_name": self._camera_name(),
                "connection_status": connection_status,
                "condition_count": str(len(self._conditions())),
            },
        )

    def _translated_status(self, zh_hant: str, english: str) -> str:
        return (
            zh_hant
            if self.hass.config.language.lower().startswith("zh")
            else english
        )

    async def async_step_camera_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage Apple Home connection and signal duration."""
        settings = self._settings()
        if user_input is not None:
            if user_input[CONF_AUTO_BIND] and not user_input[
                CONF_RISK_ACKNOWLEDGED
            ]:
                return self.async_show_form(
                    step_id="camera_settings",
                    data_schema=_connection_schema(user_input),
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
                data=self._result_data(settings, self._conditions())
            )
        return self.async_show_form(
            step_id="camera_settings",
            data_schema=self.add_suggested_values_to_schema(
                _connection_schema(), settings
            ),
            description_placeholders={
                "camera_name": self._camera_name(),
            },
        )

    async def async_step_add_condition(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a recording condition."""
        if user_input is not None:
            errors = _condition_errors(user_input)
            if errors:
                return self.async_show_form(
                    step_id="add_condition",
                    data_schema=_condition_schema(
                        user_input, self._default_condition_name()
                    ),
                    errors=errors,
                )
            self._pending_condition_name = str(
                user_input[CONF_RULE_NAME]
            )
            self._pending_conditions = [
                *self._conditions(),
                _make_condition(user_input, self._camera()),
            ]
            return await self.async_step_confirm_condition()
        return self.async_show_form(
            step_id="add_condition",
            data_schema=_condition_schema(
                default_name=self._default_condition_name()
            ),
        )

    def _condition_picker_schema(self) -> vol.Schema:
        options = [
            {
                "value": condition[CONF_RULE_ID],
                "label": condition[CONF_RULE_NAME],
            }
            for condition in self._conditions()
        ]
        return vol.Schema(
            {
                vol.Required(SELECTED_CONDITION): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options)
                )
            }
        )

    async def async_step_edit_condition(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose a recording condition to edit."""
        if not self._conditions():
            return self.async_abort(reason="no_conditions")
        if user_input is not None:
            self._selected_condition_id = user_input[SELECTED_CONDITION]
            return await self.async_step_edit_condition_form()
        return self.async_show_form(
            step_id="edit_condition",
            data_schema=self._condition_picker_schema(),
        )

    async def async_step_edit_condition_form(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit the chosen recording condition."""
        conditions = self._conditions()
        selected = next(
            condition
            for condition in conditions
            if condition[CONF_RULE_ID] == self._selected_condition_id
        )
        if user_input is not None:
            errors = _condition_errors(user_input)
            if errors:
                return self.async_show_form(
                    step_id="edit_condition_form",
                    data_schema=_condition_schema(
                        user_input, self._default_condition_name()
                    ),
                    errors=errors,
                )
            updated = [
                _make_condition(
                    user_input,
                    self._camera(),
                    condition[CONF_RULE_ID],
                )
                if condition[CONF_RULE_ID] == self._selected_condition_id
                else condition
                for condition in conditions
            ]
            self._pending_condition_name = str(
                user_input[CONF_RULE_NAME]
            )
            self._pending_conditions = updated
            return await self.async_step_confirm_condition()
        return self.async_show_form(
            step_id="edit_condition_form",
            data_schema=self.add_suggested_values_to_schema(
                _condition_schema(
                    default_name=self._default_condition_name()
                ),
                selected,
            ),
        )

    async def async_step_confirm_condition(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Require a second submit before saving a recording condition."""
        if self._pending_conditions is None:
            return await self.async_step_init()
        if user_input is not None:
            return await self._async_save_conditions(
                self._pending_conditions
            )
        return self.async_show_form(
            step_id="confirm_condition",
            data_schema=vol.Schema({}),
            description_placeholders={
                "camera_name": self._camera_name(),
                "condition_name": self._pending_condition_name or "",
            },
        )

    async def async_step_delete_condition(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Delete one recording condition."""
        conditions = self._conditions()
        if not conditions:
            return self.async_abort(reason="no_conditions")
        if user_input is not None:
            selected = user_input[SELECTED_CONDITION]
            return await self._async_save_conditions(
                [
                    condition
                    for condition in conditions
                    if condition[CONF_RULE_ID] != selected
                ]
            )
        return self.async_show_form(
            step_id="delete_condition",
            data_schema=self._condition_picker_schema(),
        )

    async def async_step_test_signal(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Send one test signal after explicit confirmation."""
        if user_input is not None:
            await self.config_entry.runtime_data.manager.async_trigger(
                source="manual_test"
            )
            return self.async_create_entry(
                data=self._result_data(
                    self._settings(), self._conditions()
                )
            )
        return self.async_show_form(
            step_id="test_signal",
            data_schema=vol.Schema({}),
            description_placeholders={
                "camera_name": self._camera_name(),
            },
        )

