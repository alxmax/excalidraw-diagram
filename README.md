# excalidraw-diagram

A Claude Code plugin that turns a description of a system, flow or architecture into an
**editable Excalidraw scene** plus a **self-contained HTML viewer**. No npm, no service,
no API key: the builder is stdlib-only Python.

You describe the thing; the skill writes `<name>.excalidraw` (imports into excalidraw.com,
every element still hand-editable) and `<name>.html` (opens by double-click). Both files
work with the network unplugged, and nothing you draw is ever sent anywhere — see
[Everything happens on your machine](#everything-happens-on-your-machine).

![How this repository works](docs/repo_map.png)

*Made with the skill, from `docs/make_repo_map.py`. Every picture below is a committed
PNG of a generator that CI runs on every push.*

## Install

The full edition, with the Python builder, its seven gates and the MCP server:

```
/plugin marketplace add alxmax/excalidraw-diagram
/plugin install excalidraw-diagram-full@excalidraw-diagram
```

The instructions-only edition, the one the Claude plugin directory lists:

```
/plugin install excalidraw-diagram@excalidraw-diagram
```

Installed `excalidraw-diagram` from this marketplace before v2.20.0? That name now
installs the instructions-only edition; install `excalidraw-diagram-full` to keep the
builder.

Then just ask. The skill triggers on its own for things like:

- "draw the architecture of this repo", "make a flowchart of this pipeline"
- "schemă excalidraw pentru …", "put the diagram in an HTML I can share"
- **"explain how X works", "I don't understand X"** — the most common case. The
  output is a teaching diagram: everyday words in the boxes, a stated reading
  direction, a legend for every colour and a glossary for every term, so someone
  who has never seen the system can read it.

### Two editions

| Edition | Plugin name | Folder | What it ships | Where it installs from |
|---|---|---|---|---|
| **Full** | `excalidraw-diagram-full` | `plugin-full/` | the skill, the stdlib Python builder with its seven gates, the MCP server, the offline viewer runtime | this repo's marketplace |
| **Instructions-only** | `excalidraw-diagram` | `plugin/` | the skill as Markdown and JSON only: Claude writes the scene JSON itself under the same layout rules and runs the seven checks by hand; the viewer is a read-only page that draws the scene as SVG, offline | this repo's marketplace and the Claude plugin directory |

The plugin directory accepts code, local MCP servers and fonts only from Verified
organizations, so the directory edition carries none of them. The full edition is the
better tool wherever it can be installed: the gates are enforced rather than followed. Both
editions carry the same version number, and `SKILL.md` in each must agree on the rules.

## Two ways to a diagram

Describe the graph and let the builder place it:

```
cd plugin-full/skills/excalidraw-diagram/scripts
python excalidraw_builder.py scene --from-json graph.json -o out/
```

`graph.json` names nodes, edges, groups and a direction — **no coordinates**.
`pack()` layers the graph by depth, orders each layer to keep connected nodes
together, and routes any edge whose straight line would cut through a box.
Feedback edges are always routed, so a cycle never cuts back across the flow.

![A diagram built from a coordinate-free description](docs/scene_from_json.png)

*The description that produced it is [`docs/repo_graph.json`](docs/repo_graph.json),
51 lines with no x or y in them. CI builds it on every push.*

Three more, each a `docs/*_graph.json` built the same way:

**How a change reaches the people who installed the plugin** —
[`docs/ci_graph.json`](docs/ci_graph.json): a branch, a pull request, five CI jobs in
parallel, and the dashed way back when one fails.

![Branch, pull request, five CI jobs, merge](docs/ci_flow.png)

**How the layout ratchet decides** —
[`docs/ratchet_graph.json`](docs/ratchet_graph.json), top to bottom: the test that lets
a layout count go down but never up.

![The layout ratchet](docs/layout_ratchet.png)

**A Mermaid flowchart, drawn as an editable scene** —
[`docs/mermaid_graph.json`](docs/mermaid_graph.json) is this Mermaid source, translated
line by line as
[`references/mermaid_to_graph.md`](plugin-full/skills/excalidraw-diagram/references/mermaid_to_graph.md)
describes:

```mermaid
flowchart TB
  C([Customer]) -->|checks out| Cart[Cart service]
  Cart --> Stock{in stock?}
  Stock -->|yes| Pay[[Payment provider]]
  Stock -->|no| Back[Back-order email]
  Pay --> Paid{paid?}
  Paid -->|yes| Ship[Warehouse ships]
  Paid -.declined.-> Cart
```

![The Mermaid flowchart as an Excalidraw scene](docs/mermaid_checkout.png)

Or write a short Python generator against the `Scene` API, for a diagram whose
layout itself carries meaning — stacked layers, a lane per tool, a poster. Both
paths end at the same seven gates.

```python
s = Scene(seed=7)
a = s.box("Client", (40, 60), paint="grey")
b = s.box("API gateway", (320, 60), paint="blue")
s.arrow(a, b, label="request")
s.save("auth_flow", out_dir="out", gates=Gates.strict())
```

## Bringing a diagram up to date

Every diagram keeps its recipe: the `graph.json`, SQL file, dbt project or script it was made from,
the day and the commit. One command makes it again from that source as it is now:

```
python plugin-full/skills/excalidraw-diagram/scripts/excalidraw_builder.py rebuild docs/auth_flow.excalidraw
```

A text can also take its value from a file, so a port changed in `docker-compose.yml` changes in the
diagram at the next `rebuild`:

```json
"values": {"port": {"file": "../docker-compose.yml", "at": "services.api.ports.0"}},
"nodes": [{"id": "api", "label": "API", "sublabel": "port {{port}}"}]
```

With `"purpose": "reference"` the title says the day the diagram was last drawn. With `"decision"`
and a `date` it says when the decision was taken, and `rebuild` leaves it as it was.

Nothing changed in the source means nothing changes in the file. A diagram you edited by hand is
refused, not overwritten, and a script runs only when you add `--run`.

A diagram may come from someone else, so `rebuild` follows the paths in it only inside the diagram's
folder and its git repository. With no repository, keep the `graph.json` in the diagram's folder;
from anywhere else, `rebuild` cannot read it again.

## MCP tools

Installing the plugin also registers an MCP server (`plugin-full/.mcp.json`), so an assistant
can call the builder as tools instead of shelling out: `build_scene` takes the same graph
description as `scene --from-json`, plus `render_html`, `rebuild`, `discover_repo`, `data_model`
for a SQL script or dbt project, and `graph_schema` for the description format. It speaks
JSON-RPC over stdio and, like the builder, needs nothing but Python.

## Why a builder rather than an LLM writing JSON

Excalidraw's format is picky in ways that are easy to get wrong and hard to see: bound
arrows need reciprocal ids on both shapes, `seed` and `versionNonce` drive the hand-drawn
look, and a scene with overlapping boxes renders as a mess rather than an error.

So the model does not author JSON. It writes a short Python script against a small
`Scene` API, and the builder owns the invariants and **checks its own output**:

```
$ python plugin-full/skills/excalidraw-diagram/scripts/excalidraw_builder.py
wrote /tmp/excd/smoke.excalidraw /tmp/excd/smoke.html
OK smoke test (legend/role/align/distribute/path-bg/crossing-gate/design-gates/elbow)
```

That smoke run renders every shape, runs the auto-layout and asserts nothing overlaps and
no connector crosses another. It exits non-zero on a layout regression, which is the
failure a unit test does not catch: the JSON is still perfectly valid when the diagram is
unreadable.

At `save()` time the builder runs seven gates: overlapping shapes, arrows crossing an
unrelated box, a fill colour missing from the legend, text spilling out of its box, captions
overlapping, arrows too short to draw, and arrow labels wider than their connector. Two of
them raise by default; the other five warn until `Gates.strict()` turns them into hard
failures. Three design gates give advice rather than name defects and only ever warn: `focus`
(more than two accent-coloured shapes or four role colours), `orthogonal` (a bound arrow with a
diagonal leg) and `small_text` (a region so large that its text cannot be read when it is shown
whole). A fourth, `node_budget`, refuses more than 12 nodes in a region or 40 in a file: a system
that large is drawn as linked diagrams, an overview and one per part
([`references/levels.md`](plugin-full/skills/excalidraw-diagram/references/levels.md)).

![An overview, and the diagram that a click on its Loans box opens](docs/levels_overview.png)

![What save() refuses, next to what it writes](docs/gate_demo.png)

The left half only exists because `docs/make_gate_demo.py` passes `Gates(overlap="warn")`.
Without it, this is what the run prints instead of writing a file:

```
ValueError: 1 overlapping shape(s): 'ingest' overlaps 'parse'. Move the coordinates apart, wrap a grouping shape with container=True, or pass Gates(overlap='off') if intentional.
```

## What is in here

```
plugin-full/skills/excalidraw-diagram/
  SKILL.md                  the authoritative contract (Claude Code), 196 lines
  SKILL.universal.md        the same, for any assistant
  scripts/excalidraw_builder.py   the import name and CLI — stdlib only, no dependencies
  scripts/excalidraw_engine/      the builder, one module per responsibility
  scripts/mcp_server.py           the MCP server over the same entry points
  scripts/test_excalidraw.py      the builder's tests, every example included
  references/builder_api.md       every call, the graph.json schema
  references/worked_examples.md   the repo-poster recipe and ❌ → ✅ variants
  references/levels.md            a large system as linked diagrams, with a worked example
  references/excalidraw_format.md the file-format notes the builder encodes
  examples/make_*.py        nine worked generators, each runnable on its own
plugin-full/.mcp.json       registers the MCP server on install
plugin/                     the instructions-only edition: Markdown, JSON and the icon
requirements/               the skill's requirement corpus, checked in CI
docs/make_*.py, *_graph.json + *.png  what the pictures in this README are built from
scripts/check_versions.py   plugin.json and marketplace.json must agree
```

## The examples are the documentation

Each generator under `examples/` runs standalone and writes into a directory you name:

```
python plugin-full/skills/excalidraw-diagram/examples/make_iso5807_flowchart.py out/
```

They are exercised in CI, so a generator that stops working is a build failure rather than
a stale snippet. Read one before writing your own; they are shorter than the format notes.
Every CI run also uploads a **gallery** artifact with each example's `.excalidraw` and
`.html`, built from that commit.

### `make_explainer.py` — a teaching diagram for a reader with no context

The shape the skill reaches for when someone says "explain how X works" — here turned on
the skill itself: read top to bottom, everyday words, a legend and a glossary that decode
everything on the canvas.

![Explainer](docs/explainer.png)

### `make_full_architecture.py` — a layered repo poster

This repo, drawn by the builder it documents. Structure, workflows, integration, data
schema: one stacked section per layer, a lane per authoring path, one legend for the
whole poster.

![Full architecture](docs/full_architecture.png)

### `make_iso5807_flowchart.py` — an ISO 5807 flowchart

How the builder turns a description into two files, in standard flowchart symbols:
terminator, preparation, data, process, predefined process, decision and the on-page
connector.

![ISO 5807 flowchart](docs/iso5807_flowchart.png)

### `make_excalidraw_skill_flow.py` — how the skill itself runs

![Skill flow](docs/skill_flow.png)

## Sequence, state and entity-relationship diagrams

Three more diagram types, again with nothing new in the builder. Each generator asserts
the geometry or the logic no gate can see.

`plugin-full/skills/excalidraw-diagram/examples/make_sequence_diagram.py`: signing in, as
messages between a browser, a gateway, an auth service and a database. Participants are
boxes, lifelines and messages are unbound `path()` lines, the `alt` fragment is a
`frame()`. The script asserts that every message ends on a lifeline and that time only
runs downwards.

![A sequence diagram of signing in](docs/sequence_diagram.png)

`plugin-full/skills/excalidraw-diagram/examples/make_state_machine.py`: the life of an online
order. States and events are a graph, so `pack()` places them and routes the one event
that goes back. The script asserts that every state is reachable and that only final
states are dead ends.

![A state machine of an order's life](docs/state_machine.png)

`plugin-full/skills/excalidraw-diagram/examples/make_er_diagram.py`: the tables behind a small
shop. A coloured header box over a body box listing the columns is one table, and a
headless arrow labelled `1 x : N y` is one relationship. The script asserts that the
foreign keys and the drawn relationships agree, both ways.

![An entity-relationship diagram of a small shop](docs/er_diagram.png)

## A data model, drawn from its SQL and reviewed

The full edition reads a SQL script or a dbt project and draws its tables:

```
cd plugin-full/skills/excalidraw-diagram/scripts
python excalidraw_builder.py data-model --from-ddl ../examples/data_model/shop_demo.sql -o out/ --name "A small shop, reviewed"
```

Each table gets a role (fact, dimension, bridge) from its names and keys, with a confidence. A
`review:` line in a box names a modelling problem, and the glossary explains it. The script,
[`shop_demo.sql`](plugin-full/skills/excalidraw-diagram/examples/data_model/shop_demo.sql), has
four problems planted in it. CI draws it on every push.

![Six shop tables with their roles and four review findings](docs/data_model.png)

## Timing diagrams, with no timing code in the builder

Both generators live in `examples/`, so the test suite runs them and holds them to the
same seven checks as every other example. The builder has no waveform primitive and needs
none: a trace is an unbound
`path(points, heads="none")` polyline, a bus value is a `box()` placed at an exact
`(x, y, w, h)`. The gates never inspect an unbound trace, so each generator asserts its
own geometry: clock edges land on the bit grid, every trace stays in its row.

`plugin-full/skills/excalidraw-diagram/examples/make_timing_diagrams.py`: how a byte
travels on SPI, I2C and UART.

![SPI, I2C and UART timing diagrams](docs/timing_diagrams.png)

`plugin-full/skills/excalidraw-diagram/examples/make_autosar_timing.py`: a button
debounce, an AUTOSAR Dem counter-based
debounce with its fault detection counter, and an ECU turn-on / turn-off.

![Debounce and ECU power-state timing diagrams](docs/autosar_timing.png)

## Everything happens on your machine

Nothing you draw leaves the computer you draw it on. There is no account, no upload, no
telemetry and no call home — not while building, and not while viewing.

**Building.** The builder is stdlib-only Python that reads your description and writes two
files. It imports no HTTP client at all: `grep -rnE --include=*.py "urllib\.request|http\.client|socket"`
over `excalidraw_engine/` comes back empty. The MCP server is the same code over stdio, a pipe
between two local processes. Nothing is installed at build time either, from npm or PyPI.

**Viewing.** The `.html` carries its own renderer: the pinned Excalidraw build, React and
the fonts are vendored in
[`plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/runtime/`](plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/runtime/)
and inlined into the page, so opening it issues **zero network requests** — verified by
rendering a generated page in Chrome with a net log, with DNS pointed at nothing. It costs
about 1.6 MB per page. `--cdn` writes the ~100 KB page that loads the same runtime from
unpkg instead; that one tells unpkg your IP and user agent when it opens, and nothing else
— the diagram is embedded in the file either way and is never uploaded.

**The `.excalidraw` file** is local JSON. Dragging it onto excalidraw.com loads it in your
browser; it reaches Excalidraw's servers only if *you* use Share link, live collaboration
or Excalidraw+, which are explicit clicks, not something the file does.

**The two ways a viewer can still reach the network**, both of them your own action: the
toolbar's Library browser fetches from `libraries.excalidraw.com`, and a scene containing
an *embed* element (a tweet, a video) loads that embed from its host. Neither happens to a
scene this builder produced unless you add one.

## Requirements

Python **3.9+**, standard library only. That floor is the oldest version CI runs, not the
oldest the code happens to work on: a floor nothing tests is a claim, not a guarantee.

## Licence

Apache License 2.0 — see [LICENSE](LICENSE). Use it, change it, ship it. Releases up to v2.5.0 were published under MIT.
