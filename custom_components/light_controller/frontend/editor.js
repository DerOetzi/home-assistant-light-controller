// Visual editor of the area card: area, title, icon, and per circuit a
// label, hide flag and position.

import { circuitsForArea, normalizeConfig } from "./model.js";
import { t } from "./translations.js";

const BASE_SCHEMA = [
  { name: "area", required: true, selector: { area: {} } },
  { name: "title", selector: { text: {} } },
  { name: "icon", selector: { icon: {} } },
];

const CIRCUIT_SCHEMA = [
  { name: "name", selector: { text: {} } },
  { name: "hidden", selector: { boolean: {} } },
];

const LABEL_KEYS = {
  area: "editor_area",
  title: "editor_title",
  icon: "editor_icon",
  name: "editor_name",
  hidden: "editor_hidden",
};

// Moves one circuit up or down; every circuit of the area gets an explicit
// entry so the order is stored completely.
export function moveCircuit(circuits, index, delta) {
  const list = circuits.map(({ entity, name, hidden }) => {
    const item = { entity };
    if (name) item.name = name;
    if (hidden) item.hidden = true;
    return item;
  });
  const target = index + delta;
  if (target < 0 || target >= list.length) return list;
  const [moved] = list.splice(index, 1);
  list.splice(target, 0, moved);
  return list;
}

export class LightControllerCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
  }

  setConfig(config) {
    this._config = normalizeConfig(config ?? {});
    this._render();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this._render();
    else this.shadowRoot.querySelectorAll("ha-form").forEach((form) => (form.hass = hass));
  }

  // Re-render only when the structure changes (area, order): rebuilding while
  // a label is typed would take the focus out of the field.
  _emit(config, rerender = false) {
    this._config = normalizeConfig(config);
    this.dispatchEvent(
      new CustomEvent("config-changed", {
        detail: { config: this._config },
        bubbles: true,
        composed: true,
      })
    );
    if (rerender) this._render();
  }

  _label = (field) => t(this._hass, LABEL_KEYS[field.name] ?? field.name);

  // Circuits as stored, with names left empty unless the user set one, so a
  // device rename still shows through.
  _storedCircuits() {
    const configured = this._config.circuits ?? [];
    return circuitsForArea(this._hass, this._config.area, configured).map((circuit) => {
      const own = configured.find((item) => item.entity === circuit.entity) ?? {};
      return { entity: circuit.entity, name: own.name ?? "", hidden: Boolean(own.hidden), shown: circuit.name };
    });
  }

  _render() {
    if (!this._hass || !this._config) return;
    const root = this.shadowRoot;
    root.innerHTML = `
      <style>
        .circuits { margin-top: 16px; }
        .circuit { display: flex; align-items: center; gap: 4px; margin-top: 8px; }
        .circuit ha-form { flex: 1; }
        h4 { margin: 0; }
      </style>
      <ha-form id="base"></ha-form>
      <div class="circuits"></div>`;
    const base = root.getElementById("base");
    base.hass = this._hass;
    base.schema = BASE_SCHEMA;
    base.data = this._config;
    base.computeLabel = this._label;
    base.addEventListener("value-changed", (ev) => {
      const value = { ...this._config, ...ev.detail.value };
      const areaChanged = value.area !== this._config.area;
      if (areaChanged) delete value.circuits;
      this._emit(value, areaChanged);
    });

    const circuits = this._storedCircuits();
    const container = root.querySelector(".circuits");
    if (!circuits.length) return;
    const heading = document.createElement("h4");
    heading.textContent = t(this._hass, "editor_circuits");
    container.append(heading);
    circuits.forEach((circuit, index) => {
      const row = document.createElement("div");
      row.className = "circuit";
      const form = document.createElement("ha-form");
      form.hass = this._hass;
      form.schema = CIRCUIT_SCHEMA;
      form.data = { name: circuit.name, hidden: circuit.hidden };
      form.computeLabel = (field) =>
        field.name === "name" ? `${this._label(field)} (${circuit.shown})` : this._label(field);
      form.addEventListener("value-changed", (ev) => {
        const list = moveCircuit(this._storedCircuits(), index, 0);
        list[index] = { entity: circuit.entity, ...ev.detail.value };
        this._emit({ ...this._config, circuits: list });
      });
      row.append(form, this._moveButton(circuits, index, -1), this._moveButton(circuits, index, 1));
      container.append(row);
    });
  }

  _moveButton(circuits, index, delta) {
    const button = document.createElement("ha-icon-button");
    button.label = t(this._hass, delta < 0 ? "editor_up" : "editor_down");
    button.disabled = index + delta < 0 || index + delta >= circuits.length;
    const icon = document.createElement("ha-icon");
    icon.icon = delta < 0 ? "mdi:arrow-up" : "mdi:arrow-down";
    button.append(icon);
    button.addEventListener("click", () =>
      this._emit({ ...this._config, circuits: moveCircuit(circuits, index, delta) }, true)
    );
    return button;
  }
}
