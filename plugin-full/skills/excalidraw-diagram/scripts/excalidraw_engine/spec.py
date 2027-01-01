"""The graph description: a coordinate-free JSON object becomes both files.

This is the short path to a diagram, and deliberately not a second authoring
language: every key maps to one Scene call, so the JSON cannot drift away from the
Python API. A caller who wants control over the layout writes a generator instead.

    {
      "name": "auth_flow",              // output basename (else the file's)
      "title": "Auth flow",             // title() + label() subtitle
      "subtitle": "Left to right: ...",
      "direction": "LR",                // or "TB"
      "edge_style": "orthogonal",       // or "straight" (the default)
      "gap": 140,                       // px between two layers
      "seed": 7,                        // byte-stable re-runs
      "accent": "orange",               // the focal colour; fill "accent" uses it
      "takeaway": "...",                // the one line to remember, under the subtitle
      "purpose": "reference",           // or "decision", with "date": "2026-05-31"
      "values": {"port": {"file": "../docker-compose.yml",      // {{port}} in a text
                          "at": "services.api.ports.0"}},
      "roles": {"service": "blue"},     // colour = meaning, decoded by legend()
      "nodes": [{"id": "api", "label": "API gateway", "fill": "service",
                 "kind": "process", "sublabel": "api.py", "step": 1,
                 "link": "https://..."}],  // what a click opens
      "notes": [{"target": "api", "text": "why it is there"}],   // at most 2
      "edges": [{"src": "api", "dst": "auth", "label": "verify",
                 "dashed": false}],
      "groups": [{"label": "the service", "members": ["api", "auth"]}],
      "legend": true,                   // render the roles key
      "glossary": [["back edge", "an arrow returning to an earlier step"]],
      "details": {"api": {"nodes": [...], "edges": [...]}},  // a diagram the node opens
      "oversize": "..."                 // why a diagram past the node budget stays whole
    }
"""

import json
import os
import random
import sys
from urllib.parse import unquote

from . import recipe as recipes
from . import values
from .annotate import as_purpose
from .gates import Gates
from .levels import levels
from .pack import PackOptions
from .scene import Scene
from .split import advice
from .style import Font, Paint


# the type each list's entries must have, with its JSON name
_ENTRIES = {"nodes": (dict, "an object"), "edges": (dict, "an object"),
            "groups": (dict, "an object"), "notes": (dict, "an object"),
            "glossary": ((list, tuple), "a [term, meaning] list")}
# the type each of these values must have, with its JSON name; true and false are neither
_NUMBER = ((int, float, str), "a number")           # "140" is one
_COLOUR = ((str, Paint, type(None)), "a colour or a role")
_TYPES = {"gap": _NUMBER, "seed": (_NUMBER[0] + (type(None),), "a number"), "accent": _COLOUR}
_NODE_TYPES = {"fill": _COLOUR, "kind": (str, "a shape name"), "max_chars": _NUMBER,
               "step": (_NUMBER[0] + (type(None),), "a number"), "w": _NUMBER, "h": _NUMBER,
               "font": ((int, float, dict, Font, type(None)), "a size or an object")}
_FONT_TYPES = {"size": ((int, float, type(None)), "a number"), "color": _COLOUR,
               "align": ((str, type(None)), "a text")}
# what other graph formats call an edge's two ends
_ENDS = {"src": ("from", "source", "start"), "dst": ("to", "target", "end")}


def _check_ends(edge, place):
    """ValueError when `edge` lacks 'src' or 'dst', with the key it has in its place."""
    # implements: REQ-EXCALIDRAW-850
    missing = [end for end in _ENDS if end not in edge]
    if not missing:
        return
    renames = ["%r instead of %r" % (key, end) for end in missing
               for key in _ENDS[end] if key in edge][:2]
    raise ValueError("%s needs %s%s" % (place, " and ".join(map(repr, missing)),
                                        ": it has " + " and ".join(renames) if renames else ""))


def _check_types(holder, types, place):
    """ValueError naming `place` and the key when a value of `holder` is of the wrong type."""
    # implements: REQ-EXCALIDRAW-850
    for key, (kind, wanted) in types.items():
        value = holder.get(key)
        if key in holder and (isinstance(value, bool) or not isinstance(value, kind)):
            raise ValueError("%s%s must be %s, not %s"
                             % (place, key, wanted, json.dumps(value, default=repr)))


def _check_node(node, place):
    """ValueError when a value of `node`, or of its font, is of the wrong type."""
    _check_types(node, _NODE_TYPES, place + ".")
    for side in ("w", "h"):
        if side in node and not float(node[side]) > 0:
            raise ValueError("%s.%s must be more than 0, not %s" % (place, side, node[side]))
    font = node.get("font")
    if isinstance(font, dict):
        if set(font) - set(_FONT_TYPES):
            raise ValueError("%s.font: unknown key %r; it has size, color and align"
                             % (place, sorted(set(font) - set(_FONT_TYPES))[0]))
        _check_types(font, _FONT_TYPES, place + ".font.")


