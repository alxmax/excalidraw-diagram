---
id: ARCH-EXCALIDRAW-032
status: confirmed
level: architecture
layer: feature
owner: Alex
milestone: v1.1.0
depends_on: [ARCH-EXCALIDRAW-030]
satisfies: [SYS-DIAGRAM-001]
---

# Excalidraw builder entry points: CLI verbs and MCP tools

## Description
> A diagram gets rebuilt from four different starting points: a description of
> a graph that has no coordinates yet, a generator script, a hand-edited
> `.excalidraw` file, or a repo that needs a scaffold. Each is a different
> question, so each gets its own verb rather than one verb guessing which was
> meant. The no-arg form is CI's own health check and is never shadowed.

Every bullet below is binding.
- The CLI exposes four verbs, each a single unambiguous entry point: no-arg runs the CI smoke test, `render` rebuilds a viewer HTML from an existing `.excalidraw` file, and `discover` scaffolds a generator stub from a repo. Any other verb exits 2 with usage. [[REQ-EXCALIDRAW-848]]
- `scene --from-json <graph.json>` lays out a coordinate-free graph description and writes both output files, so a caller gets a diagram without writing Python. [[REQ-EXCALIDRAW-850]]
- An MCP server offers the same entry points as tools to an assistant, so no client has to shell out to the CLI. [[REQ-EXCALIDRAW-852]]
- A system too large for one picture is described as an overview whose nodes hold diagrams of their own, and one run writes the linked set. [[REQ-EXCALIDRAW-865]]
- A scene can also be written as a standalone `<name>.svg`, on request, from `save()`, the CLI and the MCP tool, so a diagram can go into a document or a slide. [[REQ-EXCALIDRAW-856]]

## Cases
CASE-1
  Given  no arguments
  When   `python excalidraw_builder.py` is run
  Then   it exits 0 and stdout contains a success/summary line (not an error)

CASE-2
  Given  a valid `.excalidraw` file at `<path>`
  When   `render <path>` is run
  Then   a `<basename>.html` is written; the source `.excalidraw` is unchanged

CASE-3
  Given  a directory containing at least one `.py` source file
  When   `discover <dir>` is run
  Then   a runnable Python stub is emitted that imports `excalidraw_builder`
         and calls `.save()`

CASE-4
  Given  an unknown verb such as `frobnicate`
  When   `python excalidraw_builder.py frobnicate`
  Then   the process exits with code 2 and prints usage

CASE-5
  Given  a `graph.json` describing nodes and edges with no coordinates
  When   `scene --from-json graph.json -o <dir>` is run
  Then   both `<name>.excalidraw` and `<name>.html` are written into `<dir>`

CASE-6
  Given  an MCP client connected to `mcp_server.py`
  When   it calls `build_scene` with a graph description
  Then   both files are written, as they would be by `scene --from-json`

## Context
**Notes**
- `discover` only scaffolds the *components* it can see; inferring real data
  flow and grouping remains the author's responsibility.
- The smoke test (no-arg invocation) is what CI depends on — do not change the
  no-arg behaviour.
- `scene` is deliberately not a second authoring language. Every key it accepts
  maps to one `Scene` call, so the JSON cannot drift away from the Python API.
  A caller who wants control over the layout writes a generator instead.

**Current implementation**
- `main(argv)` in `plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/cli.py`, dispatching to `render_html`
  (`viewer.py`), `discover_stub` (`discover.py`) and `scene_from_json` (`spec.py`).
- `svg.py` beside it for the SVG a caller can ask for.
- `plugin-full/skills/excalidraw-diagram/scripts/mcp_server.py` for the MCP tools.
- `plugin-full/skills/excalidraw-diagram/scripts/test_excalidraw.py` (CLI test class,
  and `CasesExcalidrawSceneVerb` for the `scene` verb).


--------------------


---
id: REQ-EXCALIDRAW-848
status: confirmed
level: code
layer: feature
owner: Alex
satisfies: [ARCH-EXCALIDRAW-032]
---

# Smoke test, render and discover verbs

## Description
> A diagram can need rebuilding from several different starting points — a generator script,
> a hand-edited `.excalidraw` scene, or an existing repo with no diagram yet — and each needs
> its own unambiguous command rather than one verb guessing the intent. The no-arg form is
> also CI's health check for the builder itself, so it must never be shadowed by a new
> default.

