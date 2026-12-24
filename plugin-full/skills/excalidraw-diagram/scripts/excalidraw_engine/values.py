# implements: REQ-EXCALIDRAW-869
"""A text in a graph description that takes its value from a file: a port from
docker-compose.yml, a version from package.json.

    "values": {"port": {"file": "../docker-compose.yml", "at": "services.api.ports.0"}},
    "nodes": [{"id": "api", "sublabel": "listens on {{port}}"}]

The file is read each time the diagram is drawn, so `rebuild` brings the text up to date.
A value that cannot be found is an error, never a guess: a wrong number in a picture is
believed."""

import json
import os
import re
import sys

from . import recipe as recipes
from .miniyaml import parse_yaml

_HOLE = re.compile(r"\{\{\s*([\w.-]+)\s*\}\}")
_NAME = re.compile(r"[\w.-]+$")
# The keys whose text is drawn or opened. An id, a colour or a file name is not one: it
# holds the diagram together, and must not change with a file.
_TEXTS = ("title", "subtitle", "takeaway", "label", "sublabel", "text", "link", "glossary")
_KEYS = {"file", "at", "match", "was", "outside"}
_LONGEST = 200


def read_value(path, at=None, match=None):
    """One value from the file at `path`, as the text the file has for it.

    `at` leads to it in a .json, .yml or .yaml file: "services.api.ports.0", or a list of
    steps when a key has a dot in it. `match` is a regular expression, for any text file or
    for a part of what `at` found: its group, or all of it when it has none. ^ and $ stand
    for the ends of a line. Raises ValueError, naming the file, when nothing is there, when
    `match` finds two different texts, or when the value is not one short line."""
    if at is None and match is None:
        raise ValueError("%s: say where the value is, with 'at' or 'match'" % path)
    try:
        with open(path, encoding="utf-8-sig") as fh:
            text = fh.read()
    except UnicodeDecodeError:
        raise ValueError("%s is not a text file" % path)
    if at is not None:
        text = _at(_document(path, text), at, path)
    if match is not None:
        text = _matched(text, match, path)
    text = text.strip()
    if not text or "\n" in text or len(text) > _LONGEST:
        raise ValueError("%s: the value at %s is %s, not one short line"
                         % (path, _place(at, match), "empty" if not text else "too long"))
    return text


def _place(at, match):
    return " then ".join(repr(p) for p in (at, match) if p is not None)


def _document(path, text):
    """The JSON or YAML in `text`, every number and true or false as written: 1.10 is not 1.1."""
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext == ".json":
            return json.loads(text, parse_float=str, parse_int=str, parse_constant=str)
        if ext in (".yml", ".yaml"):
            return parse_yaml(text, raw=True)
    except ValueError as exc:
        raise ValueError("%s cannot be read for 'at' (%s); use 'match'" % (path, exc))
    raise ValueError("%s: 'at' reads .json, .yml and .yaml; use 'match' for this file" % path)


def _at(value, at, path):
    steps = [str(s) for s in at] if isinstance(at, (list, tuple)) else str(at).split(".")
    for i, step in enumerate(steps):
        inside = value if isinstance(value, dict) else \
            {str(n): v for n, v in enumerate(value)} if isinstance(value, list) else {}
        if step not in inside:
            raise ValueError("%s: there is no %r in %s, which has: %s" % (
                path, step, ".".join(steps[:i]) or "the file",
                ", ".join(list(map(str, inside))[:12]) or "nothing inside it"))
        value = inside[step]
    if isinstance(value, bool):
        return "true" if value else "false"
    if not isinstance(value, str):
        raise ValueError("%s: %s is %s, not one value" % (
            path, ".".join(steps), "empty" if value is None else "a list" if isinstance(value, list)
            else "an object with: %s" % ", ".join(list(map(str, value))[:12])))
    return value


def _matched(text, match, path):
    try:
        pattern = re.compile(str(match), re.M)
    except re.error as exc:
        raise ValueError("%s: 'match' %r is not a regular expression: %s" % (path, match, exc))
    if pattern.groups > 1:
        raise ValueError("%s: 'match' %r has %d groups; mark one value, the others with (?:...)"
                         % (path, match, pattern.groups))
    hits = {m.group(pattern.groups) for m in pattern.finditer(text)} - {None}
    if len(hits) != 1:
        raise ValueError("%s: 'match' %r finds %s" % (
            path, match, "%d different values; make it narrower" % len(hits) if hits else "nothing"))
    return hits.pop()


