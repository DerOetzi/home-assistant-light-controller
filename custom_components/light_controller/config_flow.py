"""Config flow: the hub once, then one subentry per light circuit."""

from __future__ import annotations

from typing import Any

import probatio as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_AREA,
    CONF_CIRCUIT_LOCK_MIN,
    CONF_COLOR_CYCLE,
    CONF_COLOR_CYCLE_INTERVAL_S,
    CONF_DARK_LIGHTS,
    CONF_EVENT_ENTITY,
    CONF_EXCLUSIVE_DELAY_S,
    CONF_EXCLUSIVE_WITH,
    CONF_HOLD_ENTITY,
    CONF_LOCK_ENABLED,
    CONF_LOCK_MIN,
    CONF_LUX_SENSOR,
    CONF_LUX_THRESHOLD,
    CONF_MODES,
    CONF_MOTION_SENSORS,
    CONF_MOTION_TIMEOUT_S,
    CONF_NAME,
    CONF_NIGHT_BRIGHTNESS,
    CONF_NIGHT_COLOR_TEMP,
    CONF_NIGHT_HUE,
    CONF_NIGHT_MODE_ENTITY,
    CONF_NIGHT_SATURATION,
    CONF_NO_LOCK,
    CONF_OFF_WITH,
    CONF_ON_BRIGHTNESS,
    CONF_ON_COLOR_TEMP,
    CONF_ON_HUE,
    CONF_ON_SATURATION,
    CONF_ON_WITH,
    CONF_PRESENCE_ENTITY,
    CONF_PRESENCE_UNLOCK_MIN,
    CONF_ROLE,
    CONF_SWITCHES,
    CONF_TARGETS,
    CONF_TRANSITION_S,
    CONF_UNLOCK_DELAY_S,
    DEFAULT_COLOR_CYCLE_INTERVAL_S,
    DEFAULT_EXCLUSIVE_DELAY_S,
    DEFAULT_LOCK_MIN,
    DEFAULT_LUX_THRESHOLD,
    DEFAULT_MOTION_TIMEOUT_S,
    DEFAULT_NIGHT_BRIGHTNESS,
    DEFAULT_ON_BRIGHTNESS,
    DEFAULT_PRESENCE_UNLOCK_MIN,
    DEFAULT_TRANSITION_S,
    DOMAIN,
    HUB_MINOR_VERSION,
    HUB_TITLE,
    HUB_VERSION,
    MODES_BY_SET,
    SUBENTRY_TYPE_CIRCUIT,
    SWITCH_ACTIONS,
    Mode,
    ModeSet,
    Role,
)

_BOOLEAN_DOMAINS = ["binary_sensor", "input_boolean", "switch"]


def _optional(name: str, defaults: dict[str, Any]) -> vol.Optional:
    """An optional field that can be cleared again: suggested, not defaulted."""
    if defaults.get(name) not in (None, [], ""):
        return vol.Optional(name, description={"suggested_value": defaults[name]})
    return vol.Optional(name)


def _required(name: str, defaults: dict[str, Any], fallback: Any) -> vol.Required:
    return vol.Required(name, default=defaults.get(name, fallback))


def _number(
    minimum: float, maximum: float, step: float = 1, unit: str | None = None
) -> selector.NumberSelector:
    config = selector.NumberSelectorConfig(
        min=minimum, max=maximum, step=step, mode=selector.NumberSelectorMode.BOX
    )
    if unit is not None:
        config["unit_of_measurement"] = unit
    return selector.NumberSelector(config)


def _entities(
    domains: list[str], *, multiple: bool = False, device_class: str | None = None
) -> selector.EntitySelector:
    config = selector.EntitySelectorConfig(domain=domains, multiple=multiple)
    if device_class is not None:
        config["device_class"] = device_class
    return selector.EntitySelector(config)


def _enum(options: list[str], key: str) -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=options,
            mode=selector.SelectSelectorMode.DROPDOWN,
            translation_key=key,
        )
    )


def _merge(
    data: dict[str, Any], schema: vol.Schema, user_input: dict[str, Any]
) -> None:
    """Take a step's input; a cleared optional field drops its old value."""
    for key in schema.schema:
        data.pop(str(key), None)
    data.update(user_input)


def hub_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            _optional(CONF_NIGHT_MODE_ENTITY, defaults): _entities(_BOOLEAN_DOMAINS),
            _optional(CONF_PRESENCE_ENTITY, defaults): _entities(_BOOLEAN_DOMAINS),
            _required(
                CONF_PRESENCE_UNLOCK_MIN, defaults, DEFAULT_PRESENCE_UNLOCK_MIN
            ): _number(0, 120, unit="min"),
            _required(CONF_LOCK_MIN, defaults, DEFAULT_LOCK_MIN): _number(
                1, 720, unit="min"
            ),
        }
    )


