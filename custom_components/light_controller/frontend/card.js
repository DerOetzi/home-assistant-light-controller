/*
 * Light Controller area card.
 *
 * Takes one area and shows every light circuit in it: mode buttons, lock
 * state with unlock, motion and who switched last. Circuits are found via the
 * entity registry (platform + translation_key), never by entity_id patterns.
 */

import { DOMAIN, EDITOR_TAG, MODE_ICONS, SOURCE_ICONS } from "./const.js";
import {
  circuitsForArea,
  lockStatus,
  modeButtons,
  normalizeConfig,
  shortName,
  signature,
  sourceText,
} from "./model.js";
import { CARD_STYLES } from "./card-styles.js";
import { t } from "./translations.js";

const escape = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

export class LightControllerCard extends HTMLElement {
  static getConfigElement() {
    return document.createElement(EDITOR_TAG);
  }

  static getStubConfig(hass) {
    const area = Object.values(hass?.areas ?? {})[0];
    return { area: area?.area_id ?? "" };
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._expanded = false;
    this._signature = "";
    this.shadowRoot.addEventListener("click", (ev) => this._onClick(ev));
  }

  setConfig(config) {
    // Tolerant of a missing area: the editor starts without one.
    this._config = normalizeConfig(config ?? {});
    this._signature = "";
    if (this._hass) this._render();
  }

  getCardSize() {
    return 1 + 2 * this._circuits().length;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  _circuits() {
    if (!this._hass) return [];
    return circuitsForArea(this._hass, this._config.area, this._config.circuits).filter(
      (circuit) => !circuit.hidden
    );
  }

  _title() {
    if (this._config.title) return this._config.title;
    const area = this._hass.areas?.[this._config.area];
    return area?.name ?? t(this._hass, "default_title");
  }

  _render() {
    if (!this._hass || !this._config) return;
    const circuits = this._circuits();
    const sig = `${this._expanded}#${this._config.area}#${signature(this._hass, circuits)}`;
    if (sig === this._signature) return;
    this._signature = sig;

    const anyOn = circuits.some(({ entity }) => this._hass.states[entity]?.state === "on");
    const icon = this._config.icon || (anyOn ? "mdi:lightbulb-group" : "mdi:lightbulb-group-off-outline");
    let body;
    if (!this._config.area) body = `<div class="notice">${escape(t(this._hass, "no_area"))}</div>`;
    else if (!circuits.length) body = `<div class="notice">${escape(t(this._hass, "no_circuits"))}</div>`;
    // A lone circuit is named by the card title already.
    else body = circuits.map((circuit) => this._circuitHtml(circuit, circuits.length > 1)).join("");

    this.shadowRoot.innerHTML = `
      <style>${CARD_STYLES}</style>
      <ha-card>
        <div class="header" data-action="toggle">
          <div class="icon ${anyOn ? "on" : ""}"><ha-icon icon="${escape(icon)}"></ha-icon></div>
          <div class="title">${escape(this._title())}</div>
          <ha-icon class="chevron" icon="${this._expanded ? "mdi:chevron-up" : "mdi:chevron-down"}"></ha-icon>
        </div>
        ${body}
      </ha-card>`;
  }

  _circuitHtml({ entity, name }, showName = true) {
    const hass = this._hass;
    const stateObj = hass.states[entity];
    const buttons = modeButtons(hass, stateObj)
      .map(
        (b) => `<button class="mode ${b.mode} ${b.active ? "active" : ""}"
            data-action="mode" data-entity="${escape(entity)}" data-mode="${b.mode}"
            title="${escape(b.label)}"><ha-icon icon="${MODE_ICONS[b.mode]}"></ha-icon><span>${escape(b.label)}</span></button>`
      )
      .join("");
    const attrs = stateObj?.attributes ?? {};
    const lock = lockStatus(hass, stateObj);
    const status = [];
    if (attrs.motion_sensors) {
      status.push(
        `<span class="motion ${attrs.motion ? "active" : ""}" title="${escape(t(hass, "motion"))}">
           <ha-icon icon="${attrs.motion ? "mdi:motion-sensor" : "mdi:motion-sensor-off"}"></ha-icon></span>`
      );
    }
    if (lock) {
      status.push(`<span class="${lock.locked ? "locked" : ""}">${escape(lock.text)}</span>`);
    }
    const source = sourceText(hass, stateObj);
    if (source) {
      status.push(
        `<span><ha-icon icon="${SOURCE_ICONS[attrs.source] ?? "mdi:information-outline"}"></ha-icon>${escape(
          t(hass, "last_source", { source })
        )}</span>`
      );
    }
    const unlock = lock?.locked && !lock.held
      ? `<button class="unlock" data-action="unlock" data-entity="${escape(entity)}">
           <ha-icon icon="mdi:lock-open-variant"></ha-icon><span>${escape(t(hass, "unlock"))}</span></button>`
      : "";
    return `
      <div class="circuit">
        ${showName ? `<div class="name">${escape(name)}</div>` : ""}
        <div class="buttons">${unlock}${buttons}</div>
        <div class="status">${status.join("")}</div>
        ${this._expanded ? this._detailsHtml(attrs) : ""}
      </div>`;
  }

  _detailsHtml(attrs) {
    const hass = this._hass;
    const list = (ids) =>
      (ids ?? [])
        .map((id) => {
          const on = hass.states[id]?.state === "on";
          return `<span class="${on ? "on" : ""}">${escape(shortName(hass, id))}</span>`;
        })
        .join(", ");
    const rows = [];
    if (attrs.lux_sensor) {
      const value = hass.states[attrs.lux_sensor]?.state ?? "–";
      rows.push([
        t(hass, "detail_lux"),
        escape(t(hass, "detail_lux_value", { value, threshold: attrs.lux_threshold })),
      ]);
    }
    if (attrs.motion_sensors?.length) rows.push([t(hass, "detail_motion_sensors"), list(attrs.motion_sensors)]);
    if (attrs.targets?.length) rows.push([t(hass, "detail_targets"), list(attrs.targets)]);
    if (attrs.switches?.length) {
      rows.push([
        t(hass, "detail_switches"),
        attrs.switches.map((id) => escape(shortName(hass, id))).join(", "),
      ]);
    }
    if (!rows.length) return "";
    return `<div class="details">${rows
      .map(([label, value]) => `<span>${escape(label)}</span><span>${value}</span>`)
      .join("")}</div>`;
  }

  _onClick(ev) {
    const target = ev.composedPath().find((el) => el.dataset?.action);
    if (!target) return;
    const { action, entity, mode } = target.dataset;
    if (action === "toggle") {
      this._expanded = !this._expanded;
      this._signature = "";
      this._render();
    } else if (action === "mode") {
      this._hass.callService(DOMAIN, "set_mode", { entity_id: entity, mode });
    } else if (action === "unlock") {
      this._hass.callService(DOMAIN, "unlock", { entity_id: entity });
    }
  }
}