Every bullet below is binding.
- Invoking `python excalidraw_builder.py` with **no arguments** runs the
  builder smoke test, prints a human-readable summary, and exits 0 on success.
  This is the CI health-check entry point and is never shadowed by a new
  default verb.
- `python excalidraw_builder.py render <scene.excalidraw> [out_dir]` reads
  an existing `.excalidraw` file and writes a fresh self-contained
  `<basename>.html` viewer beside it (or into `out_dir` when given). The
  source `.excalidraw` file is never modified.
- `python excalidraw_builder.py discover <repo> [out.py]` scans `<repo>`
  for source files and emits a runnable multi-layer poster stub (STRUCTURE layer
  pre-populated, WORKFLOW / INTEGRATION / MODES / MODEL / DATA layers
  commented as scaffolds) to `out.py` (default: `make_diagram.py`).
- A discover stub run away from the builder imports the newest installed copy. It
  looks in the `CLAUDE_CONFIG_DIR` plugin cache first, then in `~/.claude`.
- Any unrecognised verb exits with code 2 and prints a usage message. The
  message names every verb the CLI accepts, `scene` included.

## Cases
CASE-1 — no-arg invocation runs the smoke test and exits 0
  Given  no command-line arguments
  When   `python excalidraw_builder.py` runs
  Then   it prints a success summary line and exits 0

CASE-2 — render rebuilds the HTML viewer without touching the source
  Given  an existing `<scene>.excalidraw` file
  When   `render <scene>.excalidraw` runs
  Then   a fresh `<scene>.html` is written and the `.excalidraw` file's bytes are unchanged

CASE-3 — discover emits a runnable multi-layer stub
  Given  a repository containing at least one source file
  When   `discover <repo> out.py` runs
  Then   `out.py` is written, imports `excalidraw_builder`, and runs without error

CASE-4 — an unknown verb exits 2 with usage
  Given  the verb `frobnicate`
  When   `python excalidraw_builder.py frobnicate` runs
  Then   it exits with code 2 and prints a usage message

CASE-5 — a stub finds the plugin under a custom config directory
  Given  the builder installed only in the plugin cache under `CLAUDE_CONFIG_DIR`
  When   a discover stub runs with no `PYTHONPATH` and an empty home directory
  Then   it imports that builder, exits 0 and writes a scene

--------------------


---
id: REQ-EXCALIDRAW-850
status: confirmed
level: code
layer: feature
owner: Alex
satisfies: [ARCH-EXCALIDRAW-032]
---

# The scene verb: a described graph becomes both files

## Description
> `scene --from-json` is the short path to a diagram. A caller writes what the
> parts are and what connects to what — no coordinates anywhere — and gets back
> the same two files a generator script would have produced, judged by the same
> gates. It exists so that wanting a picture of a fifteen-node flow does not first
> require writing and debugging a Python script.

Every bullet below is binding.
- `scene_from_json(spec_path, out_dir)` reads a JSON object describing `nodes`,
  `edges`, `groups` and a `direction`, lays it out with `pack()`, and writes both
  `<name>.excalidraw` and `<name>.html`. The name comes from the description's
  `name`, else from the file's own stem.
- Every key the description accepts maps to one `Scene` call: `title` and
  `subtitle` to `title()` and `label()`, `takeaway` to `takeaway()`, `notes` to
  `note()`, `roles` and `legend` to `legend()`, `glossary` to `glossary()`, a node's
  `link` to `link()`, `seed` and `accent` to `Scene(seed=..., accent=...)`, and
  `oversize` to `Gates(oversize=...)`. `details` holds descriptions, each a scene of its own.
- `scene_from_json` saves with every defect gate set to `"error"` (`Gates.strict()`),
  so a description that cannot be drawn readably fails instead of shipping; the
  design gates that only advise warn. `scene_from_spec(spec, out_dir, name)` does the same for a
  description already in memory, and its `gates=` replaces the default.
- A description the builder cannot use raises `ValueError`, and the CLI turns that
  into one line on stderr and exit code 1. Invoking `scene` with no description
  prints usage and exits 2.
- `scene_from_spec()` names the list and the index of an entry of the wrong type.

## Cases
CASE-1 — a coordinate-free description writes both files
  Given  a `graph.json` naming four nodes, four edges and one group, with no
         coordinate anywhere in it
  When   `scene --from-json graph.json -o <dir>` runs
  Then   both files exist in `<dir>` and the scene parses as JSON with
         `type: "excalidraw"` and a non-empty `elements` list

