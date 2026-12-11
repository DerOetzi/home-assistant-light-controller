// Styles of the area card. Mode colours come from the theme variables
// --color-light-on / -night / -off and --color-button-automatic when the
// installation defines them, with the same gradients as fallback.

export const CARD_STYLES = `
  :host {
    --lc-on: var(--color-light-on, linear-gradient(to bottom right, #ffcc00 10%, #ff9900 80%));
    --lc-on-label: var(--color-light-on-label, #060606);
    --lc-night: var(--color-light-night, linear-gradient(to bottom right, #33ccff 30%, #ffffff 90%));
    --lc-night-label: var(--color-light-night-label, #060606);
    --lc-off: var(--color-light-off, linear-gradient(to bottom right, #ffff99 20%, #ffffff 95%));
    --lc-off-label: var(--color-light-off-label, #060606);
    --lc-unlock: var(--color-button-automatic, linear-gradient(to bottom right, #cc6699 10%, #ff00ff 90%));
    --lc-radius: var(--feature-border-radius, 12px);
  }
  ha-card { padding: 12px; }
  .header { display: flex; align-items: center; gap: 12px; cursor: pointer; padding: 0 4px; }
  .header .icon {
    --mdc-icon-size: 24px;
    width: 36px; height: 36px; border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    color: var(--secondary-text-color);
  }
  .header .icon.on { color: var(--state-light-active-color, #ff9800); }
  .header .title { flex: 1; font-size: 1em; font-weight: 500; }
  .header .chevron { color: var(--secondary-text-color); }
  .notice { color: var(--secondary-text-color); padding: 8px 4px; }

  .circuit { margin-top: 10px; }
  .name { font-size: 0.85em; font-weight: 500; color: var(--secondary-text-color); margin: 0 4px 4px; }
  .buttons {
    display: flex; gap: 4px; padding: 0;
    border-radius: var(--lc-radius);
    background: color-mix(in srgb, var(--primary-background-color, #111) 70%, transparent);
  }
  .buttons button {
    flex: 1 1 0; min-width: 0; height: 42px;
    display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 1px;
    border: none; border-radius: var(--lc-radius);
    background: transparent; color: var(--primary-text-color);
    font: inherit; font-size: 0.75em; font-weight: 600; cursor: pointer;
    -webkit-tap-highlight-color: transparent;
  }
  .buttons button ha-icon { --mdc-icon-size: 18px; }
  .buttons button span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
  .buttons button.active.on { background: var(--lc-on); color: var(--lc-on-label); }
  .buttons button.active.night { background: var(--lc-night); color: var(--lc-night-label); }
  .buttons button.active.off { background: var(--lc-off); color: var(--lc-off-label); }
  .buttons button.unlock { background: var(--lc-unlock); color: #fff; }

  .status {
    display: flex; align-items: center; gap: 6px; flex-wrap: wrap;
    margin: 4px 4px 0; font-size: 0.75em; color: var(--secondary-text-color);
  }
  .status:empty { display: none; }
  .status ha-icon { --mdc-icon-size: 14px; }
  .status .motion.active { color: var(--state-active-color, var(--primary-color)); }
  .status .locked { color: var(--warning-color, #ff9800); }
  .details {
    margin: 6px 4px 0; font-size: 0.8em; color: var(--secondary-text-color);
    display: grid; grid-template-columns: max-content 1fr; gap: 2px 12px;
  }
  .details .on { color: var(--primary-text-color); }
`;
