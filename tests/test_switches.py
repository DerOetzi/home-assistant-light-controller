"""Wall switches bound to circuits: actions, lock, delayed release."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.light_controller.const import Mode, Source

from .helpers import circuit, setup_hub

BED = "event.schalter_schlafzimmerkirsten_action"
CELLAR = "event.schalter_keller_action"
DESK = "event.schalter_wohnzimmertisch_action"
FLUR = "light.licht_flureghinten"
MOTION = "binary_sensor.flureghinten_occupancy"


def _press(hass: HomeAssistant, entity_id: str, event_type: str) -> None:
    hass.states.async_set(
        entity_id,
        dt_util.utcnow().isoformat(),
        {"event_type": event_type, "event_types": [event_type]},
        force_update=True,
    )


def _tick(hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: float) -> None:
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)


HALL = circuit(
    "flur_eg_hinten",
    name="Flur EG hinten",
    role="main",
    modes="on_night_off",
    targets=[FLUR],
    motion_sensors=[MOTION],
    lux_threshold=100,
    motion_timeout_s=30,
    switches=[
        {
            "event_entity": BED,
            "on": ["arrow_right_click"],
            "night": ["arrow_right_hold"],
            "off": ["arrow_left_click"],
            "no_lock": ["arrow_left_click"],
        },
        {
            "event_entity": CELLAR,
            "on": ["on"],
            "unlock": ["off"],
            "unlock_delay_s": 15,
        },
    ],
)


async def _setup(hass: HomeAssistant):
    hass.states.async_set(BED, "unknown", {})  # never pressed since start
    for entity_id in (CELLAR, DESK):
        hass.states.async_set(entity_id, "2026-01-01T00:00:00+00:00", {})
    hass.states.async_set(MOTION, "off")
    hass.states.async_set(FLUR, "off")
    return await setup_hub(hass, HALL)


async def test_switch_sets_mode_and_locks(hass: HomeAssistant) -> None:
    entry, _calls = await _setup(hass)
    circ = entry.runtime_data.circuits["flur_eg_hinten"]
    _press(hass, BED, "arrow_right_hold")
    await hass.async_block_till_done()
    assert circ.mode is Mode.NIGHT
    assert circ.source is Source.SWITCH
    assert circ.source_entity == BED
    assert circ.locked
    assert hass.states.get("light.flur_eg_hinten").attributes["source_entity"] == BED

    # Does-not-lock: switches off and releases the lock.
    _press(hass, BED, "arrow_left_click")
    await hass.async_block_till_done()
    assert circ.mode is Mode.OFF
    assert not circ.locked


async def test_delayed_release(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry, _calls = await _setup(hass)
    circ = entry.runtime_data.circuits["flur_eg_hinten"]
    _press(hass, CELLAR, "on")
    await hass.async_block_till_done()
    assert circ.mode is Mode.ON
    assert circ.locked

    _press(hass, CELLAR, "off")
    await hass.async_block_till_done()
    _tick(hass, freezer, 10)
    await hass.async_block_till_done()
    assert circ.locked
    # Someone coming up the stairs reaches the motion sensor in time.
    hass.states.async_set(MOTION, "on")
    await hass.async_block_till_done()
    _tick(hass, freezer, 6)
    await hass.async_block_till_done()
    assert not circ.locked
    assert circ.mode is Mode.ON
    assert circ.source is Source.MOTION


async def test_delayed_release_without_motion_switches_off(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry, _calls = await _setup(hass)
    circ = entry.runtime_data.circuits["flur_eg_hinten"]
    _press(hass, CELLAR, "on")
    await hass.async_block_till_done()
    _press(hass, CELLAR, "off")
    await hass.async_block_till_done()
    _tick(hass, freezer, 16)
    await hass.async_block_till_done()
    assert circ.mode is Mode.OFF


async def test_new_lock_cancels_pending_release(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    entry, _calls = await _setup(hass)
    circ = entry.runtime_data.circuits["flur_eg_hinten"]
    _press(hass, CELLAR, "on")
    await hass.async_block_till_done()
    _press(hass, CELLAR, "off")
    await hass.async_block_till_done()
    _tick(hass, freezer, 5)
    _press(hass, CELLAR, "on")
    await hass.async_block_till_done()
    _tick(hass, freezer, 20)
    await hass.async_block_till_done()
    assert circ.locked
    assert circ.mode is Mode.ON


async def test_toggle_and_restored_state_is_no_press(hass: HomeAssistant) -> None:
    lese = circuit(
        "lese",
        name="Leselampe",
        role="secondary",
        modes="on_off",
        targets=["light.leselampe"],
        switches=[{"event_entity": DESK, "toggle": ["arrow_left_click"]}],
    )
    hass.states.async_set(DESK, "unavailable")
    entry, _calls = await setup_hub(hass, lese)
    circ = entry.runtime_data.circuits["lese"]
    # Coming back from unavailable restores the last event: ignored.
    hass.states.async_set(
        DESK, "2026-01-01T00:00:00+00:00", {"event_type": "arrow_left_click"}
    )
    await hass.async_block_till_done()
    assert circ.mode is Mode.OFF

    _press(hass, DESK, "arrow_left_click")
    await hass.async_block_till_done()
    assert circ.mode is Mode.ON
    _press(hass, DESK, "arrow_left_click")
    await hass.async_block_till_done()
    assert circ.mode is Mode.OFF
