"""A circuit changing role moves its entity to the new domain."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .helpers import circuit, setup_hub

DECKE = circuit(
    "decke",
    name="Deckenlicht Wohnzimmer",
    role="main",
    modes="on_off",
    targets=["switch.licht_wohnzimmerdecke"],
)


async def test_role_change_keeps_entity_id_and_settings(hass: HomeAssistant) -> None:
    entry, _calls = await setup_hub(hass, DECKE)
    registry = er.async_get(hass)
    old_id = registry.async_get_entity_id("light", "light_controller", "decke_circuit")
    assert old_id is not None
    registry.async_update_entity(old_id, new_entity_id="light.deckenlicht_wohnzimmer")
    registry.async_update_entity(
        "light.deckenlicht_wohnzimmer", aliases=[None, "Deckenlicht"]
    )
    registry.async_update_entity_options(
        "light.deckenlicht_wohnzimmer", "conversation", {"should_expose": True}
    )

    subentry = entry.subentries["decke"]
    hass.config_entries.async_update_subentry(
        entry, subentry, data={**subentry.data, "role": "secondary"}
    )
    await hass.async_block_till_done()

    assert registry.async_get("light.deckenlicht_wohnzimmer") is None
    new = registry.async_get("switch.deckenlicht_wohnzimmer")
    assert new is not None
    assert new.unique_id == "decke_circuit"
    assert new.config_subentry_id == "decke"
    assert "Deckenlicht" in new.aliases
    assert new.options["conversation"] == {"should_expose": True}
    assert hass.states.get("switch.deckenlicht_wohnzimmer") is not None
    assert hass.states.get("light.deckenlicht_wohnzimmer") is None
