# implements: REQ-EXCALIDRAW-868
"""`rebuild`: make a diagram again from the recipe in its file (see recipe.py).

The file may come from someone else, so what it says is a request, not an order: a path is
followed only inside the diagram's own folder and repository, and a script is run only when
the caller says so."""

import contextlib
import json
import os
import runpy
import sys

from . import recipe as recipes
from . import values
from .data_model import scene_from_dbt, scene_from_ddl
from .spec import read_spec, scene_from_spec
from .viewer import load_scene

_EXT = ".excalidraw"


def rebuild(scene_path, run=False, force=False):
    """Make the diagram at `scene_path` again, in place, and return the written paths.

    A diagram of a graph description or a data model is drawn again from that source, and
    from the copy of the description in the file when the source is gone. A part of a linked
    set rebuilds the whole set. A diagram a script drew needs `run=True`, which runs that
    script. A diagram changed by hand since it was made is refused, because the change would
    be lost; `force=True` loses it. Raises ValueError with the reason."""
    folder, name = os.path.dirname(scene_path) or ".", os.path.basename(scene_path)
    name, ext = os.path.splitext(name)
    if ext != _EXT:
        raise ValueError("%s is not an %s file" % (scene_path, _EXT))
    recipe = _recipe(scene_path)
    if recipe.get("kind") == "part":
        whole = os.path.basename(str(recipe.get("part_of")))
        above = os.path.join(folder, whole + _EXT)
        if not os.path.isfile(above):
            raise ValueError("%s is a part of %s%s, which is not beside it"
                             % (scene_path, whole, _EXT))
        name, recipe = whole, _recipe(above)
    make = _MAKERS.get(str(recipe.get("kind")))
    if make is None:
        raise ValueError("%s has a recipe of an unknown kind: %r" % (scene_path, recipe.get("kind")))
    with recipes.guarded(not force):
        paths = make(recipe, folder, name, run)
    for part in _parts(_made_here(folder), [name]):
        if os.path.join(folder, part + _EXT) not in paths and recipe.get("kind") != "script":
            print("WARNING [rebuild]: %s%s is no longer a part of %s; it was left as it is"
                  % (part, _EXT, name), file=sys.stderr)
    return paths


def _recipe(path):
    try:
        recipe = recipes.read(load_scene(path))
    except json.JSONDecodeError as exc:
        raise ValueError("%s is not valid JSON: %s" % (path, exc))
    if recipe is None:              # the element that held it may have been deleted by hand
        recipe = recipes.of(*os.path.split(os.path.splitext(path)[0]))
    if recipe is None:
        raise ValueError("%s carries no recipe: it was drawn by hand, by an older version of the "
                         "builder, or with EXCALIDRAW_DIAGRAM_RECIPE=0" % path)
    return recipe


def _made_here(folder):
    """{name: recipe} of every diagram in `folder` that carries one, read from its scene or,
    when the scene lost it, from its page. A copy saved under another name is left out."""
    out = {}
    for name, ext in sorted(map(os.path.splitext, os.listdir(folder))):
        if ext == _EXT:
            recipe = recipes.of(folder, name)
            if recipe and recipe.get("name", name) == name:
                out[name] = recipe
    return out


def _parts(made, wholes):
    return [n for n, r in made.items() if r.get("kind") == "part" and r.get("part_of") in wholes]


def _source(recipe, folder, path, what):
    """The file the recipe names; ValueError when it is gone or was never written down."""
    if not recipe.get("source"):
        raise ValueError("%s was made from %s, which was outside its folder and repository, so the "
                         "path was not kept. %s" % (path, recipe.get("outside") or "a file", what))
    source = recipes.found(recipe["source"], folder)
    if not os.path.exists(source):
        raise ValueError("%s was made from %s, which is gone" % (path, recipe["source"]))
    return source


def _look(recipe, folder, name):
    """How the files were written: the viewer's renderer and whether there is an .svg."""
    return {"offline": False if recipe.get("cdn") is True else None,
            "svg": recipe.get("svg") is True or os.path.exists(os.path.join(folder, name + ".svg"))}


def _from_graph(recipe, folder, name, _run):
    copy, source = recipe.get("graph"), recipe.get("source")
    copy = copy if isinstance(copy, dict) else None
    spec, base = copy, folder
    if recipe.get("kind") == "graph" and source:
        path = recipes.found(source, folder)
        if os.path.isfile(path):
            spec, base = read_spec(path), os.path.dirname(path)
            if copy and spec.get("name") != copy.get("name"):
                raise ValueError("%s now describes %r, and this diagram was made from %r"
                                 % (source, spec.get("name"), copy.get("name")))
            if copy and spec.get("seed") is None:
                spec = dict(spec, seed=copy.get("seed"))        # the same hand-drawn look
        elif copy:
            _note("%s is gone; drawing from the copy kept in the diagram" % source)
    elif copy and recipe.get("outside"):
        _note("%s was not kept with the diagram; drawing from the copy in it" % recipe["outside"])
    if spec is None:
        raise ValueError("%s%s keeps no copy of its description, and its source is gone"
                         % (name, _EXT))
    if spec is copy:
        _look_at_values(copy, folder)
    return scene_from_spec(spec, folder, name=name, recipe=recipe, base=base,
                           **_look(recipe, folder, name))


