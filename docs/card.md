# Lovelace card

`custom:light-controller-card` shows every light circuit of one area: mode
buttons, lock state with an unlock button, motion and who switched last.
Circuits are found through the entity registry, so a new circuit in the area
shows up without editing the card.

The card ships with the integration and is registered automatically; no
dashboard resource is needed.

```yaml
type: custom:light-controller-card
area: katharinas_zimmer        # required
title: Katharina               # optional, defaults to the area name
icon: mdi:lightbulb-group      # optional
circuits:                      # optional: order, labels, hidden circuits
  - entity: light.deckenlicht
    name: Decke
  - entity: switch.nachtlicht
    hidden: true
```

The visual editor writes `circuits` for you: label and hide flag per circuit,
arrows to change the order.

## What you see

- **Header**: icon (lit while any circuit is on) and title. Tapping it shows
  or hides the details.
- **Per circuit**: its name and one button per mode it knows (On, Night,
  Off). The active mode is highlighted; tapping a button calls
  `light_controller.set_mode`, which locks motion control like any manual
  switching.
- **Status line**: motion indicator and "Automatic" or "Locked until hh:mm"
  for circuits with motion control, an **Unlock** button while locked, and
  who switched last (motion, by hand, a named wall switch, switched
  elsewhere).
- **Details** (expanded): illuminance against the threshold, motion
  sensors, the lights of the circuit and the bound wall switches; whatever is
  on is highlighted.

## Colours

The mode buttons use the theme variables `--color-light-on`,
`--color-light-night`, `--color-light-off` (each with a `-label` variant for
the text of the active button) and `--color-button-automatic` for Unlock.
Without them the card falls back to built-in gradients.