def checked(spec, where):
    """`spec`'s values, or ValueError naming `where`: each is well formed and used, each
    {{name}} is one of them, and stands in a text. Reads no file."""
    values = spec.get("values")
    if values is None:
        return {}
    if not isinstance(values, dict):
        raise ValueError("%s: 'values' must be an object of name: {file, at or match}" % where)
    for name, entry in values.items():
        here = "%s: values[%r]" % (where, name)
        if not _NAME.match(str(name)):
            raise ValueError("%s: a name has letters, digits, - and . only" % here)
        if not isinstance(entry, dict) or not isinstance(entry.get("file", ""), str) \
                or not ("file" in entry or "was" in entry):
            raise ValueError("%s needs a 'file'" % here)
        if set(entry) - _KEYS:
            raise ValueError("%s: unknown key %r" % (here, sorted(set(entry) - _KEYS)[0]))
        if "file" in entry and entry.get("at") is None and entry.get("match") is None:
            raise ValueError("%s needs 'at' or 'match', to say where in %s"
                             % (here, entry["file"]))
    used = set()

    def look(text, key):
        for name in _HOLE.findall(text):
            if name not in values:
                raise ValueError("%s: {{%s}} is not one of its values: %s"
                                 % (where, name, ", ".join(map(str, values)) or "it has none"))
            if key not in _TEXTS:
                raise ValueError("%s: {{%s}} stands in %r; a value goes in a text: %s"
                                 % (where, name, key, ", ".join(_TEXTS)))
            used.add(name)
        return text

    _walk({k: v for k, v in spec.items() if k != "values"}, None, look, where)
    for name in values:
        if name not in used:
            raise ValueError("%s: values[%r] is used nowhere; write {{%s}} in a text"
                             % (where, name, name))
    return values


def _walk(value, key, change, where):
    """A copy of `value` with `change(text, key)` in place of every text, keys left alone."""
    if isinstance(value, dict):
        if key is not None and "values" in value and "nodes" in value:
            raise ValueError("%s: 'values' go at the top, for every diagram of the set" % where)
        return {k: _walk(v, k, change, where) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_walk(v, key, change, where) for v in value]
    return change(value, key) if isinstance(value, str) else value


def filled(spec, base, folder, where):
    """(`spec` with every value read and in its text, `spec` as a diagram in `folder` keeps
    it). A file is named relative to `base`. The kept one names it relative to the diagram,
    or by its name alone when it is outside the project, with the value it had. That one is
    drawn, with a notice, when the file is not there."""
    values = checked(spec, where)
    if not values:
        return spec, spec
    texts, keep = {}, {}
    for name, entry in values.items():
        # through every link, as recipe.found() goes: the file it checked is the one read
        path = os.path.realpath(os.path.join(base, entry["file"])) if "file" in entry else None
        if path and (os.path.isfile(path) or "was" not in entry):
            texts[name] = _read(path, entry, "%s: values[%r]" % (where, name))
        else:
            texts[name] = str(entry["was"])
            _note("%s is not here; {{%s}} stays %s, as it was"
                  % (entry.get("file") or entry.get("outside") or "its file", name, texts[name]))
        kept = {k: entry[k] for k in ("at", "match") if entry.get(k) is not None}
        place = path and recipes.kept(path, folder)
        if place:
            kept["file"] = place
        else:
            kept["outside"] = os.path.basename(entry["file"]) if path else entry.get("outside", "")
            if path:
                _note("%s is outside this project; the diagram keeps the value of {{%s}}, not the path"
                      % (entry["file"], name))
        keep[name] = dict(kept, was=texts[name])
    drawn = _walk({k: v for k, v in spec.items() if k != "values"}, None,
                  lambda text, _key: _HOLE.sub(lambda m: texts[m.group(1)], text), where)
    return drawn, dict(spec, values=keep)


def _read(path, entry, here):
    try:
        return read_value(path, entry.get("at"), entry.get("match"))
    except OSError as exc:
        raise ValueError("%s: %s cannot be read: %s" % (here, path, exc.strerror))
    except ValueError as exc:
        raise ValueError("%s: %s" % (here, exc))


def _note(text):
    print("NOTE [values]: " + text, file=sys.stderr)
