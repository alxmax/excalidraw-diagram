"""The command line: one verb per starting point, dispatched from a table."""

import sys

from . import selftest
from .data_model import scene_from_dbt, scene_from_ddl
from .discover import discover_stub
from .rebuild import rebuild
from .spec import scene_from_json
from .svg import render_svg
from .viewer import render_html

USAGE = """usage: excalidraw_builder.py [<command>]

  (no command)                          run the builder self-test (smoke test)
  scene --from-json <graph.json> [-o <dir>] [--cdn] [--svg]
                                        lay out a coordinate-free graph and write both files;
                                        a node with "details" also gets a diagram of its own,
                                        <name>-<node>, which its box opens
  render <scene.excalidraw> [out_dir] [--cdn] [--svg]
                                        rebuild the .html viewer from an existing scene
  rebuild <scene.excalidraw> [--run] [--force]
                                        make a diagram again from the recipe in its file:
                                        its graph.json, its SQL or dbt source, or, with
                                        --run, the script that drew it. A part of a linked
                                        set rebuilds the set. --force writes over changes
                                        made by hand
  discover <repo> [out.py]              scan a repo -> a runnable Python generator stub
  data-model (--from-ddl <schema.sql> | --from-dbt <project> [--mapping <file.md>] [--lineage])
             [-o <dir>] [--name <title>] [--columns] [--roles <roles.yml>] [--cdn] [--svg]
                                        draw the tables of a SQL DDL script or the models of
                                        a dbt project, one node per table and one edge per
                                        pair of tables a foreign key joins; above 25 tables
                                        each fact also gets its own <name>-<fact>; --name sets the title and the output
                                        file name (default: the input's own name); --columns lists each table's columns,
                                        --roles overrides a role, --mapping writes the
                                        source-to-target mapping as Markdown and --lineage
                                        draws each ref() as a dashed line (dbt only)

Two authoring paths. `scene` is the short one: describe nodes, edges and groups in
JSON with no coordinates, and pack() places everything and runs the gates. Writing a
generator against the Scene API is the other, for a diagram whose layout you want to
control yourself. `render` re-emits the viewer for a scene edited elsewhere (e.g.
excalidraw.com).

The viewer carries the Excalidraw runtime, so it opens with no network — about 1.6 MB
of page. `--cdn` writes the ~100 KB page that loads the runtime from unpkg instead.
`--svg` also writes <name>.svg: clean lines, not hand-drawn, for a document or a slide."""


def _cdn_flag(args):
    """(args without --cdn, offline). `offline` is False when the flag is present and
    None when it is not, so its absence leaves the default where it belongs — with
    `html_page` and the environment. The flag is positional-agnostic on purpose: it
    modifies the output, not the arguments, so it may sit anywhere."""
    kept = [a for a in args if a != "--cdn"]
    return kept, (None if len(kept) == len(args) else False)


def _svg_flag(args):
    """(args without --svg, whether it was present). Like --cdn, it may sit anywhere."""
    kept = [a for a in args if a != "--svg"]
    return kept, len(kept) != len(args)


def _usage_error(line):
    print("usage: excalidraw_builder.py " + line, file=sys.stderr)
    return 2


def _render(args):
    args, offline = _cdn_flag(args)
    args, svg = _svg_flag(args)
    if not args:
        return _usage_error("render <scene.excalidraw> [out_dir] [--cdn] [--svg]")
    out_dir = args[1] if len(args) > 1 else None
    print("wrote", render_html(args[0], out_dir, offline=offline))
    if svg:
        print("wrote", render_svg(args[0], out_dir))
    return 0


def _rebuild(args):
    flags = ("--run", "--force")
    paths = [a for a in args if a not in flags]
    if len(paths) != 1 or paths[0].startswith("-"):
        return _usage_error("rebuild <scene.excalidraw> [--run] [--force]")
    print("wrote", *rebuild(paths[0], run="--run" in args, force="--force" in args))
    return 0


def _discover(args):
    if not args:
        return _usage_error("discover <repo> [out.py]")
    print("wrote", discover_stub(args[0], args[1] if len(args) > 1 else None))
    return 0


def _scene(args):
    args, offline = _cdn_flag(args)
    args, svg = _svg_flag(args)
    flags = {"--from-json": "spec", "-o": "out", "--out": "out"}
    got = {}
    while args:
        key = flags.get(args[0])
        if key is None or len(args) < 2:
            got = {}
            break
        got[key], args = args[1], args[2:]
    if not got.get("spec"):
        return _usage_error("scene --from-json <graph.json> [-o <dir>] [--cdn] [--svg]")
    print("wrote", *scene_from_json(got["spec"], got.get("out"), offline=offline,
                                    svg=svg))
    return 0


def _data_model(args):
    args, offline = _cdn_flag(args)
    args, svg = _svg_flag(args)
    columns, lineage = "--columns" in args, "--lineage" in args
    args = [a for a in args if a not in ("--columns", "--lineage")]
    flags = {"--from-ddl": "ddl", "--from-dbt": "dbt", "-o": "out", "--out": "out",
             "--roles": "roles", "--mapping": "mapping", "--name": "name"}
    got = {}
    while args:
        key = flags.get(args[0])
        if key is None or len(args) < 2:
            got = {}
            break
        got[key], args = args[1], args[2:]
    dbt_only = got.get("mapping") or lineage
    if bool(got.get("ddl")) == bool(got.get("dbt")) or (dbt_only and not got.get("dbt")):
        return _usage_error("data-model (--from-ddl <schema.sql> | --from-dbt <project> "
                            "[--mapping <file.md>] [--lineage]) [-o <dir>] [--name <title>] "
                            "[--columns] [--roles <roles.yml>] [--cdn] [--svg]")
    extra = {"mapping_path": got["mapping"]} if got.get("mapping") else {}
    if lineage:
        extra["draw_lineage"] = True
    draw = scene_from_ddl if got.get("ddl") else scene_from_dbt
    print("wrote", *draw(got.get("ddl") or got["dbt"], got.get("out"), offline=offline,
                         svg=svg, columns=columns, roles_path=got.get("roles"),
                         name=got.get("name"), **extra))
    return 0


def _selftest(_args):
    selftest.run()
    return 0


def _help(_args):
    print(USAGE)
    return 0


VERBS = {"render": _render, "rebuild": _rebuild, "discover": _discover, "scene": _scene,
         "data-model": _data_model, "selftest": _selftest, "help": _help, "-h": _help, "--help": _help}


def main(argv):
    """CLI dispatch. No command runs the self-test, so `python
    excalidraw_builder.py` stays the smoke test CI relies on. Returns an exit code."""
    # implements: REQ-EXCALIDRAW-848
    if not argv:
        return _selftest(argv)
    verb = VERBS.get(argv[0])
    if verb is None:
        print(f"unknown command: {argv[0]!r} — use scene, render, rebuild, discover, "
              f"or no command for the self-test", file=sys.stderr)
        return 2
    try:
        return verb(argv[1:])
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
