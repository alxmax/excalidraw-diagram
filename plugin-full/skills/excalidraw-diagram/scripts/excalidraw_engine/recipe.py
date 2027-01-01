# implements: REQ-EXCALIDRAW-867
"""What a diagram was made from, kept in its own file, so that it can be made again.

The recipe sits in the `customData` of one element, because an editor drops the top-level
keys it does not know. It names the source by a path relative to the diagram, and only when
the source belongs with it: a file that is sent to someone else must not tell them where
its author keeps things. rebuild.py reads it back.
"""

import contextlib
import datetime
import hashlib
import json
import os
import re
import sys

from .viewer import load_scene

KEY = "recipe"
DRAWN = "drawn"                     # marks the text that shows the recipe's own day,
UNDATED = "0000-00-00"              # which stands for that day until the file is written
SCRIPTS = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
_STAMP = ("made", "commit")
_SCENE_IN_PAGE = re.compile(r'<script id="scene" type="application/json">(.*?)</script>', re.S)
_RUN = _STAMP + ("cwd", "arguments")    # how one run went; the rest is what the diagram is


def _inside(path, folder):
    try:
        shared = os.path.commonpath([path, folder])
    except ValueError:              # two drives
        return False
    return os.path.normcase(shared) == os.path.normcase(folder)


def repository(path):
    """The nearest folder at or above `path` that holds a .git, or None."""
    path = os.path.realpath(path)
    while not os.path.exists(os.path.join(path, ".git")):
        path, below = os.path.dirname(path), path
        if path == below:
            return None
    return path


def _belongs(path, folder):
    """Whether `path` belongs with a diagram in `folder`: in that folder, or in the same
    repository. A folder above it does not count: above a download is the home folder."""
    return _inside(path, repository(folder) or folder)


def kept(path, folder):
    """`path` relative to `folder`, or None when it does not belong with it."""
    path, folder = os.path.realpath(path), os.path.realpath(folder)
    if not _belongs(path, folder):
        return None
    return os.path.relpath(path, folder).replace(os.sep, "/")


def found(relative, folder):
    """The path a recipe's `relative` stands for. ValueError when it leads anywhere
    kept() would not have written: the recipe may come from someone else's file. A path that
    is not relative is refused unopened: on Windows a look at //host/share signs in to it."""
    relative, folder = str(relative), os.path.realpath(folder)
    path = None
    if not os.path.splitdrive(relative)[0] and not relative.startswith(("/", os.sep)):
        path = os.path.realpath(os.path.join(folder, relative))
    if path is None or not _belongs(path, folder):
        raise ValueError("the recipe names %s, outside this folder and its repository"
                         % relative)
    return path


