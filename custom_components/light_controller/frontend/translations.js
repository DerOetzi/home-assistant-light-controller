// UI strings for the cards and the editor.
//
// English is the source of truth and the fallback: a key missing from a
// translation falls back to English, a key missing everywhere renders as the
// key itself.
export const TRANSLATIONS = {
  en: {
    card_name: "Light Controller",
    card_description: "All light circuits of one area with their modes, lock and motion.",
    default_title: "Light",
    no_area: "Choose an area in the card editor.",
    no_circuits: "No light circuit in this area.",

    mode_on: "On",
    mode_night: "Night",
    mode_off: "Off",

    status_automatic: "Automatic",
    status_locked_until: "Locked until {time}",
    status_held: "On while {name}",
    unlock: "Unlock",
    motion: "Motion",

    source_motion: "Motion",
    source_manual: "By hand",
    source_switch: "Switch {name}",
    source_external: "Switched elsewhere",
    source_coupled: "Coupled circuit",
    source_hold: "Held on",
    source_restored: "After restart",
    last_source: "Last: {source}",

    detail_lux: "Illuminance",
    detail_lux_value: "{value} lx (dark up to {threshold} lx)",
    detail_motion_sensors: "Motion sensors",
    detail_targets: "Lights",
    detail_switches: "Switches",

    editor_area: "Area",
    editor_title: "Title (optional)",
    editor_icon: "Icon (optional)",
    editor_circuits: "Circuits",
    editor_name: "Label",
    editor_hidden: "Hide",
    editor_up: "Move up",
    editor_down: "Move down",
  },
  de: {
    card_name: "Lichtsteuerung",
    card_description: "Alle Lichtkreise eines Bereichs mit Modus, Sperre und Bewegung.",
    default_title: "Licht",
    no_area: "Im Karteneditor einen Bereich wählen.",
    no_circuits: "Kein Lichtkreis in diesem Bereich.",

    mode_on: "An",
    mode_night: "Nacht",
    mode_off: "Aus",

    status_automatic: "Automatik",
    status_locked_until: "Gesperrt bis {time}",
    status_held: "An, solange {name}",
    unlock: "Entsperren",
    motion: "Bewegung",

    source_motion: "Bewegung",
    source_manual: "Von Hand",
    source_switch: "Taster {name}",
    source_external: "Anderswo geschaltet",
    source_coupled: "Gekoppelter Kreis",
    source_hold: "Dauerhaft an",
    source_restored: "Nach Neustart",
    last_source: "Zuletzt: {source}",

    detail_lux: "Helligkeit",
    detail_lux_value: "{value} lx (dunkel bis {threshold} lx)",
    detail_motion_sensors: "Bewegungsmelder",
    detail_targets: "Leuchten",
    detail_switches: "Taster",

    editor_area: "Bereich",
    editor_title: "Titel (optional)",
    editor_icon: "Icon (optional)",
    editor_circuits: "Lichtkreise",
    editor_name: "Beschriftung",
    editor_hidden: "Ausblenden",
    editor_up: "Nach oben",
    editor_down: "Nach unten",
  },
};

export function languageOf(hass) {
  const language = hass?.locale?.language ?? hass?.language ?? "en";
  return language.split("-")[0];
}

export function t(hass, key, vars) {
  const table = TRANSLATIONS[languageOf(hass)] ?? TRANSLATIONS.en;
  let text = table[key] ?? TRANSLATIONS.en[key] ?? key;
  for (const [name, value] of Object.entries(vars ?? {})) {
    text = text.replace(`{${name}}`, String(value));
  }
  return text;
}
