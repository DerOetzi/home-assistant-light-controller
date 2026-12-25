"""Base entity: one device per circuit, ids hang on the circuit's subentry id."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.restore_state import RestoreEntity

from .circuit import Circuit
from .const import (
    ATTR_DARK,
    ATTR_HELD,
    ATTR_HOLD_ENTITY,
    ATTR_LOCK,
    ATTR_LOCKED_UNTIL,
    ATTR_LUX_SENSOR,
    ATTR_LUX_THRESHOLD,
    ATTR_MODE,
    ATTR_MODES,
    ATTR_MOTION,
    ATTR_MOTION_SENSORS,
    ATTR_ROLE,
    ATTR_SOURCE,
    ATTR_SOURCE_ENTITY,
    ATTR_SWITCHES,
    ATTR_TARGETS,
    DOMAIN,
    HUB_TITLE,
)


class CircuitEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, circuit: Circuit, unique_id_suffix: str) -> None:
        self.circuit = circuit
        self._attr_unique_id = f"{circuit.circuit_id}_{unique_id_suffix}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, circuit.circuit_id)},
            name=circuit.name,
            manufacturer=HUB_TITLE,
            model="Light circuit",
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.circuit.async_add_listener(self.async_write_ha_state))


class CircuitMainEntity(CircuitEntity, RestoreEntity):
    """The circuit itself as light or switch; carries the state for the card."""

    _attr_name = None

    def __init__(self, circuit: Circuit) -> None:
        super().__init__(circuit, "circuit")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.circuit.hub.entity_circuits[self.entity_id] = self.circuit
        self.async_on_remove(self._forget)
        last = await self.async_get_last_state()
        if last is not None:
            self.circuit.async_restore(
                last.attributes.get(ATTR_MODE),
                last.attributes.get(ATTR_SOURCE),
                last.attributes.get(ATTR_LOCKED_UNTIL),
            )

    def _forget(self) -> None:
        self.circuit.hub.entity_circuits.pop(self.entity_id, None)

    @property
    def is_on(self) -> bool:
        return self.circuit.is_on

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        circuit = self.circuit
        cfg = circuit.config
        attrs: dict[str, Any] = {
            ATTR_MODE: circuit.mode.value,
            ATTR_MODES: [m.value for m in cfg.modes],
            ATTR_SOURCE: circuit.source.value,
            ATTR_SOURCE_ENTITY: circuit.source_entity,
            ATTR_SWITCHES: [b.event_entity for b in cfg.switches],
            ATTR_ROLE: cfg.role.value,
            ATTR_TARGETS: list(cfg.targets),
            ATTR_LOCK: cfg.lockable,
            ATTR_LOCKED_UNTIL: (
                circuit.locked_until.isoformat() if circuit.locked_until else None
            ),
        }
        if cfg.hold_entity:
            attrs[ATTR_HOLD_ENTITY] = cfg.hold_entity
            attrs[ATTR_HELD] = circuit.held
        if cfg.has_motion:
            attrs[ATTR_MOTION] = circuit.motion
            attrs[ATTR_DARK] = circuit.dark
            attrs[ATTR_MOTION_SENSORS] = list(cfg.motion_sensors)
            attrs[ATTR_LUX_SENSOR] = cfg.lux_sensor
            attrs[ATTR_LUX_THRESHOLD] = cfg.lux_threshold
        return attrs
