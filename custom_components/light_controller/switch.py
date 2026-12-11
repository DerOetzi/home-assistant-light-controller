"""Secondary circuits as switches, plus the motion lock of each motion circuit."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LightControllerConfigEntry
from .circuit import Circuit
from .const import ATTR_LOCKED_UNTIL, Mode, Role
from .entity import CircuitEntity, CircuitMainEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LightControllerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    hub = entry.runtime_data
    for circuit in hub.circuits.values():
        entities: list[SwitchEntity] = []
        if circuit.config.role is Role.SECONDARY:
            entities.append(CircuitSwitch(circuit))
        if circuit.config.lockable:
            entities.append(LockSwitch(circuit))
        if entities:
            async_add_entities(entities, config_subentry_id=circuit.circuit_id)


class CircuitSwitch(CircuitMainEntity, SwitchEntity):
    _attr_translation_key = "circuit"

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.circuit.async_set_mode(Mode.ON)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.circuit.async_set_mode(Mode.OFF)


class LockSwitch(CircuitEntity, SwitchEntity):
    """On while a manual switch keeps motion control away."""

    _attr_translation_key = "lock"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, circuit: Circuit) -> None:
        super().__init__(circuit, "lock")

    @property
    def is_on(self) -> bool:
        return self.circuit.locked

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        until = self.circuit.locked_until
        return {ATTR_LOCKED_UNTIL: until.isoformat() if until else None}

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.circuit.async_lock()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.circuit.async_unlock()