def _first_line(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as fh:
        return fh.readline().strip()


def commit(root):
    """The short id of the commit checked out in `root`, or None. Read from the files of
    .git: a diagram starts no other program, and git runs what a repository configures."""
    git = os.path.join(root, ".git")
    try:
        if os.path.isfile(git):                             # a worktree or a submodule
            git = os.path.join(root, _first_line(git).split("gitdir:", 1)[1].strip())
        head = _first_line(git, "HEAD")
        if head.startswith("ref: "):
            head = _resolved(git, head[5:])
    except (OSError, ValueError, IndexError):
        return None
    return head[:7] if re.match(r"[0-9a-f]{40,64}$", head) else None


def _resolved(git, ref):
    """The commit id behind `ref`: a file of its own, or a line of packed-refs. A worktree
    keeps both in the repository it was made from, which its `commondir` names."""
    shared = git
    if os.path.isfile(os.path.join(git, "commondir")):
        shared = os.path.join(git, _first_line(git, "commondir"))
    for base in (git, shared):
        if os.path.isfile(os.path.join(base, ref)):
            return _first_line(base, ref)
    with open(os.path.join(shared, "packed-refs"), encoding="utf-8") as fh:
        return next((line.split()[0] for line in fh if line.rstrip().endswith(" " + ref)), "")


def from_source(kind, path, folder, **more):
    """A recipe of `kind` made from the file at `path`, for a diagram in `folder`."""
    where = kept(path, folder)
    place = {"source": where} if where else {"outside": os.path.basename(path)}
    return dict({"kind": kind}, **dict(place, **more))


def from_script(folder):
    """The recipe of a scene the running script draws itself, or None when no script is
    running: a prompt, or the builder's own command line. The arguments are not written
    down, only whether there were any beside the output folder."""
    path = getattr(sys.modules.get("__main__"), "__file__", None)
    if not path or not os.path.isfile(path) or _inside(os.path.realpath(path), SCRIPTS):
        return None
    recipe = from_source("script", path, folder)
    if "outside" in recipe:
        return recipe
    try:
        recipe.update({"cwd": c for c in [kept(os.getcwd(), folder)] if c})
    except OSError:                     # the folder it was started in is gone
        pass
    args = sys.argv[1:]
    if args:
        only = len(args) == 1 and os.path.realpath(args[0]) == os.path.realpath(folder)
        recipe["arguments"] = "folder" if only else "other"
    return recipe


def plain(value):
    """A copy of `value` as JSON would give it back, or None when it holds something JSON
    cannot: a caller in Python may put a Font or a Paint in a description."""
    try:
        return json.loads(json.dumps(value))
    except (TypeError, ValueError):
        return None


def _home(elements):
    """The index of the element the recipe is kept on."""
    return next((i for i, e in enumerate(elements) if e.get("customData")), 0)


def read(scene):
    """The recipe in a scene, or None."""
    elements = scene.get("elements") if isinstance(scene, dict) else None
    for el in elements if isinstance(elements, list) else ():
        data = el.get("customData") if isinstance(el, dict) else None
        if isinstance(data, dict) and isinstance(data.get(KEY), dict):
            return data[KEY]
    return None


def of(folder, name):
    """The recipe of the diagram `name`, from its scene or else from its page; None when
    neither has one."""
    for ext, held in ((".excalidraw", load_scene), (".html", _in_page)):
        try:
            recipe = read(held(os.path.join(folder, name + ext)))
        except (OSError, ValueError, AttributeError):
            continue
        if recipe is not None:
            return recipe
    return None


def _without(el):
    """`el` as it was before a recipe was put on it."""
    data = el.get("customData")
    if not isinstance(data, dict) or KEY not in data:
        return el
    rest = {k: v for k, v in data.items() if k != KEY}
    return dict(el, customData=rest) if rest else \
        {k: v for k, v in el.items() if k != "customData"}


def _dated(el, was, day):
    """`el` with `day` for `was`, when it is the text that shows the day it was drawn."""
    if not isinstance(el.get("customData"), dict) or not el["customData"].get(DRAWN) or not was:
        return el
    return dict(el, **{k: el[k].replace(was, day) for k in ("text", "originalText")})


def drawing(scene):
    """A short digest of what the scene shows, the recipe and its day left out."""
    made = (read(scene) or {}).get("made")
    shown = [[_dated(_without(e), made, UNDATED) for e in scene["elements"]],
             (scene.get("appState") or {}).get("viewBackgroundColor")]
    return hashlib.sha256(json.dumps(shown, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def changed(folder, name):
    """The files of the diagram `name`, its scene and its page, that are there and are not as
    the builder wrote them. One that cannot be read, or holds no recipe, counts: the element
    that carried it may be what someone deleted."""
    out, written = [], None
    for ext, held in ((".excalidraw", load_scene), (".html", _in_page)):
        path = os.path.join(folder, name + ext)
        if not os.path.exists(path):
            continue
        try:
            scene = held(path)
            written = written or (read(scene) or {}).get("drawing")
            same = written is not None and drawing(scene) == written
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            same = False
        if not same:
            out.append(name + ext)
    return out


def _in_page(path):
    """The scene a viewer page holds."""
    with open(path, encoding="utf-8") as fh:
        return json.loads(_SCENE_IN_PAGE.search(fh.read()).group(1))


_guarding = [False]


@contextlib.contextmanager
def guarded(on=True):
    """While this is open, a save refuses to write over a diagram that was changed by hand."""
    was, _guarding[0] = _guarding[0], on
    try:
        yield
    finally:
        _guarding[0] = was


def refuse_changed(folder, names):
    """ValueError when guarded() is open and a diagram in `names` was changed by hand. Called
    with every name of a set before its first file is written."""
    lost = [f for name in names for f in changed(folder, name)] if _guarding[0] else []
    if lost:
        raise ValueError("%s changed since the builder wrote it, and rebuilding would lose that. "
                         "Save it under another name, or add --force to lose it" % ", ".join(lost))


def refuse_redrawn(folder, scenes):
    """ValueError when guarded() is open and a scene in `scenes`, {name: Scene}, would replace
    a decision with another drawing under the same date: what was decided does not change
    because the source did."""
    # implements: REQ-EXCALIDRAW-870
    for name, scene in scenes.items() if _guarding[0] else ():
        old = of(folder, name) or {}
        if old.get("decision") and scene._purpose == ("decision", old["decision"]) \
                and old.get("drawing") != drawing(scene.to_dict()):
            raise ValueError("%s shows a decision of %s, and would now be drawn differently. Give a "
                             "new decision its own date, or add --force to draw over this one"
                             % (name, old["decision"]))


def _fixed(recipe):
    """Why a diagram with this recipe cannot be brought up to date later, or None."""
    if not _wanted():
        return "EXCALIDRAW_DIAGRAM_RECIPE=0 leaves out where it came from"
    if not recipe:
        return "it is drawn from a prompt, not from a file"
    if recipe.get("arguments") == "other":
        return "its script was given arguments, which a diagram does not keep"
    values = ((recipe.get("graph") or {}).get("values") or {}).values()
    if "source" in recipe or any("file" in v for v in values):
        return None
    if "outside" in recipe:
        return "%s is outside its folder and repository" % recipe["outside"]
    return "its description is in no file"


def for_purpose(recipe, purpose):
    """`recipe` with the date of a decision. ValueError for a reference that could never be
    brought up to date: a reader would trust it all the same."""
    # implements: REQ-EXCALIDRAW-870
    kind, date = purpose or (None, None)
    if kind == "reference" and (recipe or {}).get("kind") != "part":
        why = _fixed(recipe)
        if why:
            raise ValueError("a reference is made again from its source, and this one cannot be: "
                             "%s. Keep its graph.json or its script in the project" % why)
    recipe = recipe and {k: v for k, v in recipe.items() if k != "decision"}
    return dict(recipe, decision=date) if recipe and date else recipe


def for_file(recipe, name, svg, cdn):
    """`recipe` with how its files are written. One source makes a part or a script's scene
    under a name of its own, so that is kept too: a copy saved under another is not it."""
    recipe = {k: v for k, v in recipe.items() if k not in ("name", "svg", "cdn")}
    if recipe["kind"] in ("part", "script") and "outside" not in recipe:
        recipe["name"] = name
    recipe.update({k: True for k, on in (("svg", svg), ("cdn", cdn)) if on})
    return recipe


def _today():
    return datetime.date.today().isoformat()


def _what(recipe):
    return {k: v for k, v in recipe.items() if k not in _RUN}


def _wanted():
    return os.environ.get("EXCALIDRAW_DIAGRAM_RECIPE", "1").lower() not in ("0", "false", "no")


def with_recipe(scene, recipe, path):
    """`scene` carrying `recipe`, stamped with the day and the commit, for the file at
    `path`. The same drawing keeps the stamp already in that file, which so says when the
    drawing last changed. From the same source it keeps the whole recipe: making it again
    changes no byte."""
    if not recipe or not scene["elements"] or not _wanted():
        return scene
    recipe = dict({k: v for k, v in recipe.items() if k not in _STAMP}, drawing=drawing(scene))
    try:
        old = read(load_scene(path)) or {}
    except (OSError, ValueError):
        old = {}
    if not isinstance(old.get("made"), str):
        old = {}
    if _what(old) == _what(recipe) and old.get("arguments") != "other":
        recipe = old
    elif old.get("drawing") == recipe["drawing"]:
        recipe.update({k: old[k] for k in _STAMP if k in old})
    else:
        root = repository(os.path.dirname(os.path.abspath(path)))
        recipe["made"] = _today()
        recipe.update({"commit": c for c in [root and commit(root)] if c})
    elements = [_dated(e, UNDATED, recipe["made"]) for e in scene["elements"]]
    i = _home(elements)
    elements[i] = dict(elements[i], customData=dict(elements[i].get("customData") or {},
                                                    **{KEY: recipe}))
    return dict(scene, elements=elements)