CASE-2 — a seeded description is byte-identical on re-run
  Given  a description carrying a `seed`
  When   it is built twice into separate directories
  Then   the two `.excalidraw` files are byte-for-byte identical

CASE-3 — the title, legend and glossary reach the canvas
  Given  a description with a `title`, declared `roles` and a `glossary` entry
  When   it is built
  Then   the scene contains the title text, the legend's heading, and the
         glossary line for that entry

CASE-4 — a malformed description exits 1 with one readable line
  Given  five broken files. One is not JSON. One holds an array, not an object.
         One has no nodes. One names an unknown node in an edge. One has an
         `edges` value that is not a list
  When   the `scene` verb runs on each
  Then   the process exits 1 and stderr holds one line starting `error: `, with
         no traceback

CASE-5 — the verb without a description prints usage and exits 2
  Given  `scene`, or `scene --from-json` with nothing after it
  When   the CLI runs
  Then   it exits 2 and prints a usage line

CASE-6 — a wrong entry is named by its place
  Given  a description with a `null` node, a text edge, or a group whose `members` is not a list
  When   it is built
  Then   `ValueError` names the list and the index, such as `nodes[1]`

## Context
**Notes**
- The legend and glossary are placed from `bounds()` after `pack()` has run, so
  they sit below every routed lane rather than on one.
- `json.JSONDecodeError` is a subclass of `ValueError`, which is what lets a
  malformed file take the same exit path as a malformed description.

**Current implementation**
- `scene_from_spec()` and `scene_from_json()` in `plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/spec.py`, and the
  `scene` verb in `plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/cli.py`.
- `CasesExcalidrawSceneVerb` in
  `plugin-full/skills/excalidraw-diagram/scripts/test_excalidraw.py`.


--------------------


---
id: REQ-EXCALIDRAW-852
status: confirmed
level: code
layer: feature
owner: Alex
satisfies: [ARCH-EXCALIDRAW-032]
---

# The MCP server: the same entry points as tools

## Description
> An assistant that speaks the Model Context Protocol (MCP, the standard way an AI
> client calls external tools) should not have to shell out and parse text to draw a
> diagram. `mcp_server.py` offers the builder's entry points as MCP tools over stdio
> (JSON-RPC 2.0 messages, one per line, on stdin and stdout), with nothing to install.

Every bullet below is binding.
- `mcp_server.py` answers `initialize`, `ping`, `tools/list` and `tools/call`, and
  sends no reply to a notification. It negotiates a protocol version the client
  offers when it supports one, else answers with its latest.
- `tools/list` names exactly five tools: `build_scene` for a graph description,
  `render_html` for a scene path, `discover_repo` for a repository, `data_model`
  for a SQL script or a dbt project, and `graph_schema` for the description format.
- A tool whose input is valid but whose work fails returns `isError: true` with a
  one-line message. An unknown tool or an invalid argument is a JSON-RPC error
  instead.
- `graph_schema` reads the format from `references/builder_api.md` at call time.
  The documented schema is the single source, so the tool cannot drift from it.
- `mcp_server.py` writes only protocol messages to stdout. Text the builder prints
  during a call is captured and returned inside that call's result.
- `plugin-full/.mcp.json` registers the server, so installing the plugin makes the
  tools available with no further setup.

## Cases
CASE-1 — the handshake and the tool list
  Given  a client that sends `initialize`, the `initialized` notification and
         `tools/list`
  When   the server handles them
  Then   it answers the request with its capabilities, sends nothing for the
         notification, and lists exactly the five tools

CASE-2 — build_scene writes both files
  Given  a three-node graph description and an output directory
  When   `tools/call` runs `build_scene`
  Then   both files exist and the result is not an error

CASE-3 — a failing build is a tool error, not a crash
  Given  a description with an edge to a node that does not exist
  When   `build_scene` runs
  Then   the result carries `isError: true` and one line, and the server keeps
         serving

CASE-4 — render_html and discover_repo reach the builder
  Given  a scene the server just built, and a directory holding one `.py` file
  When   `render_html` and `discover_repo` run on them
  Then   the viewer page and the generator stub are written

