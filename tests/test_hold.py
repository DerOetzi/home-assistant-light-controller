"""Hold entity: the circuit stays on while it is on."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.light_controller.const import DOMAIN, Mode, Source

from .helpers import NIGHT, PRESENCE, circuit, setup_hub

FLUR = "light.licht_flurdg"
MOTION = "binary_sensor.flurdg_occupancy"
LUX = "sensor.flurdg_illuminance"
PLUG = "switch.plug_flurdgschreibtisch"

HALL = circuit(
    "flur_dg",
    name="Flur DG",
    role="main",
    modes="on_night_off",
    targets=[FLUR],
    motion_sensors=[MOTION],
    lux_sensor=LUX,
    lux_threshold=100,
    motion_timeout_s=30,
    hold_entity=PLUG,
)


def _tick(hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: float) -> None:
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)


async def _setup(hass: HomeAssistant, plug: str = "off", **hub_data):
    hass.states.async_set(LUX, "500")
    hass.states.async_set(FLUR, "off")
    hass.states.async_set(MOTION, "off")
    hass.states.async_set(PLUG, plug)
    entry, calls = await setup_hub(hass, HALL, **hub_data)
    return entry.runtime_data.circuits["flur_dg"], calls


async def _plug(hass: HomeAssistant, state: str) -> None:
    hass.states.async_set(PLUG, state)
    await hass.async_block_till_done()


async def test_hold_on_ignores_lux_night_and_motion_timeout(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    circ, calls = await _setup(hass)
    hass.states.async_set(NIGHT, "on")
    await _plug(hass, "on")
    assert circ.held and circ.locked
    assert circ.mode is Mode.ON  # bright and night mode: still full light
    assert circ.source is Source.HOLD
    assert calls.last("light", "turn_on").data["entity_id"] == [FLUR]
    attrs = hass.states.get("light.flur_dg").attributes
    assert attrs["held"] is True
    assert attrs["hold_entity"] == PLUG

    hass.states.async_set(MOTION, "on")
    await hass.async_block_till_done()
    hass.states.async_set(MOTION, "off")
    await hass.async_block_till_done()
    _tick(hass, freezer, 3 * 3600)
    await hass.async_block_till_done()
    assert circ.mode is Mode.ON


async def test_hold_off_hands_back_to_motion(hass: HomeAssistant) -> None:
    circ, _calls = await _setup(hass)
    await _plug(hass, "on")
    await _plug(hass, "off")
    assert not circ.held and not circ.locked
    assert circ.mode is Mode.OFF

    await _plug(hass, "on")
    hass.states.async_set(LUX, "20")
    hass.states.async_set(MOTION, "on")
    await _plug(hass, "off")
    assert circ.is_on  # someone there: motion keeps it
    assert circ.source is Source.MOTION


async def test_hold_outlasts_lock_and_absence(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    circ, _calls = await _setup(hass, lock_min=30, presence_unlock_min=2)
    await _plug(hass, "on")
    # Lock switch off and absence: neither ends the hold.
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": "switch.flur_dg_motion_locked"},
        blocking=True,
    )
    hass.states.async_set(PRESENCE, "off")
    await hass.async_block_till_done()
    _tick(hass, freezer, 121)
    await hass.async_block_till_done()
    assert circ.held
    assert circ.mode is Mode.ON


async def test_manual_off_during_hold_stays_off(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    circ, _calls = await _setup(hass, lock_min=30)
    await _plug(hass, "on")
    await hass.services.async_call(
        DOMAIN, "set_mode", {"entity_id": "light.flur_dg", "mode": "off"},
        blocking=True,
    )
    await hass.async_block_till_done()
    hass.states.async_set(LUX, "20")
    hass.states.async_set(MOTION, "on")
    await hass.async_block_till_done()
    _tick(hass, freezer, 31 * 60)
    await hass.async_block_till_done()
    assert circ.held
    assert circ.mode is Mode.OFF  # motion does not override the hand

    # Plug off and on again: on again.
    await _plug(hass, "off")
    await _plug(hass, "on")
    assert circ.mode is Mode.ON


async def test_unavailable_hold_entity_keeps_hold(hass: HomeAssistant) -> None:
    circ, _calls = await _setup(hass)
    await _plug(hass, "on")
    await _plug(hass, "unavailable")
    assert circ.held
    assert circ.mode is Mode.ON
    await _plug(hass, "on")
    assert circ.held


async def test_hold_entity_on_at_start(hass: HomeAssistant) -> None:
    circ, _calls = await _setup(hass, plug="on")
    await hass.async_block_till_done()
    assert circ.held
    assert circ.mode is Mode.ON
    assert circ.source is Source.HOLD
