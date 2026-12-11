"""Logic tests for the shipped Lovelace card, executed in a real JS engine.

The card is plain ES modules without build tooling. QuickJS has no module
resolver, so the harness flattens the modules the way a bundler would: strip
the import lines, drop the `export` keywords, concatenate in dependency order.
Only DOM-free helpers are exercised.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

quickjs = pytest.importorskip("quickjs")

from custom_components.light_controller import frontend

_FRONTEND_DIR = Path(frontend._FRONTEND_DIR)

_MODULES = [
    "const.js",
    "translations.js",
    "model.js",
    "card-styles.js",
    "card.js",
    "editor.js",
]

_IMPORT_RE = re.compile(
    r"^import\s+(?:(?P<names>\{[^}]*\})\s+from\s+)?[\"'](?P<source>[^\"']+)[\"'];\s*$",
    re.MULTILINE | re.DOTALL,
)

_DOM_STUBS = """
var window = globalThis;
var console = { info: function(){}, warn: function(){}, error: function(){} };
var customElements = { define: function(){}, get: function(){} };
var document = { createElement: function(){ return {}; } };
var HTMLElement = function(){};
HTMLElement.prototype = {};
var CustomEvent = function(){};
"""

HASS = {
    "locale": {"language": "de"},
    "areas": {
        "katharinas_zimmer": {
            "area_id": "katharinas_zimmer",
            "name": "Katharinas Zimmer",
        }
    },
    "devices": {
        "dev_decke": {"name": "Deckenlicht", "area_id": "katharinas_zimmer"},
        "dev_nacht": {"name": "Nachtlicht", "area_id": "katharinas_zimmer"},
        "dev_flur": {"name": "Flur DG", "area_id": "flur_dg"},
    },
    "entities": {
        "light.deckenlicht": {
            "entity_id": "light.deckenlicht",
            "platform": "light_controller",
            "translation_key": "circuit",
            "device_id": "dev_decke",
        },
        "switch.nachtlicht": {
            "entity_id": "switch.nachtlicht",
            "platform": "light_controller",
            "translation_key": "circuit",
            "device_id": "dev_nacht",
        },
        "switch.nachtlicht_motion_locked": {
            "entity_id": "switch.nachtlicht_motion_locked",
            "platform": "light_controller",
            "translation_key": "lock",
            "device_id": "dev_nacht",
        },
        "light.flur_dg": {
            "entity_id": "light.flur_dg",
            "platform": "light_controller",
            "translation_key": "circuit",
            "device_id": "dev_flur",
        },
    },
    "states": {
        "light.deckenlicht": {
            "state": "on",
            "attributes": {"mode": "on", "modes": ["on", "off"], "source": "manual"},
        },
        "switch.nachtlicht": {
            "state": "off",
            "attributes": {"mode": "off", "modes": ["night", "off"]},
        },
        "switch.nachtlicht_motion_locked": {"state": "off", "attributes": {}},
        "light.flur_dg": {
            "state": "on",
            "attributes": {
                "mode": "night",
                "modes": ["on", "night", "off"],
                "lock": True,
                "locked_until": "2026-12-10T21:05:00",
                "source": "switch",
                "source_entity": "event.schalter_schlafzimmerkirsten_action",
            },
        },
        "event.schalter_schlafzimmerkirsten_action": {
            "state": "x",
            "attributes": {"friendly_name": "Schalter Schlafzimmer Kirsten Action"},
        },
    },
}


def _flatten(source: str) -> str:
    without_imports = _IMPORT_RE.sub("", source)
    return re.sub(r"^export\s+", "", without_imports, flags=re.MULTILINE)


@pytest.fixture(scope="module")
def ctx() -> quickjs.Context:
    context = quickjs.Context()
    context.eval(_DOM_STUBS)
    for name in _MODULES:
        context.eval(_flatten((_FRONTEND_DIR / name).read_text(encoding="utf-8")))
    context.eval(f"var HASS = {json.dumps(HASS)};")
    return context


def _json(ctx, expression: str):
    return json.loads(ctx.eval(f"JSON.stringify({expression})"))


def _exports_of(path: Path) -> set[str]:
    return set(
        re.findall(
            r"^export\s+(?:const|class|function)\s+(\w+)",
            path.read_text(encoding="utf-8"),
            re.MULTILINE,
        )
    )


def test_every_import_resolves_to_an_exported_symbol() -> None:
    problems = []
    for path in sorted(_FRONTEND_DIR.glob("*.js")):
        for match in _IMPORT_RE.finditer(path.read_text(encoding="utf-8")):
            source = match.group("source")
            names = {
                n.strip()
                for n in (match.group("names") or "").strip("{} \n").split(",")
                if n.strip()
            }
            target = _FRONTEND_DIR / source.removeprefix("./")
            if not target.is_file():
                problems.append(f"{path.name}: missing file {source}")
            elif missing := names - _exports_of(target):
                problems.append(f"{path.name}: {source} lacks {sorted(missing)}")
    assert not problems, "\n".join(problems)


def test_flatten_order_covers_every_module() -> None:
    on_disk = {p.name for p in _FRONTEND_DIR.glob("*.js")}
    assert on_disk == set(_MODULES) | {frontend.CARD_FILENAME}


def test_translations_cover_the_same_keys(ctx) -> None:
    assert set(_json(ctx, "Object.keys(TRANSLATIONS.en)")) == set(
        _json(ctx, "Object.keys(TRANSLATIONS.de)")
    )


def test_circuits_of_area_via_device_and_order(ctx) -> None:
    found = _json(ctx, 'circuitsForArea(HASS, "katharinas_zimmer", [])')
    assert [c["entity"] for c in found] == ["light.deckenlicht", "switch.nachtlicht"]
    ordered = _json(
        ctx,
        'circuitsForArea(HASS, "katharinas_zimmer",'
        ' [{entity: "switch.nachtlicht", name: "Nacht", hidden: true}])',
    )
    assert ordered[0] == {
        "entity": "switch.nachtlicht",
        "name": "Nacht",
        "hidden": True,
    }
    assert ordered[1]["name"] == "Deckenlicht"


def test_mode_buttons_follow_modes(ctx) -> None:
    buttons = _json(ctx, 'modeButtons(HASS, HASS.states["switch.nachtlicht"])')
    assert [(b["mode"], b["label"], b["active"]) for b in buttons] == [
        ("night", "Nacht", False),
        ("off", "Aus", True),
    ]


def test_lock_status_and_source(ctx) -> None:
    assert _json(ctx, 'lockStatus(HASS, HASS.states["light.deckenlicht"])') is None
    status = _json(ctx, 'lockStatus(HASS, HASS.states["light.flur_dg"])')
    assert status["locked"] is True
    assert status["text"].startswith("Gesperrt bis ")
    assert (
        _json(ctx, 'sourceText(HASS, HASS.states["light.flur_dg"])')
        == "Taster Schalter Schlafzimmer Kirsten"
    )
    assert (
        _json(ctx, 'sourceText(HASS, HASS.states["light.deckenlicht"])') == "Von Hand"
    )


def test_normalize_config_drops_empty_entries(ctx) -> None:
    config = _json(
        ctx,
        'normalizeConfig({area: "x", circuits: [{entity: "light.a", name: "", hidden: false}, {name: "kaputt"}]})',
    )
    assert config == {"area": "x", "circuits": [{"entity": "light.a"}]}
    assert _json(ctx, 'normalizeConfig({area: "x", circuits: []})') == {"area": "x"}


def test_move_circuit(ctx) -> None:
    moved = _json(
        ctx,
        'moveCircuit([{entity: "a", name: "A", shown: "A"}, {entity: "b", hidden: true}], 1, -1)',
    )
    assert moved == [{"entity": "b", "hidden": True}, {"entity": "a", "name": "A"}]
    edge = _json(ctx, 'moveCircuit([{entity: "a"}, {entity: "b"}], 0, -1)')
    assert edge == [{"entity": "a"}, {"entity": "b"}]
