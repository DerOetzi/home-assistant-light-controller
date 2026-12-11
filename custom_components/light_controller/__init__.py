"""Light Controller: light circuits with modes, motion control and override lock."""

from __future__ import annotations

import probatio as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.service import async_extract_entity_ids
from homeassistant.helpers.typing import ConfigType

from . import frontend
from .circuit import Circuit
from .const import (
    ATTR_LOCK,
    ATTR_MODE,
    DOMAIN,
    SERVICE_SET_MODE,
    SERVICE_UNLOCK,
    Mode,
    Role,
    Source,
)
from .hub import LightControllerHub

PLATFORMS = [Platform.LIGHT, Platform.SWITCH]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type LightControllerConfigEntry = ConfigEntry[LightControllerHub]

_SET_MODE_SCHEMA = cv.make_entity_service_schema(
    {
        vol.Required(ATTR_MODE): vol.In([m.value for m in Mode]),
        vol.Optional(ATTR_LOCK, default=True): cv.boolean,
    }
)
_UNLOCK_SCHEMA = cv.make_entity_service_schema({})


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async def set_mode(call: ServiceCall) -> None:
        for circuit in await _circuits(hass, call):
            await circuit.async_set_mode(
                Mode(call.data[ATTR_MODE]),
                source=Source.MANUAL,
                lock=call.data[ATTR_LOCK],
            )

    async def unlock(call: ServiceCall) -> None:
        for circuit in await _circuits(hass, call):
            await circuit.async_unlock()

    hass.services.async_register(DOMAIN, SERVICE_SET_MODE, set_mode, _SET_MODE_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_UNLOCK, unlock, _UNLOCK_SCHEMA)
    return True


async def _circuits(hass: HomeAssistant, call: ServiceCall) -> list[Circuit]:
    """The circuits behind the targeted light/switch entities, each once."""
    entity_ids = await async_extract_entity_ids(call)
    found: dict[str, Circuit] = {}
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        hub: LightControllerHub = entry.runtime_data
        for entity_id in entity_ids:
            circuit = hub.entity_circuits.get(entity_id)
            if circuit is not None:
                found[circuit.circuit_id] = circuit
    if not found:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="no_circuit"
        )
    return list(found.values())


async def async_setup_entry(
    hass: HomeAssistant, entry: LightControllerConfigEntry
) -> bool:
    await frontend.async_setup(hass)
    hub = LightControllerHub(hass, entry)
    entry.runtime_data = hub
    _migrate_role_changes(hass, entry, hub)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    hub.async_start()
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


def _migrate_role_changes(
    hass: HomeAssistant, entry: LightControllerConfigEntry, hub: LightControllerHub
) -> None:
    """Move a circuit entity whose role changed to its new domain.

    Main circuits are lights, secondary ones switches. Without this the old
    entry stays behind orphaned and the new one gets a generated entity ID,
    losing aliases and voice assistant exposure.
    """
    registry = er.async_get(hass)
    for old in er.async_entries_for_config_entry(registry, entry.entry_id):
        circuit_id = old.unique_id.removesuffix("_circuit")
        circuit = hub.circuits.get(circuit_id)
        if circuit is None or old.unique_id != f"{circuit_id}_circuit":
            continue
        domain = Platform.LIGHT if circuit.config.role is Role.MAIN else Platform.SWITCH
        if old.domain == domain:
            continue
        registry.async_remove(old.entity_id)
        new = registry.async_get_or_create(
            domain,
            DOMAIN,
            old.unique_id,
            config_entry=entry,
            config_subentry_id=circuit_id,
            device_id=old.device_id,
            suggested_object_id=old.entity_id.split(".", 1)[1],
        )
        registry.async_update_entity(
            new.entity_id,
            aliases=old.aliases,
            area_id=old.area_id,
            icon=old.icon,
            labels=old.labels,
            name=old.name,
        )
        for key, options in old.options.items():
            if key not in (Platform.LIGHT, Platform.SWITCH):
                registry.async_update_entity_options(new.entity_id, key, options)


async def _async_update_listener(
    hass: HomeAssistant, entry: LightControllerConfigEntry
) -> None:
    hass.config_entries.async_schedule_reload(entry.entry_id)


async def async_unload_entry(
    hass: HomeAssistant, entry: LightControllerConfigEntry
) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        entry.runtime_data.async_stop()
    return unload_ok