CASE-5 — graph_schema comes from the documentation
  Given  the plugin as shipped
  When   `graph_schema` runs
  Then   the text names `nodes` and `edges`; with the reference file missing, the
         result is an error saying so

CASE-6 — stdout carries only protocol
  Given  the server started as a subprocess
  When   it receives an initialize, a notification, a tools/list and a malformed
         line, and then stdin closes
  Then   every stdout line parses as JSON-RPC and the process exits 0

CASE-7 — data_model draws what the command draws
  Given  a DDL file, a dbt project, and calls that name neither, both, or a dbt option with a DDL file
  When   `data_model` runs on each
  Then   the first two write their scenes, and the dbt mapping when asked. The others are tool errors that write nothing

## Context
**Notes**
- The server is stdlib only, like the builder. The official MCP SDK would need
  Python 3.10 and a dependency, and the protocol subset used here is small.
- Relative paths in tool arguments resolve against the server process's working
  directory.

**Current implementation**
- `plugin-full/skills/excalidraw-diagram/scripts/mcp_server.py` and `plugin-full/.mcp.json`.
- `plugin-full/skills/excalidraw-diagram/scripts/test_mcp_server.py`.


--------------------


---
id: REQ-EXCALIDRAW-856
status: confirmed
level: code
layer: feature
owner: Alex
satisfies: [ARCH-EXCALIDRAW-032]
---

# SVG export, on request

## Description
> A diagram often has to go into a document or a slide, where a viewer page does not
> fit. An SVG is plain text that every browser and most editors open. It is opt-in, so
> the two-file output that existing callers rely on does not change.

Every bullet below is binding.
- `Scene.save(..., svg=True)` also writes `<basename>.svg` and returns its path as a
  third value. Without `svg=True`, `save()` writes and returns exactly two files.
- `scene --from-json` and `render` accept `--svg`, and the MCP tool `build_scene`
  accepts `svg: true`, to write the same file.
- The SVG is drawn from the scene's elements alone, so it also works on a scene edited
  elsewhere. The same scene gives the same text on every run.
- Lines are drawn clean, not hand-drawn. The hand-drawn and code typefaces are embedded
  from the vendored fonts, so a browser shows them.
- The SVG is well-formed XML, whatever characters a label holds.

## Cases
CASE-1 — save writes the SVG only when asked
  Given  two identical scenes
  When   one is saved with `svg=True` and the other without
  Then   the first returns three paths including a `.svg`
  Then   the second returns two paths and writes no `.svg`

CASE-2 — the SVG is well-formed and carries every label
  Given  a scene whose labels hold `<`, `&` and quotes
  When   it is saved with `svg=True`
  Then   the SVG parses as XML, and every label's text appears in it

CASE-3 — the same scene gives the same bytes
  Given  a scene built with a fixed seed
  When   it is rendered to SVG twice
  Then   the two documents are identical

CASE-4 — render and the scene verb take --svg
  Given  an existing `.excalidraw` file and a graph description file
  When   `render <scene> --svg` and `scene --from-json <graph> --svg` run
  Then   each writes a `.svg` beside its other output

CASE-5 — typefaces are embedded only where used
  Given  one scene in the hand-drawn typeface and one in the default typeface
  When   both are rendered to SVG
  Then   the first carries an embedded `@font-face` and the second carries none

CASE-6 — the MCP tool takes the option
  Given  a three-node graph description and an output directory
  When   `build_scene` runs with `svg: true`
  Then   the `.svg` exists and its path is in the result

## Context
**Notes**
- Lines come out clean because the rough outlines belong to Excalidraw's own renderer;
  writing them here would be a second implementation of it.
- A PNG is not offered: rasterising text in the hand-drawn typeface needs a font
  rasteriser, which the standard library does not have.

**Current implementation**
- `scene_svg` and `render_svg` in `plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/svg.py`.
- `save(svg=True)` in `plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/gates.py`.
- `plugin-full/skills/excalidraw-diagram/scripts/test_excalidraw.py` (`CasesSvgExport`) and
  `plugin-full/skills/excalidraw-diagram/scripts/test_mcp_server.py`.


--------------------


---
id: REQ-EXCALIDRAW-865
status: draft
level: code
layer: feature
owner: Alex
satisfies: [ARCH-EXCALIDRAW-032]
---

# A large system is a set of linked diagrams

