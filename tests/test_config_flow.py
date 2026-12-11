"""Config flow: hub once, circuits as subentries."""

from __future__ import annotations

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.light_controller.const import DOMAIN, SUBENTRY_TYPE_CIRCUIT

from .helpers import circuit, setup_hub


async def test_hub_flow(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"presence_unlock_min": 2, "lock_min": 30}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_circuit_subentry_flow(hass: HomeAssistant) -> None:
    other = circuit(
        "decke",
        name="Decke",
        role="secondary",
        modes="on_off",
        targets=["switch.decke"],
    )
    hass.states.async_set(
        "event.schalter_wohnzimmertisch_action",
        "unknown",
        {"event_types": ["on", "off", "arrow_right_click"]},
    )
    entry, _ = await setup_hub(hass, other)
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_TYPE_CIRCUIT), context={"source": SOURCE_USER}
    )
    assert result["step_id"] == "circuit"
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        {
            "name": "Stehlampe",
            "role": "main",
            "modes": "on_off",
            "targets": [],
            "transition_s": 0.3,
        },
    )
    assert result["errors"] == {"targets": "no_targets"}
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        {
            "name": "Stehlampe",
            "role": "main",
            "modes": "on_off",
            "targets": ["light.stehlampe"],
            "transition_s": 0.3,
        },
    )
    assert result["step_id"] == "profile"
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        {"on_brightness": 100, "color_cycle": False, "color_cycle_interval_s": 60},
    )
    assert result["step_id"] == "coupling"
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"exclusive_with": ["decke"], "exclusive_delay_s": 1}
    )
    assert result["step_id"] == "motion"
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        {"lux_threshold": 100, "motion_timeout_s": 30, "lock_enabled": True},
    )
    assert result["step_id"] == "switches"
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"switches": ["event.schalter_wohnzimmertisch_action"]}
    )
    assert result["step_id"] == "switch"
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"on": ["arrow_right_click"], "off": ["off"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    sub = next(s for s in entry.subentries.values() if s.title == "Stehlampe")
    assert sub.data["exclusive_with"] == ["decke"]
    assert sub.data["switches"] == [
        {
            "event_entity": "event.schalter_wohnzimmertisch_action",
            "on": ["arrow_right_click"],
            "off": ["off"],
        }
    ]
    assert hass.states.get("light.stehlampe") is not None
