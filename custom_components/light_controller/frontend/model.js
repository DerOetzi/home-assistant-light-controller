// DOM-free logic of the area card: finding circuits, buttons, status lines.
// Kept apart from the element so the tests can run it in a plain JS engine.

import { CIRCUIT_KEY, DOMAIN, MODE_ORDER } from "./const.js";
import { t } from "./translations.js";

// Circuits of one area: the circuit entities of this integration whose entity
// or device sits in the area. Config order first, the rest by name.
export function circuitsForArea(hass, areaId, configured) {
  if (!hass || !areaId) return [];
  const entities = hass.entities ?? {};
  const devices = hass.devices ?? {};
  const found = Object.values(entities).filter((entry) => {
    if (entry.platform !== DOMAIN || entry.translation_key !== CIRCUIT_KEY) return false;
    const area = entry.area_id ?? devices[entry.device_id]?.area_id;
    return area === areaId && hass.states[entry.entity_id] !== undefined;
  });
  const order = (configured ?? []).map((item) => item.entity);
  const rank = (entityId) => {
    const index = order.indexOf(entityId);
    return index === -1 ? order.length : index;
  };
  return found
    .map((entry) => {
      const settings = (configured ?? []).find((item) => item.entity === entry.entity_id) ?? {};
      return {
        entity: entry.entity_id,
        name: settings.name || circuitName(hass, entry.entity_id),
        hidden: Boolean(settings.hidden),
      };
    })
    .sort((a, b) => rank(a.entity) - rank(b.entity) || a.name.localeCompare(b.name));
}

export function circuitName(hass, entityId) {
  const state = hass.states[entityId];
  const entry = hass.entities?.[entityId];
  const device = entry ? hass.devices?.[entry.device_id] : undefined;
  return (
    device?.name_by_user ||
    device?.name ||
    state?.attributes?.friendly_name ||
    entityId
  );
}

// One button per mode the circuit knows, in a fixed order.
export function modeButtons(hass, stateObj) {
  const modes = stateObj?.attributes?.modes ?? ["on", "off"];
  const current = stateObj?.attributes?.mode;
  return MODE_ORDER.filter((mode) => modes.includes(mode)).map((mode) => ({
    mode,
    label: t(hass, `mode_${mode}`),
    active: mode === current,
  }));
}

export function formatTime(hass, iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  return `${hours}:${minutes}`;
}

// Automatic / locked line of a motion circuit; null for circuits without lock.
export function lockStatus(hass, stateObj) {
  const attrs = stateObj?.attributes ?? {};
  if (attrs.held) {
    const name = attrs.hold_entity ? shortName(hass, attrs.hold_entity) : "";
    return { locked: true, held: true, text: t(hass, "status_held", { name }).trim() };
  }
  if (!attrs.lock) return null;
  if (attrs.locked_until) {
    return {
      locked: true,
      text: t(hass, "status_locked_until", { time: formatTime(hass, attrs.locked_until) }),
    };
  }
  return { locked: false, text: t(hass, "status_automatic") };
}

export function sourceText(hass, stateObj) {
  const attrs = stateObj?.attributes ?? {};
  const source = attrs.source;
  if (!source) return "";
  if (source === "switch") {
    const entity = attrs.source_entity;
    const name = entity ? shortName(hass, entity) : "";
    return t(hass, "source_switch", { name }).trim();
  }
  return t(hass, `source_${source}`);
}

// Friendly name without the trailing "Action" Zigbee2MQTT adds to events.
export function shortName(hass, entityId) {
  const name = hass.states[entityId]?.attributes?.friendly_name ?? entityId;
  return name.replace(/\s+action$/i, "");
}

// A string that changes whenever anything the card shows changes; the card
// re-renders only then.
export function signature(hass, circuits) {
  const parts = circuits.map(({ entity }) => {
    const state = hass.states[entity];
    const attrs = state?.attributes ?? {};
    const related = [
      ...(attrs.targets ?? []),
      ...(attrs.motion_sensors ?? []),
      attrs.lux_sensor,
    ]
      .filter(Boolean)
      .map((id) => hass.states[id]?.state);
    return [state?.state, state?.last_updated, related.join(",")].join("|");
  });
  return `${languageOf(hass)}#${parts.join(";")}`;
}

function languageOf(hass) {
  return hass?.locale?.language ?? "en";
}

export function normalizeConfig(config) {
  const circuits = Array.isArray(config?.circuits)
    ? config.circuits
        .filter((item) => item && typeof item.entity === "string")
        .map((item) => {
          const clean = { entity: item.entity };
          if (item.name) clean.name = item.name;
          if (item.hidden) clean.hidden = true;
          return clean;
        })
    : [];
  const result = { ...(config ?? {}) };
  if (circuits.length) result.circuits = circuits;
  else delete result.circuits;
  return result;
}