## Description
> The node budget refuses a system of five or six modules drawn as one picture. The way through
> was advice in prose: split it, by hand, into files that knew nothing of each other. The builder
> now draws the set: an overview, a diagram per part, and a click from one to the other.

Every bullet below is binding.
- `details` in a graph description maps a node id to a graph description. Each becomes a scene of
  its own, named `<name>-<node id>`, or `<name>-<its own name>` when it has one.
- The node a detail belongs to links to the detail's `.html`. The detail carries a line above its
  title that links back to the diagram it came from.
- A detail may hold `details` itself. It is split by the same rules, to any depth.
- A detail takes `seed`, `accent` and `edge_style` from the description above it, unless it sets them.
- A detail takes every role its nodes use from the nearest description above that declares it. Its
  title defaults to the title above it and the node's label.
- No two diagrams of a set share a file name, at any depth and in any letter case.
- Every scene of the set passes the gates before the first file is written. A refusal names the
  diagram at fault, and the output folder stays as it was.
- A `details` key that is no node, a detail that is not a graph, or a node with both a detail and a
  `link` raises `ValueError` naming the place.
- `Scene.link(id, href)` makes a shape or a text open `href`. It accepts a relative file, `http`,
  `https` and `mailto`. Any other scheme, or a control character, raises `ValueError`.
- A link to a file beside the page that does not exist after the set is written is a warning.
- In the viewer, a click or a tap anywhere in a linked shape opens a diagram beside the page in the
  same tab. A drag does not, and neither does a click while editing.
- The SVG wraps a linked shape and its label in an `<a>`. It drops a link whose scheme `link()` refuses.

## Cases
CASE-1 — details become linked diagrams
  Given  a description of three nodes with `details` for two of them
  When   `scene_from_spec()` builds it
  Then   three scenes are written, the overview first. Each detailed node links to its diagram,
         and each detail links back

CASE-2 — a detail looks like the diagram above it
  Given  a detail that sets no title, seed or roles, under a description that sets them
  When   the set is built
  Then   the detail's title is "<title>: <node label>", and its legend lists only the roles its
         nodes use

CASE-3 — a detail is split the same way
  Given  a detail that holds `details` for one of its nodes, and an inner node painted in a role that
         only the overview uses
  When   the set is built
  Then   the inner diagram is named after both nodes and links back to the detail. The node has the
         overview's colour

CASE-4 — a set is written whole or not at all
  Given  a set whose second diagram holds 13 nodes
  When   it is built
  Then   `ValueError` names that diagram, and the output folder is empty

CASE-5 — a malformed set names the place
  Given  a detail for an unknown node, a detail with no nodes, and a node with both a detail and a link
  When   each is built from a file
  Then   each raises `ValueError` naming the file and the entry, and nothing is written

CASE-6 — a dead link is named
  Given  a node whose `link` names a file that is not in the output folder
  When   the set is built
  Then   the files are written, and a warning names the node and the missing file

CASE-7 — a link never runs code
  Given  an element linked to `javascript:alert(1)`, plain or with a line break inside the scheme
  When   it is set with `link()`, or arrives in a scene edited elsewhere and is drawn as SVG
  Then   `link()` raises `ValueError`, and the SVG holds no such address

CASE-8 — a click opens the next diagram
  Given  the `.html` of an overview, on a wide screen and on a phone
  When   a reader clicks or taps a linked box
  Then   the page of that part opens in the same tab

## Context
**Notes**
- The links are relative, so the files of a set stay in one folder. An `.excalidraw` opened on
  excalidraw.com has no folder beside it, and its links lead nowhere.
- Excalidraw opens a link in a new tab, and on a narrow screen only from the small arrow beside the
  shape. The viewer reads the click itself for diagrams beside the page.
- CASE-8 was run in Chrome on 2026-12-24, desktop and phone sizes. The suite checks that the page
  carries the handlers.

**Current implementation**
- `levels()`, `link_ok()` and `suffixes()` in
  `plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/levels.py`; `Scene.link()` in
  `excalidraw_engine/canvas.py`; the set in `scene_from_spec()`, `excalidraw_engine/spec.py`; the
  click in `excalidraw_engine/viewer.py`; the `<a>` in `excalidraw_engine/svg.py`.
- `references/levels.md`, and `references/levels_example.json`, an invented system of five modules.
- `CasesExcalidrawLevels` in
  `plugin-full/skills/excalidraw-diagram/scripts/test_excalidraw.py`.
