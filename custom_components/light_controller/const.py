"""Constants of the light controller."""

from __future__ import annotations

from enum import StrEnum

DOMAIN = "light_controller"
HUB_TITLE = "Light Controller"
HUB_VERSION = 1
HUB_MINOR_VERSION = 1

SUBENTRY_TYPE_CIRCUIT = "circuit"

# --- Hub ---------------------------------------------------------------------
CONF_NIGHT_MODE_ENTITY = "night_mode_entity"
CONF_PRESENCE_ENTITY = "presence_entity"
CONF_PRESENCE_UNLOCK_MIN = "presence_unlock_min"
CONF_LOCK_MIN = "lock_min"

DEFAULT_PRESENCE_UNLOCK_MIN = 2
DEFAULT_LOCK_MIN = 30

# --- Circuit -----------------------------------------------------------------
CONF_NAME = "name"
CONF_AREA = "area"
CONF_ROLE = "role"
CONF_MODES = "modes"
CONF_TARGETS = "targets"
CONF_TRANSITION_S = "transition_s"

CONF_ON_BRIGHTNESS = "on_brightness"
CONF_ON_COLOR_TEMP = "on_color_temp_kelvin"
CONF_ON_HUE = "on_hue"
CONF_ON_SATURATION = "on_saturation"
CONF_NIGHT_BRIGHTNESS = "night_brightness"
CONF_NIGHT_COLOR_TEMP = "night_color_temp_kelvin"
CONF_NIGHT_HUE = "night_hue"
CONF_NIGHT_SATURATION = "night_saturation"
CONF_COLOR_CYCLE = "color_cycle"
CONF_COLOR_CYCLE_INTERVAL_S = "color_cycle_interval_s"

CONF_EXCLUSIVE_WITH = "exclusive_with"
CONF_EXCLUSIVE_DELAY_S = "exclusive_delay_s"
CONF_OFF_WITH = "off_with"
CONF_ON_WITH = "on_with"

CONF_MOTION_SENSORS = "motion_sensors"
CONF_LUX_SENSOR = "lux_sensor"
CONF_LUX_THRESHOLD = "lux_threshold"
CONF_DARK_LIGHTS = "dark_lights"
CONF_MOTION_TIMEOUT_S = "motion_timeout_s"
CONF_LOCK_ENABLED = "lock_enabled"
CONF_CIRCUIT_LOCK_MIN = "circuit_lock_min"
CONF_HOLD_ENTITY = "hold_entity"

# Wall switches: per event entity, which event types do what.
CONF_SWITCHES = "switches"
CONF_EVENT_ENTITY = "event_entity"
CONF_ACTION_ON = "on"
CONF_ACTION_NIGHT = "night"
CONF_ACTION_OFF = "off"
CONF_ACTION_TOGGLE = "toggle"
CONF_ACTION_UNLOCK = "unlock"
CONF_NO_LOCK = "no_lock"
CONF_UNLOCK_DELAY_S = "unlock_delay_s"
SWITCH_ACTIONS = (
    CONF_ACTION_ON,
    CONF_ACTION_NIGHT,
    CONF_ACTION_OFF,
    CONF_ACTION_TOGGLE,
    CONF_ACTION_UNLOCK,
)

DEFAULT_TRANSITION_S = 0.3
DEFAULT_ON_BRIGHTNESS = 100
DEFAULT_NIGHT_BRIGHTNESS = 10
DEFAULT_COLOR_CYCLE_INTERVAL_S = 60
DEFAULT_EXCLUSIVE_DELAY_S = 1.0
DEFAULT_LUX_THRESHOLD = 100
DEFAULT_MOTION_TIMEOUT_S = 30

# A light dimmed to this or below counts as a request for night mode.
NIGHT_BRIGHTNESS_LIMIT_PCT = 30

# Target changes within this window after an own command are its echo, not
# someone switching a lamp by hand.
COMMAND_GRACE_S = 10.0

# Hue step per colour cycle tick, in degrees.
COLOR_CYCLE_STEP_DEG = 6

EFFECT_NIGHT = "night"


class Mode(StrEnum):
    ON = "on"
    NIGHT = "night"
    OFF = "off"


class ModeSet(StrEnum):
    """Which modes a circuit knows."""

    ON_NIGHT_OFF = "on_night_off"
    ON_OFF = "on_off"
    NIGHT_OFF = "night_off"


MODES_BY_SET: dict[ModeSet, tuple[Mode, ...]] = {
    ModeSet.ON_NIGHT_OFF: (Mode.ON, Mode.NIGHT, Mode.OFF),
    ModeSet.ON_OFF: (Mode.ON, Mode.OFF),
    ModeSet.NIGHT_OFF: (Mode.NIGHT, Mode.OFF),
}


class Role(StrEnum):
    """Main circuits are lights; secondary circuits are switches.

    Assist's "light on in <area>" only reaches the light domain, so secondary
    circuits (night lights, decoration) stay out of it but can still be
    switched by name.
    """

    MAIN = "main"
    SECONDARY = "secondary"


class Source(StrEnum):
    """Who set the current mode."""

    MOTION = "motion"
    MANUAL = "manual"
    SWITCH = "switch"
    EXTERNAL = "external"
    COUPLED = "coupled"
    HOLD = "hold"
    RESTORED = "restored"


ATTR_MODE = "mode"
ATTR_MODES = "modes"
ATTR_SOURCE = "source"
ATTR_SOURCE_ENTITY = "source_entity"
ATTR_SWITCHES = "switches"
ATTR_LOCKED_UNTIL = "locked_until"
ATTR_MOTION = "motion"
ATTR_DARK = "dark"
ATTR_TARGETS = "targets"
ATTR_MOTION_SENSORS = "motion_sensors"
ATTR_LUX_SENSOR = "lux_sensor"
ATTR_LUX_THRESHOLD = "lux_threshold"
ATTR_ROLE = "role"
ATTR_LOCK = "lock"
ATTR_HOLD_ENTITY = "hold_entity"
ATTR_HELD = "held"

SERVICE_SET_MODE = "set_mode"
SERVICE_UNLOCK = "unlock"
