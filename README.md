# Light Controller

Home Assistant custom integration that turns a set of lights and switches into
one **light circuit** with modes (On / Night / Off), optional motion control
with a manual-override lock, wall switch bindings and a Lovelace card.

Status: in development.

## Concepts

- **Circuit**: one subentry of the integration, one device. Its targets
  (lights and switches, mixed) are always switched together.
- **Main circuit** → `light` entity. Voice assistants reach it with
  "light on in <area>". Night mode is the light effect `night`; dimming to 30 %
  or less also selects night.
- **Secondary circuit** (night light, decoration) → `switch` entity: reachable
  by name, but not by area-wide light commands.
- **Motion control**: motion sensors, illuminance threshold, run-on time,
  night mode from a house-wide entity. Any switching that does not come from
  motion locks motion control for a while; absence releases all locks.
- **Hold entity** (optional, per circuit): while it is on, the circuit is on
  at full light (illuminance and night mode ignored) and motion, lock expiry
  and absence cannot switch it off. Switching off by hand still works until
  the entity turns on again. When it turns off, motion decides.
- **Wall switches**: event entities bound per circuit, each event type mapped
  to on, night, off, toggle or release lock.

## Services

- `light_controller.set_mode`: `mode` on / night / off, `lock` (default true;
  false releases an existing lock instead).
- `light_controller.unlock`: hand the circuit back to motion control.

See [docs/card.md](docs/card.md) for the card.
