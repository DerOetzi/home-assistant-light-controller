"""Main circuits as lights, so Assist's area commands reach them."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LightControllerConfigEntry
from .circuit import Circuit
from .const import EFFECT_NIGHT, NIGHT_BRIGHTNESS_LIMIT_PCT, Mode, Role
from .entity import CircuitMainEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LightControllerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    hub = entry.runtime_data
    for circuit in hub.circuits.values():
        if circuit.config.role is Role.MAIN:
            async_add_entities(
                [CircuitLight(circuit)], config_subentry_id=circuit.circuit_id
            )


class CircuitLight(CircuitMainEntity, LightEntity):
    _attr_translation_key = "circuit"

    def __init__(self, circuit: Circuit) -> None:
        super().__init__(circuit)
        cfg = circuit.config
        dimmable = bool(cfg.light_targets)
        self._attr_color_mode = ColorMode.BRIGHTNESS if dimmable else ColorMode.ONOFF
        self._attr_supported_color_modes = {self._attr_color_mode}
        if Mode.NIGHT in cfg.modes:
            self._attr_supported_features = LightEntityFeature.EFFECT
            self._attr_effect_list = [EFFECT_NIGHT]

    @property
    def brightness(self) -> int | None:
        profile = self.circuit.profile
        if profile is None or self._attr_color_mode is ColorMode.ONOFF:
            return None
        return round(profile.brightness_pct * 255 / 100)

    @property
    def effect(self) -> str | None:
        if Mode.NIGHT not in self.circuit.config.modes:
            return None
        return EFFECT_NIGHT if self.circuit.mode is Mode.NIGHT else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.circuit.async_set_mode(self._requested_mode(kwargs))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.circuit.async_set_mode(Mode.OFF)

    @staticmethod
    def _requested_mode(kwargs: dict[str, Any]) -> Mode:
        if kwargs.get(ATTR_EFFECT) == EFFECT_NIGHT:
            return Mode.NIGHT
        brightness = kwargs.get(ATTR_BRIGHTNESS)
        if (
            brightness is not None
            and brightness * 100 / 255 <= NIGHT_BRIGHTNESS_LIMIT_PCT
        ):
            return Mode.NIGHT
        return Mode.ON
