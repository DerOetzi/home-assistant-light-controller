"""Circuit behaviour: modes, lock, motion, coupling, lamps switched elsewhere."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.light_controller.const import DOMAIN, Mode, Source

from .helpers import NIGHT, PRESENCE, circuit, setup_hub

DECKE = "light.gruppe_katharina"
FLUR = "light.licht_flurdg"
MOTION_A = "binary_sensor.flurdg_occupancy"
MOTION_B = "binary_sensor.flurdgtreppe_occupancy"
LUX = "sensor.flurdg_illuminance"


async def _set_mode(hass: HomeAssistant, entity_id: str, mode: str, lock: bool = True):
    await hass.services.async_call(
        DOMAIN,
        "set_mode",
        {"entity_id": entity_id, "mode": mode, "lock": lock},
        blocking=True,
    )
    await hass.async_block_till_done()


def _tick(hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: float) -> None:
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)


ROOM = circuit(
    "katharina",
    name="Deckenlicht",
    role="main",
    modes="on_night_off",
    targets=[DECKE],
    night_brightness=10,
    night_color_temp_kelvin=2200,
    on_color_temp_kelvin=2700,
)

HALL = circuit(
    "flur_dg",
    name="Flur DG",
    role="main",
    modes="on_night_off",
    targets=[FLUR],
    motion_sensors=[MOTION_A, MOTION_B],
    lux_sensor=LUX,
    lux_threshold=100,
    motion_timeout_s=30,
)


async def test_modes_reach_targets(hass: HomeAssistant) -> None:
    _entry, calls = await setup_hub(hass, ROOM)
    entity = "light.deckenlicht"
    await _set_mode(hass, entity, "night")
    call = calls.last("light", "turn_on")
    assert call.data["entity_id"] == [DECKE]
    assert call.data["brightness_pct"] == 10
    assert call.data["color_temp_kelvin"] == 2200
    state = hass.states.get(entity)
    assert state.state == "on"
    assert state.attributes["mode"] == "night"
    assert state.attributes["effect"] == "night"

    await _set_mode(hass, entity, "off")
    assert calls.last("light", "turn_off").data["entity_id"] == [DECKE]
    assert hass.states.get(entity).state == "off"

    # Same mode again repeats the command.
    calls.clear()
    await _set_mode(hass, entity, "off")
    assert len(calls.of("light", "turn_off")) == 1


async def test_night_only_switch(hass: HomeAssistant) -> None:
    nl = circuit(
        "nachtlicht",
        name="Nachtlicht",
        role="secondary",
        modes="night_off",
        targets=["light.licht_katharinanachtlicht"],
        night_brightness=1,
        night_hue=255,
        night_saturation=100,
    )
    _entry, calls = await setup_hub(hass, nl)
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": "switch.nachtlicht"}, blocking=True
    )
    await hass.async_block_till_done()
    call = calls.last("light", "turn_on")
    assert call.data["hs_color"] == [255, 100]
    assert call.data["brightness_pct"] == 1
    assert hass.states.get("switch.nachtlicht").attributes["mode"] == "night"


async def test_motion_on_off_and_retrigger(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    hass.states.async_set(LUX, "20")
    hass.states.async_set(FLUR, "off")
    hass.states.async_set(MOTION_A, "off")
    hass.states.async_set(MOTION_B, "off")
    entry, calls = await setup_hub(hass, HALL)
    circ = entry.runtime_data.circuits["flur_dg"]

    hass.states.async_set(MOTION_A, "on")
    await hass.async_block_till_done()
    assert circ.mode is Mode.ON
    assert circ.source is Source.MOTION
    hass.states.async_set(FLUR, "on")
    hass.states.async_set(LUX, "300")  # own light makes it bright

    hass.states.async_set(MOTION_A, "off")
    await hass.async_block_till_done()
    _tick(hass, freezer, 20)
    await hass.async_block_till_done()
    # Movement during the run-on: own light counts as dark, timer restarts.
    hass.states.async_set(MOTION_B, "on")
    await hass.async_block_till_done()
    _tick(hass, freezer, 20)
    await hass.async_block_till_done()
    assert circ.mode is Mode.ON
    hass.states.async_set(MOTION_B, "off")
    await hass.async_block_till_done()
    _tick(hass, freezer, 31)
    await hass.async_block_till_done()
    assert circ.mode is Mode.OFF
    assert calls.last("light", "turn_off").data["entity_id"] == [FLUR]


async def test_motion_respects_daylight_and_night(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    hass.states.async_set(LUX, "500")
    hass.states.async_set(FLUR, "off")
    hass.states.async_set(MOTION_A, "off")
    entry, _calls = await setup_hub(hass, HALL)
    circ = entry.runtime_data.circuits["flur_dg"]

    hass.states.async_set(MOTION_A, "on")
    await hass.async_block_till_done()
    assert circ.mode is Mode.OFF

    hass.states.async_set(LUX, "50")
    await hass.async_block_till_done()
    assert circ.mode is Mode.ON

    hass.states.async_set(NIGHT, "on")
    await hass.async_block_till_done()
    assert circ.mode is Mode.NIGHT


async def test_manual_switch_locks_and_unlock_turns_off(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    hass.states.async_set(LUX, "20")
    hass.states.async_set(FLUR, "off")
    hass.states.async_set(MOTION_A, "off")
    entry, _calls = await setup_hub(hass, HALL, lock_min=30)
    circ = entry.runtime_data.circuits["flur_dg"]

    await _set_mode(hass, "light.flur_dg", "on")
    assert circ.locked
    assert hass.states.get("switch.flur_dg_motion_locked").state == "on"
    hass.states.async_set(MOTION_A, "on")
    await hass.async_block_till_done()
    hass.states.async_set(MOTION_A, "off")
    await hass.async_block_till_done()
    _tick(hass, freezer, 60)
    await hass.async_block_till_done()
    assert circ.mode is Mode.ON  # locked: no motion off

    _tick(hass, freezer, 30 * 60)
    await hass.async_block_till_done()
    assert not circ.locked
    assert circ.mode is Mode.OFF


async def test_set_mode_without_lock_and_unlock_service(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    hass.states.async_set(LUX, "20")
    hass.states.async_set(MOTION_A, "on")
    entry, _calls = await setup_hub(hass, HALL)
    circ = entry.runtime_data.circuits["flur_dg"]
    await _set_mode(hass, "light.flur_dg", "night", lock=False)
    assert not circ.locked

    await _set_mode(hass, "light.flur_dg", "on")
    assert circ.locked
    await hass.services.async_call(
        DOMAIN, "unlock", {"entity_id": "light.flur_dg"}, blocking=True
    )
    await hass.async_block_till_done()
    # Someone is there: motion keeps the light.
    assert not circ.locked
    assert circ.is_on
    assert circ.source is Source.MOTION


async def test_absence_releases_locks(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    hass.states.async_set(MOTION_A, "off")
    entry, _calls = await setup_hub(hass, HALL, presence_unlock_min=2)
    circ = entry.runtime_data.circuits["flur_dg"]
    await _set_mode(hass, "light.flur_dg", "on")
    assert circ.locked
    hass.states.async_set(PRESENCE, "off")
    await hass.async_block_till_done()
    _tick(hass, freezer, 121)
    await hass.async_block_till_done()
    assert not circ.locked
    assert circ.mode is Mode.OFF


async def test_presence_after_restart_keeps_locks(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    hass.states.async_set(MOTION_A, "off")
    entry, _calls = await setup_hub(hass, HALL, presence_unlock_min=2)
    circ = entry.runtime_data.circuits["flur_dg"]
    await _set_mode(hass, "light.flur_dg", "on")
    hass.states.async_set(PRESENCE, "unavailable")
    await hass.async_block_till_done()
    hass.states.async_set(PRESENCE, "off")
    await hass.async_block_till_done()
    _tick(hass, freezer, 121)
    await hass.async_block_till_done()
    assert circ.locked
    assert circ.mode is Mode.ON


async def test_exclusive_and_off_with(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    steh = circuit(
        "steh",
        name="Stehlampe",
        role="main",
        modes="on_off",
        targets=["light.stehlampe"],
        exclusive_with=["decke"],
        off_with=["decke", "lese"],
    )
    decke = circuit(
        "decke",
        name="Wohnzimmer Decke",
        role="secondary",
        modes="on_off",
        targets=["switch.licht_wohnzimmerdecke"],
        exclusive_with=["steh"],
    )
    lese = circuit(
        "lese",
        name="Leselampe",
        role="secondary",
        modes="on_off",
        targets=["light.leselampe"],
    )
    entry, _calls = await setup_hub(hass, steh, decke, lese)
    hub = entry.runtime_data
    await _set_mode(hass, "switch.wohnzimmer_decke", "on")
    await _set_mode(hass, "switch.leselampe", "on")
    await _set_mode(hass, "light.stehlampe", "on")
    _tick(hass, freezer, 2)
    await hass.async_block_till_done()
    assert hub.circuits["decke"].mode is Mode.OFF
    assert hub.circuits["lese"].mode is Mode.ON

    await _set_mode(hass, "light.stehlampe", "off")
    assert hub.circuits["lese"].mode is Mode.OFF


async def test_exclusive_partners_switched_on_together(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    steh = circuit(
        "steh",
        name="Stehlampe",
        role="main",
        modes="on_off",
        targets=["light.stehlampe"],
        exclusive_with=["decke"],
    )
    decke = circuit(
        "decke",
        name="Wohnzimmer Decke",
        role="main",
        modes="on_off",
        targets=["light.decke_wz"],
        exclusive_with=["steh"],
    )
    entry, _calls = await setup_hub(hass, steh, decke)
    hub = entry.runtime_data
    await _set_mode(hass, "light.stehlampe", "on")
    await _set_mode(hass, "light.wohnzimmer_decke", "on")
    _tick(hass, freezer, 2)
    await hass.async_block_till_done()
    assert hub.circuits["decke"].mode is Mode.ON
    assert hub.circuits["steh"].mode is Mode.OFF


async def test_on_with_and_off_with_couple_both_ways(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    ess = circuit(
        "ess",
        name="Esszimmer",
        role="main",
        modes="on_off",
        targets=["light.gruppe_esszimmer"],
        on_with=["kueche"],
        off_with=["kueche"],
    )
    kueche = circuit(
        "kueche",
        name="Küche",
        role="main",
        modes="on_off",
        targets=["light.gruppe_kueche"],
        on_with=["ess"],
        off_with=["ess"],
    )
    entry, _calls = await setup_hub(hass, ess, kueche)
    hub = entry.runtime_data
    await _set_mode(hass, "light.kuche", "on")
    assert hub.circuits["ess"].mode is Mode.ON
    assert hub.circuits["kueche"].mode is Mode.ON

    await _set_mode(hass, "light.esszimmer", "off")
    assert hub.circuits["ess"].mode is Mode.OFF
    assert hub.circuits["kueche"].mode is Mode.OFF


async def test_lamp_switched_elsewhere(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    hass.states.async_set(DECKE, "off")
    entry, _calls = await setup_hub(hass, ROOM)
    circ = entry.runtime_data.circuits["katharina"]
    await _set_mode(hass, "light.deckenlicht", "on")
    hass.states.async_set(DECKE, "on")
    await hass.async_block_till_done()
    assert circ.mode is Mode.ON  # echo of own command

    _tick(hass, freezer, 15)
    hass.states.async_set(DECKE, "off")
    await hass.async_block_till_done()
    assert circ.mode is Mode.OFF
    assert circ.source is Source.EXTERNAL

    hass.states.async_set(DECKE, "on")
    await hass.async_block_till_done()
    assert circ.mode is Mode.ON


async def test_lamp_already_lit_at_start(hass: HomeAssistant) -> None:
    hass.states.async_set(DECKE, "on")
    entry, calls = await setup_hub(hass, ROOM)
    circ = entry.runtime_data.circuits["katharina"]
    assert circ.mode is Mode.ON
    assert circ.source is Source.EXTERNAL
    assert not calls.calls  # adopted, not switched


async def test_lit_decoration_keeps_cycling_after_adoption(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    hass.states.async_set(DECKE, "on")
    deko = circuit(
        "deko",
        name="Deko",
        role="secondary",
        modes="on_off",
        targets=[DECKE],
        color_cycle=True,
        color_cycle_interval_s=60,
    )
    entry, calls = await setup_hub(hass, deko)
    assert entry.runtime_data.circuits["deko"].mode is Mode.ON
    assert not calls.calls
    _tick(hass, freezer, 61)
    assert calls.of("light", "turn_on")


async def test_light_entity_maps_dim_to_night(hass: HomeAssistant) -> None:
    entry, _calls = await setup_hub(hass, ROOM)
    circ = entry.runtime_data.circuits["katharina"]
    platform_entity = next(
        e for e in hass.data["light"].entities if e.entity_id == "light.deckenlicht"
    )
    await platform_entity.async_turn_on(brightness=25)
    assert circ.mode is Mode.NIGHT
    await platform_entity.async_turn_on(effect="night")
    assert circ.mode is Mode.NIGHT
    await platform_entity.async_turn_on()
    assert circ.mode is Mode.ON