def _look_at_values(copy, folder):
    """Name every file the copy in a diagram asks to read, and refuse one outside the project:
    what it says is drawn, and the diagram may be sent on."""
    for entry in values.checked(copy, "the recipe").values():
        if "file" in entry:
            recipes.found(entry["file"], folder)
    files = sorted({v["file"] for v in (copy.get("values") or {}).values() if "file" in v})
    if files:
        _note("reading values from %s" % ", ".join(files))


def _from_tables(recipe, folder, name, _run):
    here, again = name + _EXT, "Run data-model again yourself"
    source = _source(recipe, folder, here, again)
    options = dict(_look(recipe, folder, name), name=name, columns=recipe.get("columns") is True)
    if recipe.get("roles"):
        options["roles_path"] = _source({"source": recipe["roles"]}, folder, here, again)
    if recipe.get("roles_outside"):
        _source({"outside": recipe["roles_outside"]}, folder, here, again)
    if recipe.get("from") == "ddl":
        return scene_from_ddl(source, folder, **options)
    mapped = recipe.get("mapping") is True
    if mapped:
        _note("the source-to-target mapping was not written again; data-model --mapping does that")
    return scene_from_dbt(source, folder, mapped=mapped,
                          draw_lineage=recipe.get("lineage") is True, **options)


def _from_script(recipe, folder, name, run):
    here, source = name + _EXT, recipe.get("source")
    if isinstance(recipe.get("graph"), dict) \
            and not (source and os.path.isfile(recipes.found(source, folder))):
        _note("the script that made %s is not here; drawing from the copy of its graph" % here)
        return _from_graph(recipe, folder, name, run)
    script = _source(recipe, folder, here, "Run the script yourself")
    if recipe.get("name", name) != name:
        raise ValueError("%s draws %s%s, and this file was renamed" % (source, recipe.get("name"), _EXT))
    args = [os.path.abspath(folder)] if recipe.get("arguments") == "folder" else []
    told = " ".join(["python", script] + args)
    if recipe.get("arguments") not in (None, "folder"):
        raise ValueError("%s was made by %s with arguments the file does not keep. Run the script "
                         "yourself" % (here, source))
    if not run:
        raise ValueError("%s was made by a script, and rebuilding it runs that script: %s. Read it, "
                         "then add --run, or run it yourself" % (here, told))
    cwd = recipes.found(recipe["cwd"], folder) if recipe.get("cwd") else os.path.dirname(script)
    target = os.path.abspath(os.path.join(folder, here))
    before = os.stat(target).st_mtime_ns
    # a script writes one file after another, so all it made here is looked at before it starts
    made = _made_here(folder)
    its_own = [n for n, r in made.items() if r.get("kind") == "script" and r.get("source") == source]
    recipes.refuse_changed(folder, [name] + [n for n in its_own if n != name] + _parts(made, its_own))
    _note("running %s" % told)
    _run_script(script, args, cwd)
    if os.stat(target).st_mtime_ns == before:
        raise ValueError("%s ran, and did not write %s" % (source, target))
    return (os.path.join(folder, here), os.path.join(folder, name + ".html"))


def _run_script(script, args, cwd):
    """Run `script` as `python script args` in `cwd` would, inside this process: the builder
    starts no other program. What it prints goes to stderr."""
    was = sys.argv, sys.path[:], os.getcwd()
    try:
        sys.argv = [script] + args
        sys.path[:0] = [os.path.dirname(script), recipes.SCRIPTS]
        os.chdir(cwd)
        with contextlib.redirect_stdout(sys.stderr):
            runpy.run_path(script, run_name="__main__")
    except SystemExit as exc:
        if exc.code:
            raise ValueError("%s stopped: %s" % (script, exc.code))
    except Exception as exc:            # whatever the script raises is its reason
        raise ValueError("%s failed: %s: %s" % (script, type(exc).__name__, exc))
    finally:
        sys.argv, sys.path[:] = was[0], was[1]
        os.chdir(was[2])


def _note(text):
    print("NOTE [rebuild]: " + text, file=sys.stderr)


_MAKERS = {"graph": _from_graph, "data-model": _from_tables, "script": _from_script}
