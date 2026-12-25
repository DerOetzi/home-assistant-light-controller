// Shared constants of the light controller cards.

export const DOMAIN = "light_controller";
export const CARD_TAG = "light-controller-card";
export const EDITOR_TAG = "light-controller-card-editor";

// translation_key of a circuit's own entity (light or switch).
export const CIRCUIT_KEY = "circuit";

export const MODE_ORDER = ["on", "night", "off"];

export const MODE_ICONS = {
  on: "mdi:lightbulb-on",
  night: "mdi:weather-night",
  off: "mdi:lightbulb-off-outline",
};

export const SOURCE_ICONS = {
  motion: "mdi:motion-sensor",
  manual: "mdi:gesture-tap",
  switch: "mdi:light-switch",
  external: "mdi:swap-horizontal",
  coupled: "mdi:link-variant",
  hold: "mdi:pin",
  restored: "mdi:restore",
};
