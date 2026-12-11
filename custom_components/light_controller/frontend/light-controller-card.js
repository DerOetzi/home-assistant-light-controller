/*
 * Entry point of the Light Controller Lovelace cards.
 *
 * Registers the custom elements and announces the cards to the card picker.
 * Vanilla ES modules on purpose: this repo has no JS build tooling.
 */

import { CARD_TAG, EDITOR_TAG } from "./const.js";
import { LightControllerCard } from "./card.js";
import { LightControllerCardEditor } from "./editor.js";
import { TRANSLATIONS } from "./translations.js";

if (!customElements.get(CARD_TAG)) {
  customElements.define(CARD_TAG, LightControllerCard);
  customElements.define(EDITOR_TAG, LightControllerCardEditor);
}

window.customCards = window.customCards ?? [];
window.customCards.push({
  type: CARD_TAG,
  // Read once at load time, before any hass: English is the neutral choice.
  name: TRANSLATIONS.en.card_name,
  description: TRANSLATIONS.en.card_description,
  preview: true,
  documentationURL: "https://github.com/DerOetzi/home-assistant-light-controller",
});

console.info(`%c ${CARD_TAG} %c loaded`, "color: white; background: #f9a825", "");
