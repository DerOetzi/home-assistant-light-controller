"""House-wide part: settings, night mode, presence and the circuits."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    HomeAssistant,
    callback,
)
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.event import async_call_later, async_track_state_change_event

from .circuit import Circuit, CircuitConfig
from .const import (
    CONF_LOCK_MIN,
    CONF_NIGHT_MODE_ENTITY,
    CONF_PRESENCE_ENTITY,
    CONF_PRESENCE_UNLOCK_MIN,
    DEFAULT_LOCK_MIN,
    DEFAULT_PRESENCE_UNLOCK_MIN,
    DOMAIN,
    SUBENTRY_TYPE_CIRCUIT,
)


class LightControllerHub:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        data = entry.data
        self.night_entity: str | None = data.get(CONF_NIGHT_MODE_ENTITY)
        self.presence_entity: str | None = data.get(CONF_PRESENCE_ENTITY)
        self.presence_unlock_min = float(
            data.get(CONF_PRESENCE_UNLOCK_MIN, DEFAULT_PRESENCE_UNLOCK_MIN)
        )
        self.lock_min = float(data.get(CONF_LOCK_MIN, DEFAULT_LOCK_MIN))
        self.circuits: dict[str, Circuit] = {}
        self.entity_circuits: dict[str, Circuit] = {}
        self._unsubs: list[CALLBACK_TYPE] = []
        self._presence_timer: CALLBACK_TYPE | None = None
        for subentry in entry.subentries.values():
            if subentry.subentry_type == SUBENTRY_TYPE_CIRCUIT:
                self.circuits[subentry.subentry_id] = Circuit(
                    hass,
                    self,
                    subentry.subentry_id,
                    CircuitConfig.from_data(subentry.data),
                )

    @property
    def night_active(self) -> bool:
        if not self.night_entity:
            return False
        state = self.hass.states.get(self.night_entity)
        return state is not None and state.state == STATE_ON

    def circuits_by_id(self, ids: Iterable[str]) -> list[Circuit]:
        return [self.circuits[i] for i in ids if i in self.circuits]

    @callback
    def async_start(self) -> None:
        for circuit in self.circuits.values():
            circuit.async_start()
        if self.night_entity:
            self._unsubs.append(
                async_track_state_change_event(
                    self.hass, [self.night_entity], self._on_night_change
                )
            )
        if self.presence_entity:
            self._unsubs.append(
                async_track_state_change_event(
                    self.hass, [self.presence_entity], self._on_presence_change
                )
            )
        self._assign_areas()

    @callback
    def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._presence_timer:
            self._presence_timer()
            self._presence_timer = None
        for circuit in self.circuits.values():
            circuit.async_stop()

    @callback
    def _assign_areas(self) -> None:
        """Put a new circuit device into its configured area; never move it later."""
        devices = dr.async_get(self.hass)
        areas = ar.async_get(self.hass)
        for circuit in self.circuits.values():
            area_id = circuit.config.area
            if not area_id or areas.async_get_area(area_id) is None:
                continue
            device = devices.async_get_device_by_identifier(
                (DOMAIN, circuit.circuit_id), self.entry.entry_id
            )
            if device is not None and device.area_id is None:
                devices.async_update_device(device.id, area_id=area_id)

    @callback
    def _on_night_change(self, event: Event[EventStateChangedData]) -> None:
        for circuit in self.circuits.values():
            self.hass.async_create_task(circuit.async_night_changed())

    @callback
    def _on_presence_change(self, event: Event[EventStateChangedData]) -> None:
        old = event.data["old_state"]
        new = event.data["new_state"]
        # Coming up after a restart is not someone leaving: keep the locks.
        if old is None or old.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return
        if self._presence_timer:
            self._presence_timer()
            self._presence_timer = None
        if new is None or new.state != STATE_OFF:
            return

        async def unlock_all(_now: datetime) -> None:
            self._presence_timer = None
            for circuit in self.circuits.values():
                await circuit.async_unlock()

        self._presence_timer = async_call_later(
            self.hass, self.presence_unlock_min * 60, unlock_all
        )