def _checked(spec, where):
    """`spec`'s nodes, edges and groups, or ValueError naming `where` and the entry."""
    if not isinstance(spec, dict):
        raise ValueError("%s must hold a JSON object, not a %s"
                         % (where, type(spec).__name__))
    nodes = spec.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        raise ValueError("%s needs a non-empty 'nodes' list" % where)
    for name, (kind, wanted) in _ENTRIES.items():
        entries = spec.get(name) or []
        if not isinstance(entries, (list, tuple)):
            raise ValueError("%s: '%s' must be a list" % (where, name))
        for i, entry in enumerate(entries):
            if not isinstance(entry, kind):
                raise ValueError("%s: %s[%d] must be %s, not %s"
                                 % (where, name, i, wanted, json.dumps(entry, default=repr)))
    for i, entry in enumerate(spec.get("glossary") or []):
        if len(entry) < 2:
            raise ValueError("%s: glossary[%d] needs a term and a meaning" % (where, i))
    edges, groups = spec.get("edges") or [], spec.get("groups") or []
    for i, edge in enumerate(edges):
        _check_ends(edge, "%s: edges[%d]" % (where, i))
    for i, group in enumerate(groups):
        if not isinstance(group.get("members") or [], (list, tuple)):
            raise ValueError("%s: groups[%d].members must be a list of node ids" % (where, i))
    if not isinstance(spec.get("roles") or {}, dict):
        raise ValueError("%s: 'roles' must be an object of name: colour" % where)
    _check_types(spec, _TYPES, where + ": ")
    roles = spec.get("roles") or {}
    _check_types(roles, dict.fromkeys(roles, _COLOUR), where + ": roles.")
    for i, node in enumerate(nodes):
        _check_node(node, "%s: nodes[%d]" % (where, i))
    if spec.get("purpose") is not None:
        try:
            as_purpose(spec["purpose"], spec.get("date"))
        except ValueError as exc:
            raise ValueError("%s: %s" % (where, exc))
    elif spec.get("date") is not None:
        raise ValueError("%s: a 'date' belongs to a 'purpose' of \"decision\"" % where)
    return nodes, edges, groups


def _heading(scene, spec, back=None):
    """The purpose, the title, the subtitle and the takeaway, stacked above whatever pack() drew
    highest: a group on the first row puts its frame label above y=0, where a
    fixed-height subtitle would sit on it. `back`, the (href, title) of the diagram this
    one details, is a line over them that opens it."""
    top = min(0.0, scene.bounds()[1])
    title, subtitle, takeaway = spec.get("title"), spec.get("subtitle"), spec.get("takeaway")
    lines = [line for line in (subtitle, takeaway) if line]
    more = 20 * str(subtitle or "").count("\n")         # a subtitle may take several lines
    y = top - 54 - 34 * (len(lines) - 1) - more
    head = y - 42 if lines else top - 60
    if title:
        scene.title(str(title), (40, head), font=30)
    above = head - 30
    if spec.get("purpose"):
        scene.purpose(spec["purpose"], (40, above), date=spec.get("date"))
        above -= 28
    if back:
        scene.link(scene.label("← " + " ".join(str(back[1]).split()), (40, above),
                               font=Font(16, "blue", "left")), back[0])
    if subtitle:
        scene.label(str(subtitle), (40, y), font=Font(16, align="left"))
        y += 34 + more
    if takeaway:
        scene.takeaway(str(takeaway), (40, y))


def _nodes(spec, where):
    return _checked(spec, where)[0]


def scene_from_spec(spec, out_dir, name=None, offline=None, svg=False, gates=None, recipe=None,
                    base=None):
    """Build and save a scene from a graph description held in memory, and one more for
    every graph its `details` hold.

    `name` overrides the description's own "name", `offline` the viewer's
    renderer (see `html_page`), and `svg=True` also writes the .svg. Saves with
    `gates`, by default `Gates.strict()` (every defect gate and the node budget at
    "error", the other design gates warning) with the description's own `oversize`, keeps
    `recipe` in the file (see recipe.py; by default a copy of the description), reads the
    files its `values` name relative to `base`, by default `out_dir`, and returns the (.excalidraw, .html) paths, plus the .svg's, the overview's first. Raises
    ValueError on a malformed description or a failed gate, and then writes nothing: a set
    is judged whole before its first file."""
    # implements: REQ-EXCALIDRAW-850
    # implements: REQ-EXCALIDRAW-865
    own = spec.get("name") if isinstance(spec, dict) else None
    if isinstance(spec, dict) and spec.get("seed") is None:
        spec = dict(spec, seed=random.randint(1, 2_000_000_000))    # so a rebuild looks the same
    whole = str(name or own or "diagram")
    _checked(spec, "the graph description")
    spec, copy = values.filled(spec, out_dir if base is None else base, out_dir,
                               "the graph description")
    built = [(level, _scene(level), gates or Gates.strict(oversize=level.spec.get("oversize")))
             for level in levels(spec, whole, "the graph description", _nodes)]
    for level, scene, _rules in built:
        scene._recipe = {"kind": "part", "part_of": whole}
    built[0][1]._recipe = _with_copy(recipe, copy, out_dir)
    for _level, scene, _rules in built:         # a part is made again with the whole set
        recipes.for_purpose(built[0][1]._recipe, scene._purpose)
    if len(built) > 1:
        for level, scene, rules in built:
            try:
                scene._judge(rules, warn=False)
            except ValueError as exc:
                raise ValueError("%s: %s" % (level.name, exc))
        recipes.refuse_redrawn(out_dir, {level.name: scene for level, scene, _rules in built})
    recipes.refuse_changed(out_dir, [level.name for level, _s, _g in built])
    saved = [scene.save(level.name, out_dir, gates=rules, offline=offline, svg=svg)
             for level, scene, rules in built]
    _warn_dead_links([level for level, _s, _g in built], out_dir)
    return saved[0] if len(saved) == 1 else tuple(path for paths in saved for path in paths)


