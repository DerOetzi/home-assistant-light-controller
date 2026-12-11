"""Shared setup: a hub entry with circuits and recorded light/switch calls."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant, ServiceCall
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.light_controller.const import (
    DOMAIN,
    HUB_TITLE,
    HUB_VERSION,
    SUBENTRY_TYPE_CIRCUIT,
)

NIGHT = "input_boolean.nachtmodus"
PRESENCE = "binary_sensor.anwesenheit"


def circuit(subentry_id: str, **data: Any) -> dict[str, Any]:
    return {
        "data": data,
        "subentry_id": subentry_id,
        "subentry_type": SUBENTRY_TYPE_CIRCUIT,
        "title": data["name"],
        "unique_id": subentry_id,
    }


class Calls:
    def __init__(self) -> None:
        self.calls: list[ServiceCall] = []

    def of(self, domain: str, service: str) -> list[ServiceCall]:
        return [c for c in self.calls if c.domain == domain and c.service == service]

    def last(self, domain: str, service: str) -> ServiceCall:
        return self.of(domain, service)[-1]

    def clear(self) -> None:
        self.calls.clear()


async def setup_hub(
    hass: HomeAssistant, *circuits: dict[str, Any], **hub_data: Any
) -> tuple[MockConfigEntry, Calls]:
    calls = Calls()

    async def record(call: ServiceCall) -> None:
        calls.calls.append(call)

    hass.states.async_set(NIGHT, "off")
    hass.states.async_set(PRESENCE, "on")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=HUB_TITLE,
        version=HUB_VERSION,
        unique_id=DOMAIN,
        data={"night_mode_entity": NIGHT, "presence_entity": PRESENCE, **hub_data},
        subentries_data=list(circuits),
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    # After setup: the light component registers its own turn_on/turn_off,
    # which would swallow calls to the fake target lights.
    for domain in ("light", "homeassistant"):
        for service in ("turn_on", "turn_off"):
            hass.services.async_register(domain, service, record)
    return entry, calls
