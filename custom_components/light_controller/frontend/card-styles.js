// Styles of the area card. Theme variables only, so it follows the theme.

export const CARD_STYLES = `
  ha-card { padding: 12px 16px 8px; }
  .header { display: flex; align-items: center; gap: 12px; cursor: pointer; }
  .header .icon {
    --mdc-icon-size: 24px;
    width: 40px; height: 40px; border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    background: var(--secondary-background-color);
    color: var(--secondary-text-color);
  }
  .header .icon.on {
    background: color-mix(in srgb, var(--state-light-active-color, #ff9800) 20%, transparent);
    color: var(--state-light-active-color, #ff9800);
  }
  .header .title { flex: 1; font-size: 1.1em; font-weight: 500; }
  .header .chevron { color: var(--secondary-text-color); }
  .notice { color: var(--secondary-text-color); padding: 8px 0; }

  .circuit { padding: 10px 0 6px; border-top: 1px solid var(--divider-color); }
  .circuit:first-of-type { border-top: none; }
  .row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .name { flex: 1 1 120px; font-weight: 500; }
  .modes { display: flex; gap: 6px; }
  button.mode, button.unlock {
    display: inline-flex; align-items: center; gap: 4px;
    border: 1px solid var(--divider-color); border-radius: 18px;
    padding: 6px 12px; font: inherit; cursor: pointer;
    background: var(--card-background-color); color: var(--primary-text-color);
  }
  button.mode ha-icon, button.unlock ha-icon { --mdc-icon-size: 18px; }
  button.mode.active.on {
    background: var(--state-light-active-color, #ff9800); border-color: transparent;
    color: var(--text-primary-color, #fff);
  }
  button.mode.active.night {
    background: var(--accent-color, #3f51b5); border-color: transparent;
    color: var(--text-primary-color, #fff);
  }
  button.mode.active.off {
    background: var(--secondary-background-color); border-color: transparent;
  }
  button.unlock {
    background: var(--warning-color, #ff9800); border-color: transparent;
    color: var(--text-primary-color, #fff);
  }
  .status {
    display: flex; align-items: center; gap: 6px; flex-wrap: wrap;
    margin-top: 4px; font-size: 0.85em; color: var(--secondary-text-color);
  }
  .status ha-icon { --mdc-icon-size: 16px; }
  .status .motion.active { color: var(--state-active-color, var(--primary-color)); }
  .status .locked { color: var(--warning-color, #ff9800); }
  .details {
    margin-top: 6px; font-size: 0.85em; color: var(--secondary-text-color);
    display: grid; grid-template-columns: max-content 1fr; gap: 2px 12px;
  }
  .details .on { color: var(--primary-text-color); }
`;