class LightControllerConfigFlow(ConfigFlow, domain=DOMAIN):
    """The hub: house-wide settings, once per installation."""

    VERSION = HUB_VERSION
    MINOR_VERSION = HUB_MINOR_VERSION

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        return {SUBENTRY_TYPE_CIRCUIT: CircuitSubentryFlow}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            return self.async_create_entry(title=HUB_TITLE, data=user_input)
        return self.async_show_form(step_id="user", data_schema=hub_schema({}))

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            return self.async_update_and_abort(entry, data=user_input)
        return self.async_show_form(
            step_id="reconfigure", data_schema=hub_schema(dict(entry.data))
        )


class CircuitSubentryFlow(ConfigSubentryFlow):
    """One light circuit: targets, look per mode, coupling, motion."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._reconfiguring = False
        self._pending_switches: list[str] = []
        self._bindings: list[dict[str, Any]] = []

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        return await self.async_step_circuit(user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        self._reconfiguring = True
        self._data = dict(self._get_reconfigure_subentry().data)
        return await self.async_step_circuit()

    # --- Steps -----------------------------------------------------------------

    async def async_step_circuit(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        d = self._data
        schema = vol.Schema(
            {
                _required(CONF_NAME, d, ""): selector.TextSelector(),
                _optional(CONF_AREA, d): selector.AreaSelector(),
                _required(CONF_ROLE, d, Role.MAIN.value): _enum(
                    [r.value for r in Role], CONF_ROLE
                ),
                _required(CONF_MODES, d, ModeSet.ON_OFF.value): _enum(
                    [m.value for m in ModeSet], CONF_MODES
                ),
                _required(CONF_TARGETS, d, []): _entities(
                    ["light", "switch"], multiple=True
                ),
                _required(CONF_TRANSITION_S, d, DEFAULT_TRANSITION_S): _number(
                    0, 10, 0.1, "s"
                ),
            }
        )
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input.get(CONF_TARGETS):
                errors[CONF_TARGETS] = "no_targets"
            else:
                _merge(d, schema, user_input)
                return await self.async_step_profile()
        return self.async_show_form(
            step_id="circuit", data_schema=schema, errors=errors
        )

    async def async_step_profile(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        d = self._data
        modes = MODES_BY_SET[ModeSet(d[CONF_MODES])]
        fields: dict[Any, Any] = {}
        if Mode.ON in modes:
            fields |= {
                _required(CONF_ON_BRIGHTNESS, d, DEFAULT_ON_BRIGHTNESS): _number(
                    1, 100, unit="%"
                ),
                _optional(CONF_ON_COLOR_TEMP, d): _number(2000, 6500, 50, "K"),
                _optional(CONF_ON_HUE, d): _number(0, 360, unit="°"),
                _optional(CONF_ON_SATURATION, d): _number(0, 100, unit="%"),
                _required(CONF_COLOR_CYCLE, d, False): selector.BooleanSelector(),
                _required(
                    CONF_COLOR_CYCLE_INTERVAL_S, d, DEFAULT_COLOR_CYCLE_INTERVAL_S
                ): _number(5, 3600, unit="s"),
            }
        if Mode.NIGHT in modes:
            fields |= {
                _required(CONF_NIGHT_BRIGHTNESS, d, DEFAULT_NIGHT_BRIGHTNESS): _number(
                    1, 100, unit="%"
                ),
                _optional(CONF_NIGHT_COLOR_TEMP, d): _number(2000, 6500, 50, "K"),
                _optional(CONF_NIGHT_HUE, d): _number(0, 360, unit="°"),
                _optional(CONF_NIGHT_SATURATION, d): _number(0, 100, unit="%"),
            }
        schema = vol.Schema(fields)
        if user_input is not None:
            _merge(d, schema, user_input)
            return await self.async_step_coupling()
        return self.async_show_form(step_id="profile", data_schema=schema)

    async def async_step_coupling(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        others = self._other_circuits()
        if not others:
            return await self.async_step_motion()
        d = self._data
        circuits = selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=[
                    selector.SelectOptionDict(value=sid, label=title)
                    for sid, title in others
                ],
                multiple=True,
                mode=selector.SelectSelectorMode.DROPDOWN,
            )
        )
        schema = vol.Schema(
            {
                _optional(CONF_EXCLUSIVE_WITH, d): circuits,
                _required(
                    CONF_EXCLUSIVE_DELAY_S, d, DEFAULT_EXCLUSIVE_DELAY_S
                ): _number(0, 30, 0.5, "s"),
                _optional(CONF_ON_WITH, d): circuits,
                _optional(CONF_OFF_WITH, d): circuits,
            }
        )
        if user_input is not None:
            _merge(d, schema, user_input)
            return await self.async_step_motion()
        return self.async_show_form(step_id="coupling", data_schema=schema)

    async def async_step_motion(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        d = self._data
        schema = vol.Schema(
            {
                _optional(CONF_MOTION_SENSORS, d): _entities(
                    ["binary_sensor"], multiple=True
                ),
                _optional(CONF_LUX_SENSOR, d): _entities(
                    ["sensor"], device_class="illuminance"
                ),
                _required(CONF_LUX_THRESHOLD, d, DEFAULT_LUX_THRESHOLD): _number(
                    0, 10000, unit="lx"
                ),
                _optional(CONF_DARK_LIGHTS, d): _entities(["light"], multiple=True),
                _required(CONF_MOTION_TIMEOUT_S, d, DEFAULT_MOTION_TIMEOUT_S): _number(
                    0, 7200, unit="s"
                ),
                _required(CONF_LOCK_ENABLED, d, True): selector.BooleanSelector(),
                _optional(CONF_CIRCUIT_LOCK_MIN, d): _number(1, 720, unit="min"),
                _optional(CONF_HOLD_ENTITY, d): _entities(_BOOLEAN_DOMAINS),
            }
        )
        if user_input is not None:
            _merge(d, schema, user_input)
            return await self.async_step_switches()
        return self.async_show_form(step_id="motion", data_schema=schema)

    async def async_step_switches(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Pick the wall switches; each gets its own step for its event types."""
        current = [b[CONF_EVENT_ENTITY] for b in self._data.get(CONF_SWITCHES) or []]
        defaults = {CONF_SWITCHES: current}
        schema = vol.Schema(
            {_optional(CONF_SWITCHES, defaults): _entities(["event"], multiple=True)}
        )
        if user_input is not None:
            self._pending_switches = list(user_input.get(CONF_SWITCHES) or [])
            self._bindings = []
            return await self.async_step_switch()
        return self.async_show_form(step_id="switches", data_schema=schema)

    async def async_step_switch(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        if not self._pending_switches:
            self._data[CONF_SWITCHES] = self._bindings
            return self._finish()
        entity_id = self._pending_switches[0]
        if user_input is not None:
            self._bindings.append({CONF_EVENT_ENTITY: entity_id, **user_input})
            self._pending_switches.pop(0)
            return await self.async_step_switch()
        previous: dict[str, Any] = next(
            (
                b
                for b in self._data.get(CONF_SWITCHES) or []
                if b[CONF_EVENT_ENTITY] == entity_id
            ),
            {},
        )
        state = self.hass.states.get(entity_id)
        options = sorted(
            set((state.attributes.get("event_types") or []) if state else [])
            | {
                t
                for key in (*SWITCH_ACTIONS, CONF_NO_LOCK)
                for t in previous.get(key, [])
            }
        )
        event_types = selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=options,
                multiple=True,
                custom_value=True,
                mode=selector.SelectSelectorMode.DROPDOWN,
            )
        )
        fields: dict[Any, Any] = {
            _optional(key, previous): event_types
            for key in (*SWITCH_ACTIONS, CONF_NO_LOCK)
        }
        fields[_optional(CONF_UNLOCK_DELAY_S, previous)] = _number(0, 600, unit="s")
        name = state.name if state else entity_id
        return self.async_show_form(
            step_id="switch",
            data_schema=vol.Schema(fields),
            description_placeholders={"switch": name},
        )

    # --- Helpers ---------------------------------------------------------------

    def _other_circuits(self) -> list[tuple[str, str]]:
        own = (
            self._get_reconfigure_subentry().subentry_id
            if self._reconfiguring
            else None
        )
        return [
            (sid, sub.title)
            for sid, sub in self._get_entry().subentries.items()
            if sub.subentry_type == SUBENTRY_TYPE_CIRCUIT and sid != own
        ]

    def _finish(self) -> SubentryFlowResult:
        title = self._data[CONF_NAME]
        if self._reconfiguring:
            return self.async_update_and_abort(
                self._get_entry(),
                self._get_reconfigure_subentry(),
                data=self._data,
                title=title,
            )
        return self.async_create_entry(title=title, data=self._data)
