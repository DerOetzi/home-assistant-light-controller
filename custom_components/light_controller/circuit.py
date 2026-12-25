"""One light circuit: its mode, its targets, motion control and override lock."""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    HomeAssistant,
    callback,
)
from homeassistant.helpers.event import (
    async_call_later,
    async_track_point_in_utc_time,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.util import dt as dt_util

from .const import (
    COLOR_CYCLE_STEP_DEG,
    COMMAND_GRACE_S,
    CONF_ACTION_NIGHT,
    CONF_ACTION_OFF,
    CONF_ACTION_ON,
    CONF_ACTION_TOGGLE,
    CONF_ACTION_UNLOCK,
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
    CONF_LUX_SENSOR,
    CONF_LUX_THRESHOLD,
    CONF_MODES,
    CONF_MOTION_SENSORS,
    CONF_MOTION_TIMEOUT_S,
    CONF_NAME,
    CONF_NO_LOCK,
    CONF_OFF_WITH,
    CONF_ON_WITH,
    CONF_ROLE,
    CONF_SWITCHES,
    CONF_TARGETS,
    CONF_TRANSITION_S,
    CONF_UNLOCK_DELAY_S,
    DEFAULT_COLOR_CYCLE_INTERVAL_S,
    DEFAULT_EXCLUSIVE_DELAY_S,
    DEFAULT_LUX_THRESHOLD,
    DEFAULT_MOTION_TIMEOUT_S,
    DEFAULT_NIGHT_BRIGHTNESS,
    DEFAULT_ON_BRIGHTNESS,
    DEFAULT_TRANSITION_S,
    MODES_BY_SET,
    Mode,
    ModeSet,
    Role,
    Source,
)

if TYPE_CHECKING:
    from .hub import LightControllerHub

_LOGGER = logging.getLogger(__name__)

_INVALID_STATES = (STATE_UNAVAILABLE, STATE_UNKNOWN)


@dataclass(frozen=True, slots=True)
class Profile:
    """How the light targets look in one mode."""

    brightness_pct: int
    color_temp_kelvin: int | None = None
    hue: float | None = None
    saturation: float | None = None

    def light_data(self) -> dict[str, Any]:
        data: dict[str, Any] = {"brightness_pct": self.brightness_pct}
        if self.hue is not None:
            data["hs_color"] = [self.hue, self.saturation or 100]
        elif self.color_temp_kelvin is not None:
            data["color_temp_kelvin"] = self.color_temp_kelvin
        return data


def _profile(data: Mapping[str, Any], prefix: str, default: int) -> Profile:
    """Read one mode's look; keys are <prefix>_brightness, _hue and so on."""
    return Profile(
        brightness_pct=int(data.get(f"{prefix}_brightness", default)),
        color_temp_kelvin=data.get(f"{prefix}_color_temp_kelvin"),
        hue=data.get(f"{prefix}_hue"),
        saturation=data.get(f"{prefix}_saturation"),
    )


@dataclass(frozen=True, slots=True)
class SwitchBinding:
    """What the event types of one wall switch do to this circuit."""

    event_entity: str
    on: frozenset[str]
    night: frozenset[str]
    off: frozenset[str]
    toggle: frozenset[str]
    unlock: frozenset[str]
    no_lock: frozenset[str]
    unlock_delay_s: float

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> SwitchBinding:
        def types(key: str) -> frozenset[str]:
            return frozenset(data.get(key) or ())

        return cls(
            event_entity=data[CONF_EVENT_ENTITY],
            on=types(CONF_ACTION_ON),
            night=types(CONF_ACTION_NIGHT),
            off=types(CONF_ACTION_OFF),
            toggle=types(CONF_ACTION_TOGGLE),
            unlock=types(CONF_ACTION_UNLOCK),
            no_lock=types(CONF_NO_LOCK),
            unlock_delay_s=float(data.get(CONF_UNLOCK_DELAY_S) or 0),
        )


@dataclass(frozen=True, slots=True)
class CircuitConfig:
    name: str
    area: str | None
    role: Role
    modes: tuple[Mode, ...]
    targets: tuple[str, ...]
    transition_s: float
    on: Profile
    night: Profile
    color_cycle: bool
    color_cycle_interval_s: float
    exclusive_with: tuple[str, ...]
    exclusive_delay_s: float
    off_with: tuple[str, ...]
    on_with: tuple[str, ...]
    motion_sensors: tuple[str, ...]
    lux_sensor: str | None
    lux_threshold: float
    dark_lights: tuple[str, ...]
    motion_timeout_s: float
    lock_enabled: bool
    lock_min: float | None
    hold_entity: str | None
    switches: tuple[SwitchBinding, ...]

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> CircuitConfig:
        return cls(
            name=data[CONF_NAME],
            area=data.get(CONF_AREA),
            role=Role(data.get(CONF_ROLE, Role.MAIN)),
            modes=MODES_BY_SET[ModeSet(data.get(CONF_MODES, ModeSet.ON_OFF))],
            targets=tuple(data.get(CONF_TARGETS, ())),
            transition_s=float(data.get(CONF_TRANSITION_S, DEFAULT_TRANSITION_S)),
            on=_profile(data, "on", DEFAULT_ON_BRIGHTNESS),
            night=_profile(data, "night", DEFAULT_NIGHT_BRIGHTNESS),
            color_cycle=bool(data.get(CONF_COLOR_CYCLE, False)),
            color_cycle_interval_s=float(
                data.get(CONF_COLOR_CYCLE_INTERVAL_S, DEFAULT_COLOR_CYCLE_INTERVAL_S)
            ),
            exclusive_with=tuple(data.get(CONF_EXCLUSIVE_WITH, ())),
            exclusive_delay_s=float(
                data.get(CONF_EXCLUSIVE_DELAY_S, DEFAULT_EXCLUSIVE_DELAY_S)
            ),
            off_with=tuple(data.get(CONF_OFF_WITH, ())),
            on_with=tuple(data.get(CONF_ON_WITH, ())),
            motion_sensors=tuple(data.get(CONF_MOTION_SENSORS, ())),
            lux_sensor=data.get(CONF_LUX_SENSOR),
            lux_threshold=float(data.get(CONF_LUX_THRESHOLD, DEFAULT_LUX_THRESHOLD)),
            dark_lights=tuple(data.get(CONF_DARK_LIGHTS, ())),
            motion_timeout_s=float(
                data.get(CONF_MOTION_TIMEOUT_S, DEFAULT_MOTION_TIMEOUT_S)
            ),
            lock_enabled=bool(data.get(CONF_LOCK_ENABLED, True)),
            lock_min=data.get(CONF_CIRCUIT_LOCK_MIN),
            hold_entity=data.get(CONF_HOLD_ENTITY),
            switches=tuple(
                SwitchBinding.from_data(b) for b in data.get(CONF_SWITCHES) or ()
            ),
        )

    @property
    def has_motion(self) -> bool:
        return bool(self.motion_sensors)

    @property
    def lockable(self) -> bool:
        return self.has_motion and self.lock_enabled

    @property
    def light_targets(self) -> tuple[str, ...]:
        return tuple(t for t in self.targets if t.startswith("light."))

    @property
    def other_targets(self) -> tuple[str, ...]:
        return tuple(t for t in self.targets if not t.startswith("light."))


class Circuit:
    """State machine of one circuit. Entities only read and command it."""

    def __init__(
        self,
        hass: HomeAssistant,
        hub: LightControllerHub,
        circuit_id: str,
        config: CircuitConfig,
    ) -> None:
        self.hass = hass
        self.hub = hub
        self.circuit_id = circuit_id
        self.config = config
        self.mode: Mode = Mode.OFF
        self.source: Source = Source.RESTORED
        self.source_entity: str | None = None
        self.locked_until: datetime | None = None
        # While the hold entity is on: light on, motion and lock timers ignored.
        self.held = False
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[CALLBACK_TYPE] = []
        self._unlock_timer: CALLBACK_TYPE | None = None
        self._delayed_unlock: CALLBACK_TYPE | None = None
        self._off_timer: CALLBACK_TYPE | None = None
        self._exclusive_timer: CALLBACK_TYPE | None = None
        self._cycle_unsub: CALLBACK_TYPE | None = None
        self._cycle_step = 0
        self._last_command: datetime | None = None

    # --- Lifecycle -------------------------------------------------------------

    @property
    def name(self) -> str:
        return self.config.name

    @callback
    def async_start(self) -> None:
        cfg = self.config
        if cfg.targets:
            self._unsubs.append(
                async_track_state_change_event(
                    self.hass, list(cfg.targets), self._on_target_change
                )
            )
        if cfg.motion_sensors:
            self._unsubs.append(
                async_track_state_change_event(
                    self.hass, list(cfg.motion_sensors), self._on_motion_change
                )
            )
        if cfg.lux_sensor:
            self._unsubs.append(
                async_track_state_change_event(
                    self.hass, [cfg.lux_sensor], self._on_lux_change
                )
            )
        if cfg.switches:
            self._unsubs.append(
                async_track_state_change_event(
                    self.hass,
                    [b.event_entity for b in cfg.switches],
                    self._on_switch_event,
                )
            )
        if cfg.hold_entity:
            self._unsubs.append(
                async_track_state_change_event(
                    self.hass, [cfg.hold_entity], self._on_hold_change
                )
            )
            if self._state(cfg.hold_entity) == STATE_ON:
                self.held = True
                self._cancel_off_timer()
                if not self.is_on:
                    self.hass.async_create_task(self._async_hold_on())
        # A lamp already lit when the circuit starts (new circuit, or switched
        # during a restart) sends no change event: take it over here.
        if not self.is_on and any(self._state(t) == STATE_ON for t in cfg.targets):
            self._take_external(self.normalize(Mode.ON))
            # A decoration left running keeps changing colour, as after a restart.
            if self.mode is Mode.ON and cfg.color_cycle:
                self._start_cycle()

    @callback
    def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        self._cancel_off_timer()
        self._cancel_unlock_timer()
        self._cancel_delayed_unlock()
        self._cancel_cycle()
        self._cancel_exclusive_timer()

    @callback
    def _cancel_exclusive_timer(self) -> None:
        if self._exclusive_timer:
            self._exclusive_timer()
            self._exclusive_timer = None

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        self._listeners.append(listener)

        @callback
        def remove() -> None:
            self._listeners.remove(listener)

        return remove

    @callback
    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    @callback
    def async_restore(
        self, mode: str | None, source: str | None, locked_until: str | None
    ) -> None:
        """Take over the state from before a restart; never switches lights."""
        if mode in {m.value for m in self.config.modes}:
            self.mode = Mode(mode)
        if source in {s.value for s in Source}:
            self.source = Source(source)
        until = dt_util.parse_datetime(locked_until) if locked_until else None
        if until is not None and self.config.lockable and until > dt_util.utcnow():
            self._set_lock(until)
        if self.mode is Mode.ON and self.config.color_cycle:
            self._start_cycle()
        self._notify()

    # --- Derived state ---------------------------------------------------------

    @property
    def is_on(self) -> bool:
        return self.mode is not Mode.OFF

    @property
    def locked(self) -> bool:
        return self.held or self.locked_until is not None

    @property
    def motion(self) -> bool:
        return any(
            self._state(entity_id) == STATE_ON
            for entity_id in self.config.motion_sensors
        )

    @property
    def dark(self) -> bool:
        cfg = self.config
        if any(
            self._state(entity_id) == STATE_ON
            for entity_id in (*cfg.targets, *cfg.dark_lights)
        ):
            return True
        if not cfg.lux_sensor:
            return True
        state = self.hass.states.get(cfg.lux_sensor)
        if state is None or state.state in _INVALID_STATES:
            return True
        try:
            return float(state.state) <= cfg.lux_threshold
        except ValueError:
            return True

    @property
    def profile(self) -> Profile | None:
        if self.mode is Mode.ON:
            return self.config.on
        if self.mode is Mode.NIGHT:
            return self.config.night
        return None

    def _state(self, entity_id: str) -> str | None:
        state = self.hass.states.get(entity_id)
        return state.state if state else None

    def normalize(self, mode: Mode) -> Mode:
        """Map a mode the circuit lacks to its nearest: On <-> Night."""
        if mode in self.config.modes:
            return mode
        if mode is Mode.ON and Mode.NIGHT in self.config.modes:
            return Mode.NIGHT
        if mode is Mode.NIGHT and Mode.ON in self.config.modes:
            return Mode.ON
        return Mode.OFF

    def _motion_mode(self) -> Mode:
        wanted = Mode.NIGHT if self.hub.night_active else Mode.ON
        return self.normalize(wanted)

    # --- Commands ----------------------------------------------------------------

    async def async_set_mode(
        self,
        mode: Mode,
        *,
        source: Source = Source.MANUAL,
        lock: bool = True,
        cascade: bool = True,
        source_entity: str | None = None,
    ) -> None:
        """Switch the circuit. Setting the same mode again repeats the command.

        A manual switch with lock=False releases an existing lock instead:
        the light is set, motion control takes over again.
        """
        mode = self.normalize(mode)
        manual = source in (Source.MANUAL, Source.SWITCH)
        if manual:
            self._cancel_off_timer()
            if lock and self.config.lockable:
                self._set_lock(dt_util.utcnow() + timedelta(minutes=self._lock_min()))
            elif not lock:
                self._clear_lock()
        self.mode = mode
        self.source = source
        self.source_entity = source_entity
        await self._async_apply()
        if mode is not Mode.OFF:
            self._schedule_exclusive()
        if cascade and manual:
            coupled = self.config.off_with if mode is Mode.OFF else self.config.on_with
            for other in self.hub.circuits_by_id(coupled):
                await other.async_set_mode(
                    mode,
                    source=source,
                    lock=lock,
                    cascade=False,
                    source_entity=source_entity,
                )
        self._notify()

    async def async_unlock(self) -> None:
        """Release the lock; motion decides again, no motion means off.

        A hold outlasts it: only the hold entity going off ends a hold.
        """
        self._cancel_delayed_unlock()
        if not self.locked:
            return
        self._clear_lock()
        if self.held:
            self._notify()
            return
        await self._async_motion_decides()
        self._notify()

    async def async_lock(self) -> None:
        if self.config.lockable:
            self._set_lock(dt_util.utcnow() + timedelta(minutes=self._lock_min()))
            self._cancel_off_timer()
            self._notify()

    def _lock_min(self) -> float:
        if self.config.lock_min is not None:
            return float(self.config.lock_min)
        return self.hub.lock_min

    @callback
    def _clear_lock(self) -> None:
        self._cancel_unlock_timer()
        self._cancel_delayed_unlock()
        self.locked_until = None

    @callback
    def _set_lock(self, until: datetime) -> None:
        self._cancel_unlock_timer()
        self._cancel_delayed_unlock()
        self.locked_until = until

        async def expire(_now: datetime) -> None:
            self._unlock_timer = None
            await self.async_unlock()

        self._unlock_timer = async_track_point_in_utc_time(self.hass, expire, until)

    async def _async_apply(self) -> None:
        cfg = self.config
        self._cancel_cycle()
        self._last_command = dt_util.utcnow()
        profile = self.profile
        if profile is None:
            if cfg.light_targets:
                await self._call(
                    "light",
                    "turn_off",
                    cfg.light_targets,
                    {"transition": cfg.transition_s},
                )
            if cfg.other_targets:
                await self._call("homeassistant", "turn_off", cfg.other_targets, {})
            return
        if cfg.light_targets:
            await self._call(
                "light",
                "turn_on",
                cfg.light_targets,
                {**profile.light_data(), "transition": cfg.transition_s},
            )
        if cfg.other_targets:
            await self._call("homeassistant", "turn_on", cfg.other_targets, {})
        if self.mode is Mode.ON and cfg.color_cycle:
            self._start_cycle()

    async def _call(
        self,
        domain: str,
        service: str,
        entity_ids: tuple[str, ...],
        data: dict[str, Any],
    ) -> None:
        await self.hass.services.async_call(
            domain,
            service,
            {**data, "entity_id": list(entity_ids)},
            blocking=False,
        )

    # --- Colour cycle ------------------------------------------------------------

    @callback
    def _start_cycle(self) -> None:
        self._cancel_cycle()
        if not self.config.light_targets:
            return
        self._cycle_step = 0

        async def tick(_now: datetime) -> None:
            self._cycle_step += 1
            hue = (self._cycle_step * COLOR_CYCLE_STEP_DEG) % 360
            self._last_command = dt_util.utcnow()
            await self._call(
                "light",
                "turn_on",
                self.config.light_targets,
                {
                    "brightness_pct": self.config.on.brightness_pct,
                    "hs_color": [hue, self.config.on.saturation or 100],
                    "transition": 0.1,
                },
            )

        self._cycle_unsub = async_track_time_interval(
            self.hass, tick, timedelta(seconds=self.config.color_cycle_interval_s)
        )

    @callback
    def _cancel_cycle(self) -> None:
        if self._cycle_unsub:
            self._cycle_unsub()
            self._cycle_unsub = None

    # --- Exclusive partners ------------------------------------------------------

    @callback
    def _schedule_exclusive(self) -> None:
        partners = self.hub.circuits_by_id(self.config.exclusive_with)
        if not partners:
            return
        self._cancel_exclusive_timer()
        # Partners switched on at the same moment (e.g. a voice command for the
        # whole room) would switch each other off: the last one switched on wins.
        for partner in partners:
            if self.circuit_id in partner.config.exclusive_with:
                partner._cancel_exclusive_timer()

        async def switch_off(_now: datetime) -> None:
            self._exclusive_timer = None
            if not self.is_on:
                return
            for partner in partners:
                if partner.is_on:
                    await partner.async_set_mode(
                        Mode.OFF, source=Source.COUPLED, lock=False, cascade=False
                    )

        self._exclusive_timer = async_call_later(
            self.hass, self.config.exclusive_delay_s, switch_off
        )

    # --- Motion ------------------------------------------------------------------

    async def _async_motion_decides(self) -> None:
        """After a lock ends: keep the light while someone is there, else off."""
        if self.motion and self.dark:
            await self._async_motion_on()
        elif self.is_on:
            await self.async_set_mode(Mode.OFF, source=Source.MOTION)

    async def _async_motion_on(self) -> None:
        self._cancel_off_timer()
        wanted = self._motion_mode()
        if self.mode is not wanted:
            await self.async_set_mode(wanted, source=Source.MOTION)
        elif self.source is not Source.MOTION:
            self.source = Source.MOTION
            self._notify()

    @callback
    def _on_motion_change(self, event: Event[EventStateChangedData]) -> None:
        if not self.config.has_motion or self.locked:
            self._notify()
            return
        if self.motion:
            if self.dark:
                self.hass.async_create_task(self._async_motion_on())
            self._notify()
            return
        old = event.data["old_state"]
        if old is not None and old.state == STATE_ON and self.is_on:
            self._start_off_timer()
        self._notify()

    @callback
    def _on_lux_change(self, event: Event[EventStateChangedData]) -> None:
        if self.locked or self.is_on or not self.motion:
            return
        if self.dark:
            self.hass.async_create_task(self._async_motion_on())

    async def async_night_changed(self) -> None:
        """Night mode began or ended while motion keeps the light on."""
        if (
            self.config.has_motion
            and not self.locked
            and self.source is Source.MOTION
            and self.is_on
            and self.motion
        ):
            await self._async_motion_on()

    @callback
    def _start_off_timer(self) -> None:
        self._cancel_off_timer()

        async def switch_off(_now: datetime) -> None:
            self._off_timer = None
            if self.locked or self.motion or not self.is_on:
                return
            await self.async_set_mode(Mode.OFF, source=Source.MOTION)

        self._off_timer = async_call_later(
            self.hass, self.config.motion_timeout_s, switch_off
        )

    @callback
    def _cancel_off_timer(self) -> None:
        if self._off_timer:
            self._off_timer()
            self._off_timer = None

    @callback
    def _cancel_delayed_unlock(self) -> None:
        if self._delayed_unlock:
            self._delayed_unlock()
            self._delayed_unlock = None

    @callback
    def _cancel_unlock_timer(self) -> None:
        if self._unlock_timer:
            self._unlock_timer()
            self._unlock_timer = None

    # --- Hold ----------------------------------------------------------------------

    @callback
    def _on_hold_change(self, event: Event[EventStateChangedData]) -> None:
        new = event.data["new_state"]
        # Unavailable or unknown is no decision: keep what holds now.
        if new is None or new.state in _INVALID_STATES:
            return
        held = new.state == STATE_ON
        if held == self.held:
            return
        self.held = held
        if held:
            self._cancel_off_timer()
            self.hass.async_create_task(self._async_hold_on())
        else:
            self.hass.async_create_task(self._async_hold_off())

    async def _async_hold_on(self) -> None:
        """Full light regardless of brightness and night mode."""
        await self.async_set_mode(Mode.ON, source=Source.HOLD)

    async def _async_hold_off(self) -> None:
        """A manual lock still running stays; else motion decides."""
        if self.locked_until is None:
            await self._async_motion_decides()
        self._notify()

    # --- Wall switches -----------------------------------------------------------

    @callback
    def _on_switch_event(self, event: Event[EventStateChangedData]) -> None:
        old = event.data["old_state"]
        new = event.data["new_state"]
        # An entity coming back from unavailable restores its last event: not
        # a press. "unknown" before is fine: a switch never pressed since start.
        if old is None or new is None or old.state == STATE_UNAVAILABLE:
            return
        if new.state in _INVALID_STATES:
            return
        event_type = new.attributes.get("event_type")
        for binding in self.config.switches:
            if binding.event_entity == new.entity_id and event_type:
                self.hass.async_create_task(self._async_press(binding, event_type))

    async def _async_press(self, binding: SwitchBinding, event_type: str) -> None:
        mode: Mode | None = None
        if event_type in binding.on:
            mode = Mode.ON
        elif event_type in binding.night:
            mode = Mode.NIGHT
        elif event_type in binding.off:
            mode = Mode.OFF
        elif event_type in binding.toggle:
            mode = Mode.OFF if self.is_on else Mode.ON
        if mode is not None:
            await self.async_set_mode(
                mode,
                source=Source.SWITCH,
                lock=event_type not in binding.no_lock,
                source_entity=binding.event_entity,
            )
        if event_type in binding.unlock:
            self._unlock_later(binding.unlock_delay_s)

    @callback
    def _unlock_later(self, delay_s: float) -> None:
        self._cancel_delayed_unlock()
        if delay_s <= 0:
            self.hass.async_create_task(self.async_unlock())
            return

        async def unlock(_now: datetime) -> None:
            self._delayed_unlock = None
            await self.async_unlock()

        self._delayed_unlock = async_call_later(self.hass, delay_s, unlock)

    # --- Targets switched from elsewhere -----------------------------------------

    @callback
    def _on_target_change(self, event: Event[EventStateChangedData]) -> None:
        new = event.data["new_state"]
        if new is None or new.state in _INVALID_STATES:
            return
        if (
            self._last_command is not None
            and dt_util.utcnow() - self._last_command
            < timedelta(seconds=COMMAND_GRACE_S)
        ):
            return
        states = [self._state(t) for t in self.config.targets]
        valid = [s for s in states if s not in (None, *_INVALID_STATES)]
        if self.is_on and valid and all(s != STATE_ON for s in valid):
            self._take_external(Mode.OFF)
        elif not self.is_on and new.state == STATE_ON:
            self._take_external(self.normalize(Mode.ON))

    @callback
    def _take_external(self, mode: Mode) -> None:
        """Follow a lamp switched elsewhere (Zigbee frontend, app) without commanding."""
        self._cancel_cycle()
        self.mode = mode
        self.source = Source.EXTERNAL
        self.source_entity = None
        self._notify()