def _with_copy(recipe, spec, out_dir):
    """`recipe`, by default the script that is running, with a copy of `spec` to draw from
    when the source is gone. A data model is drawn from its tables, so it takes no copy."""
    if recipe is None:
        recipe = recipes.from_script(out_dir)
        recipe = recipe if recipe and "source" in recipe else {"kind": "graph"}
    if recipe["kind"] in ("graph", "script"):
        recipe = dict(recipe, graph=recipes.plain(spec))
    return recipe


def _warn_dead_links(set_of, out_dir):
    """Name every link to a file beside the page that is not there. An address that starts
    with a slash is not beside it, and //host/share is not even on this computer."""
    for level in set_of:
        for nid, href in sorted(level.links.items()):
            target = unquote(href.split("#")[0])
            if ":" in target or not target or target[0] in "/\\" \
                    or os.path.exists(os.path.join(out_dir, target)):
                continue
            print("WARNING [link]: %s: node %r opens %s, which is not in %s"
                  % (level.name, nid, target, out_dir), file=sys.stderr)


def _scene(level):
    """The Scene of one Level: packed, annotated, linked, not yet judged or written."""
    spec = level.spec
    nodes, edges, groups = _checked(spec, "the graph description")
    scene = Scene(seed=spec.get("seed"), roles=spec.get("roles") or {},
                  accent=spec.get("accent", "orange"))
    placed = scene.pack(nodes, edges, groups=groups, at=(40, 0.0),
                        options=PackOptions(direction=str(spec.get("direction", "LR")),
                                            gap_major=float(spec.get("gap", PackOptions().gap_major)),
                                            edge_style=str(spec.get("edge_style",
                                                                    "straight"))))
    scene._split_advice = lambda: advice(nodes, edges, groups)      # if the budget refuses it
    for note in spec.get("notes") or []:
        target = str(note.get("target", ""))
        if target not in placed:
            raise ValueError("the graph description: a note's target %r is not a node"
                             % target)
        scene.note(str(note.get("text", "")), placed[target])
    for nid, href in level.links.items():
        scene.link(placed[nid], href)
    _heading(scene, spec, level.back)
    # the two decoders sit below the diagram, side by side, clear of every lane
    key_y = scene.bounds()[3] + 70
    glossary_x = 460
    if spec.get("legend", bool(spec.get("roles"))) and scene.roles:
        key = scene.rect(scene.legend(at=(40, key_y), title="What the colours mean"))
        glossary_x = max(glossary_x, int(key.x + key.w) + 40)   # clear of a wide legend
    entries = [(str(t[0]), str(t[1])) for t in spec.get("glossary") or []]
    if entries:
        scene.glossary(entries, (glossary_x, key_y))
    return scene


def scene_from_json(spec_path, out_dir=None, offline=None, svg=False):
    """Build and save a scene from a graph description file. The output name is
    the description's "name", else the file's stem; the output directory defaults
    to the file's own. Returns the (.excalidraw, .html) paths, plus the .svg's when
    `svg=True`."""
    # implements: REQ-EXCALIDRAW-850
    spec, out_dir = read_spec(spec_path), out_dir or os.path.dirname(spec_path) or "."
    stem = os.path.splitext(os.path.basename(spec_path))[0]
    return scene_from_spec(spec, out_dir, name=spec.get("name") or stem, offline=offline,
                           svg=svg, recipe=recipes.from_source("graph", spec_path, out_dir),
                           base=os.path.dirname(spec_path) or ".")


def read_spec(spec_path):
    """The graph description in a file, checked with its details; an error names the file."""
    with open(spec_path, encoding="utf-8") as fh:
        try:
            spec = json.load(fh)
        except ValueError as exc:      # json.JSONDecodeError is a ValueError
            raise ValueError("%s is not valid JSON: %s" % (spec_path, exc))
    levels(spec, "", spec_path, _nodes)
    values.checked(spec, spec_path)
    return spec
