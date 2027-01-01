# Builder API — the full reference

The `Scene` API behind `scripts/excalidraw_builder.py`, the two ways to import it,
the value objects every call shares, and every signature. `SKILL.md` states the
rules; this file is what you look things up in while writing a generator.

## Importing the builder

**Inside the plugin** (e.g. an `examples/` script): use a relative path.

```python
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from excalidraw_builder import Font, Gates, Paint, Scene
```

**In an external repo** (a generator script that lives in your own project,
not inside the plugin directory): use the dynamic resolver below. It scans
the plugin cache, picks the **highest installed semver**, and imports from
there. This survives any plugin update without ever needing to edit the script.

```python
import sys, os, glob, re

def _builder_path():
    # a non-default config dir (CLAUDE_CONFIG_DIR) first, then ~/.claude
    roots = [os.environ.get("CLAUDE_CONFIG_DIR"), os.path.expanduser("~/.claude")]
    hits = [h for root in roots if root
            for h in glob.glob(os.path.join(root, "plugins", "cache",
                                            "excalidraw-diagram", "excalidraw-diagram*",
                                            "*", "skills", "excalidraw-diagram", "scripts"))]
    if not hits:
        raise RuntimeError(
            "builder not found — run: /plugin install excalidraw-diagram-full@excalidraw-diagram"
        )
    def _ver(p):
        m = re.search(r"(\d+)\.(\d+)\.(\d+)", p)
        return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)
    return max(hits, key=_ver)

sys.path.insert(0, _builder_path())
from excalidraw_builder import Font, Gates, Paint, Scene
```

**Never hardcode a version number** (e.g. `1.32.0`) in the path — the plugin
cache keeps every version ever installed and the script will silently keep
using an old API after any update. The resolver picks the newest, so a script
written for 1.x stops running once 2.x is installed: migrate it with the table
at the end of this file.

## Minimal example

```python
from excalidraw_builder import DASHED, Gates, Scene   # imported as shown above

s = Scene(seed=7)                 # normal font, clean lines (the readable default)
# Scene(typeface="hand", sketch=True) for the classic whiteboard look instead
s.title("Auth flow", (40, -40), font=32)

a = s.box("Client",       (40, 60),  paint="grey", sublabel="web/app.js")
b = s.box("API gateway",  (40, 240), paint="blue", sublabel=":8080")
c = s.box("Auth service", (40, 420), paint="violet")
d = s.diamond("Token\nvalid?", (360, 410), paint="accent")   # the one focal node
ok = s.box("200 OK", (680, 300), paint="green")
err = s.box("401",   (680, 520), paint="red")

s.arrow(a, b, label="request")
s.arrow(b, c, label="verify")
s.arrow(c, d)
s.arrow(d, ok, label="yes", elbow=True)                 # right angles, not a diagonal
s.arrow(d, err, label="no", paint=DASHED, elbow=True)

s.save("auth_flow", out_dir="docs", gates=Gates.strict())
```

## The three values every call takes

**`at` — where it goes.** One value, never separate x/y/w/h arguments:

| You pass | It means |
| --- | --- |
| `(x, y)` | the top-left point; a shape call sizes it by the shape's default |
| `(x, y, w, h)` | the exact box |
| `Rect(x, y, w, h)` | the same, as an object (`.right`, `.bottom`, `.cx`, `.cy`) |

`s.rect(node_id)` hands back the `Rect` a placed node occupies, so the next shape
can be positioned from it (`s.rect(clear).y`).

**`paint` — how it is coloured.** `Paint(fill=None, stroke=None, dashed=False,
group=None)`. A bare string is the element's *natural* colour: a shape's fill, a
connector's stroke. So `paint="blue"` on a box and `paint="red"` on an arrow both
do the obvious thing. `DASHED` is `Paint(dashed=True)`. A colour is a palette
name, a hex string, a role declared with `Scene(roles=…)`, or `"accent"`: the
scene's focal colour (`Scene(accent="orange")`, the default), for the headline
path and at most two focal nodes. A role may itself be declared as `"accent"`.
Shapes that share `Paint(group=…)` move together in the editor and count as one
node for the node budget (the cells of one waveform row, a framed trio).

**`font` — how its text is set.** `Font(size=None, color=None, align=None)`. A bare
number is a size. A field left `None` keeps the calling method's own default, so
`label(..., font=14)` stays grey and centred, `title(..., font=Font(align="center"))`
keeps title size. A centred `label()` or `title()` treats the x of `at` as the text's
centre (`"right"`: its right edge), so pass the coordinate it should be centred on.

## The `scene --from-json` description

`python scripts/excalidraw_builder.py scene --from-json graph.json -o out/` is the
short path: you say what the parts are and what connects to what, `pack()` works out
where everything goes, and the same gates judge the result. Nothing here carries a
coordinate. Every key maps to one `Scene` call, so the JSON can never drift away from
the API above. The MCP tool `build_scene` takes the same object as its `graph`.

```jsonc
{
  "name": "auth_flow",                 // output basename (default: the file's stem)
  "title": "Auth flow",                // -> title()
  "subtitle": "Left to right: ...",    // -> label(), one line, say the direction
  "direction": "LR",                   // "LR" = layers are columns, "TB" = rows
  "edge_style": "orthogonal",          // or "straight" (the default): see below
  "gap": 140,                          // px between two layers (the default)
  "seed": 7,                           // byte-identical re-runs; set it if committed
  "accent": "orange",                  // the focal colour; a fill of "accent" uses it
  "takeaway": "one writer, many readers",  // -> takeaway(), under the subtitle
  "purpose": "decision",               // -> purpose(), over the title; or "reference", with no date
  "date": "2026-05-31",                // the day it was decided
  "values": {                          // a text read from a file, for {{version}} in any text
    "version": {"file": "../package.json", "at": "version"}
  },
  "roles": {"service": "blue"},        // colour = meaning
  "nodes": [
    {"id": "api", "label": "API gateway {{version}}", "fill": "service", "kind": "process",
     "sublabel": "api/gateway.py", "step": 1},  // code-type second line; ① on the label
    {"id": "old", "label": "archived", "fill": "#5c2d91",
     "font": {"size": 15, "color": "#ffffff"},
     "link": "https://example.com/old"}        // what a click opens: a web address, or an .html beside it
  ],                                   // kind: any box() shape name; font: size/color/align;
                                       // max_chars: wrap width of the label (default 22)
  "edges": [
    {"src": "api", "dst": "auth", "label": "verify", "dashed": false, "flip": false}
  ],
  "groups": [{"label": "the service", "members": ["api", "auth"]}],
  "notes": [{"target": "api", "text": "why every call passes here"}],  // <= 2, note()
  "legend": true,                      // -> legend() from `roles`
  "glossary": [["back edge", "an arrow returning to an earlier step"]],
  "details": {                         // a graph of its own for a node: a second diagram,
    "api": {"nodes": [{"id": "route"}]}    // <name>-<node>, that its box opens (levels.md)
  },
  "oversize": "printed on one sheet"   // only past 12 nodes a region or 40 a file: why it stays whole
}
```

`details` splits a system too large for one picture: every entry is a graph description, may hold
`details` itself, and becomes a scene of its own that links back. The whole set is written, or, if
one diagram fails a gate, nothing. See [`levels.md`](levels.md).

**`values`: a text read from a file.** A port typed into a diagram stays as it was when the
configuration changes. Name the file and the place instead, and write `{{name}}` in a text:

```json
"values": {
  "port":    {"file": "../docker-compose.yml", "at": "services.api.ports.0", "match": "^\\d+"},
  "timeout": {"file": "../deploy/nginx.conf", "match": "proxy_read_timeout (\\S+);"}
}
```

- `file` is relative to the `graph.json`. For `build_scene` and `scene_from_spec()`, which have no
  file, it is relative to the output folder.
- `at` leads to one value in a `.json`, `.yml` or `.yaml` file: the keys and list positions with dots
  between them, or a list of steps when a key has a dot in it. The text is the one in the file: `1.10`
  stays `1.10`. YAML with anchors cannot be read this way; use `match`.
- `match` is a regular expression, for any text file or for a part of what `at` found. It gives its
  group, or all of it when it has none, and must find one value. `^` and `$` are the ends of a line.
- `{{name}}` goes in a title, subtitle, takeaway, label, sublabel, note, glossary entry or link, in
  `details` too. Not in an id: a file must not change which box an arrow meets.
- A value that is not there, is used nowhere, or is not one short line is an error, and nothing is written.
- **Everything a value names is drawn**, so never point one at a password.

`rebuild` reads the files again. When the diagram is drawn from the copy it keeps, a file that is gone
leaves the value as it was, with a notice, and a file outside the project is not read.

**`purpose`: how far to trust it.** A reader takes any diagram for the present state. `"reference"` puts
"Reference, drawn 2026-05-31" over the title: the diagram is made again from its source, and the day
is that of its last change. It is refused when it could never be made again: no `graph.json` or script
in the project, and no value read from one. `"decision"` needs a `date` and puts "Decision of
2026-05-31": the diagram shows what was decided then. `rebuild` refuses to draw it differently under
the same date. A new decision gets its own date, or `--force` draws over the old one.

`pack()` layers the graph by how deep each node sits, orders each layer to keep
connected nodes near each other, and then decides per edge: a straight arrow when its
line clears every other box, a routed connector otherwise. Feedback edges are always
routed, so a cycle never cuts back across the flow.

`"flip": true` on an edge lays it out as if it ran from its target to its source, so its source
sits in the layer after the target. The arrow is still drawn source to target. Two sources that
point at the same targets, one flipped, then sit one before and one after them and their arrows
do not cross; a node that only flipped edges reach sits beside the nearest of them. Use it with
the `"straight"` edge style. Without the key nothing changes.

`"edge_style": "orthogonal"` is the recommended style: no connector runs on a
diagonal. It stays opt-in rather than the default because the frozen layout corpus
(`scripts/layout_corpus/`) and the data-model star layout were tuned on straight edges,
and switching every existing description would move their labels. It draws every edge
between neighbouring layers as a bus instead: a trunk in the gap beside its source and a square branch into each target,
with the label on the branch. It is the shape for a tree or a dependency map, where one
node fans out to many; every leg lies in the gap between two layers, so none can cut
a box. The legs are unbound lines, so dragging a box in the editor leaves them behind.

A label left without a colour is black, or white on a fill too dark for black to
reach 4.5:1 contrast, so a dark role needs no `font`. A `diamond` or `decision` node is
sized so its wrapped question sits inside the rhombus; `w` and `h` still override it.
Each placed shape carries `customData: {"id": <node id>}`, which survives an edit in the
viewer, so a scene that comes back edited can be matched to the description by id.

Call `s.pack(nodes, edges, groups=…, options=PackOptions(direction="TB"))` directly
when you want the auto-layout inside a generator that also draws things by hand.
`scene_from_spec(spec, out_dir, name=None)` builds a description already in memory.
An entry of the wrong type (`nodes[0] must be an object, not null`) and a group that names an
unknown node or no node are errors. `pack()` then compares the drawing with the description
and raises `ValueError` if a node, an edge, a group or one of their labels is not in it.

## The `data-model` command

`python scripts/excalidraw_builder.py data-model --from-ddl schema.sql -o out/` reads
SQL DDL and draws the tables: one node per table, one arrow per pair of tables a
foreign key joins (from the table holding the key to the table it references; several keys
between the same two share it). It builds the same graph description
`scene --from-json` takes, so layout and gates are unchanged. Standard library only.

- **Reads:** `CREATE TABLE` (columns, inline or table-level `PRIMARY KEY` / `REFERENCES`)
  and every key and column an `ALTER TABLE ... ADD` lists, in PostgreSQL, SQL Server (`GO`,
  `WITH CHECK ADD`, `CLUSTERED`, no separators) and generic SQL. Other statements are ignored. A `CREATE TABLE`
  it cannot read (`AS SELECT`, a duplicate, an `ALTER` on an unknown table) or a `REFERENCES` it
  did not understand is an error naming the file and the statement, and nothing is written.
- **Names:** CamelCase and snake_case are recognised alike (`CustomerKey`, `customer_key`).
- **Partitions:** PostgreSQL's `ATTACH PARTITION` and `PARTITION OF` pieces are drawn as the table
  they belong to, with "in N partitions" in its box.
- **Roles:** each table is a fact (blue), dimension (green), bridge (violet) or unknown
  (grey), shown under its name with a confidence, e.g. `fact · 100%`. The glossary holds
  the reason for every role. The name prefix (`fact_`, `dim_`, `stg_`) is one piece of
  evidence; the rest is foreign keys, numeric measures and descriptive columns. A table of only keys
  that joins two tables is a bridge or a factless fact: a calendar among the two or an event's name
  (`enrollment`, `attendance`) says factless fact, a link's name (`map`, `xref`) says bridge, and
  with no hint it stays a bridge at about 12%.
- **Facts on both sides:** with two or more fact-like tables (facts and bridges) the layout tries which
  of them to draw on the far side of the dimensions and keeps the choice with the fewest routed edges,
  then the fewest crossing pairs; every second one in schema order is the baseline, and the answer
  beyond eight fact-like tables or when the schema is too large to try them all. With many facts crossings can remain: on a five-fact schema
  the search leaves 2 crossing pairs and no routed loop, where alternating sides leaves 9 and 1.
- **A large schema:** above 25 tables with two or more fact-like tables, each of them also gets a scene
  of its own, `<name>-<table>`: the table, everything its keys reach, and what the review found on them. The whole is always
  drawn too. 100 tables take 2 to 4 seconds, stars included.
- **One fact with many dimensions** has half of them on each side, and the columns move apart until every
  arrow runs straight. A star small enough to need neither is one column, as before.
- **A key to its own table** (an employee's manager) is a line in the box, "points at itself:
  manager_id", defined in the glossary; no arrow is drawn for it.
- **Outside the star:** a table the rules could not place (role unknown) that no foreign key and no
  `ref()` line joins is drawn in one frame labelled "outside the star", not as a box that looks forgotten.
  A line routed round the diagram is grey, and dashed only when its own edge is, so it is not mistaken
  for a dashed relation.
- **Explains itself:** a stranger needs nothing else. The subtitle says how to read the picture;
  the legend gives each colour a plain meaning; the glossary defines only the terms
  that appear (fact, dimension, PK, SCD type 2 ...) in everyday words, then says "Why X is a
  dimension" for every table. An arrow names its
  key column only for a one-fact schema without `--columns`, and only while the names have room; otherwise the subtitle says to add
  `--columns`, because crossing arrows would stack their labels.
- **Review:** a `review:` line in the box of a table names the rules it breaks, and a "Review of" row
  in the glossary explains each finding. Rules:
  `grain` (a fact without a primary key), `surrogate-key` (a dimension keyed by a source
  id), `scd2` (changing attributes with no `valid_from` / `valid_to`), `orphan-fk` (a key
  to a missing table or column), `snowflake` (a dimension normalised into sub-dimensions),
  `fk-type` (a key whose type differs from the key it points at; aliases and lengths do not count),
  `degenerate-dimension` (a dimension holding nothing but its key), `junk-dimension` (a dimension
  holding only flags), `conformed-dimension` (a fact sharing no dimension with any other fact) and
  `many-to-many` (a `*_ids` column, or an array named like a key, with no bridge table).
- **Warehouse advice:** `surrogate-key`, `snowflake`, `scd2` and `conformed-dimension` run only on a
  schema that looks like a data warehouse: a `fact_` / `dim_` table, a referenced table keyed by
  `*_key` / `*_sk`, a referenced calendar with year or month columns, or a role set with `--roles`.
  Otherwise a second subtitle line says they were skipped. A dbt project always runs them.
- **`--from-dbt <project>`:** draws a dbt project instead of a DDL file (exactly one of the
  two). One node per model under `models/` (a `.sql` file or a `schema.yml` entry). A
  `relationships` test on a column becomes a foreign key, so it is classified and reviewed
  like any DDL key; a column with both `unique` and `not_null` tests is the primary key;
  `data_type` gives the column type. A `ref()` in a model's SQL is lineage, drawn only with `--lineage`
  (off by default: on a real project those lines outnumber the foreign keys), as a dashed
  line labelled `ref` from the model to what it is built from (not drawn when a foreign key
  already joins the pair). Without `data_type` a model has no typed columns and may classify as unknown:
  use `--roles`. `schema.yml` is read by a YAML subset reader (maps, lists, scalars, flow
  collections, `|` / `>` blocks); anchors, tags, tabs, repeated keys and multiple documents
  are errors naming the line. Output goes to `-o`, or the current folder.
- **`--lineage`** (with `--from-dbt` only): see above. The mapping always states what each
  model is built from, with or without it.
- **`--mapping <file.md>`** (with `--from-dbt` only): also writes a source-to-target mapping.
  One section per model, upstream first; one row per column the model's SELECT produces
  (then any column schema.yml declares that the SQL does not), with its source
  (`model.column` or `source.table.column`), the transformation (`copy`, `rename`, or the
  expression as written) and the rule (its schema.yml tests). A column is traced through
  aliases, joins and every CTE to the models and source tables underneath, never to a CTE's
  name; a bare name over several relations goes to the one relation known to hold it. A
  union, Jinja control flow such as a `{% for %}` loop, a subquery in FROM, a CTE it cannot
  read, an unaliased expression or a column no single relation is known to hold is marked
  **needs review** with the reason, never guessed. The file is written only after the scene
  has passed its gates.
- **`--name <title>`:** the diagram's title and its output file name; without it, the input's own
  name (a dbt project's folder, a DDL file's stem).
- **`--columns`:** lists each table's columns under its name, `PK` / `FK` marked, in the
  order the DDL declares them. Off by default; it makes every node taller.
- **`--roles roles.yml`:** corrects the classifier. Flat `table: role` lines (fact,
  dimension, bridge, unknown), `#` comments and optional quotes; the plugin carries no
  YAML parser, so anything richer is an error naming the line. The table gets the role at
  confidence 1, labelled `set by you`, and the glossary keeps what the rules had said. The
  review rules use the new role. A table the schema does not define is an error.
- **Python:** `parse_ddl(sql)` in `excalidraw_engine.ddl`, `read_dbt(dir)` in `excalidraw_engine.dbt`,
  `parse_yaml(text)`, `mapping_markdown(dir)` in `excalidraw_engine.mapping`, `parse_roles(text)`,
  `classify_tables(tables, overrides=None)`, `review_tables(tables, roles)`,
  `graph_from_tables(tables, columns=False, overrides=None, lineage=())`,
  `scene_from_ddl(path, out_dir=None, **options)` and `scene_from_dbt(dir, out_dir=None, **options)`:
  the options are the fields of `DrawOptions` (name, offline, svg, columns, roles_path) and, for dbt,
  `DbtOptions` (also mapping_path, draw_lineage); an unknown one is a `TypeError`. Output is byte-stable: one schema, one pair of
  files.
- **Limits:** the roles and the `scd2` rule are heuristics on names and structure, and
  the diagram lays the fact in one column with its dimensions beside it, not around it.

## Every call

| Call | Draws / returns |
| --- | --- |
| `Scene(typeface="normal", sketch=False, background="#ffffff", seed=None, roles=None, accent="orange")` | the canvas. `typeface`: normal, hand or code. `seed=<int>` → byte-stable file for git. `accent`: the focal colour `paint="accent"` resolves to; `None` turns the accent count off |
| **Shapes** — each returns a node id | |
| `s.box(text, at, paint=…, font=…, shape="rectangle", container=False, sublabel=None)` | a labelled shape; `container=True` exempts a wrapper from the overlap gate. `sublabel`: a technical second tier (file, port, command) under the name, code typeface at 14px, grouped with the shape; the `overflow` gate checks both tiers fit |
| `s.ellipse(text, at, …)` / `s.diamond(text, at, …)` | the same with that shape |
| `s.process` / `terminator` / `decision` / `data` / `predefined_process` / `preparation` / `connector` `(text, at, …)` | ISO 5807: rectangle / stadium / diamond / parallelogram / framed box / hexagon / small circle, each with its own default size |
| `s.frame(at, paint=…)` | a rounded container drawn *behind* everything so far (`at` is `(x, y, w, h)`) |
| **Placing several** — each returns the ids in order | |
| `s.arrange(items, at, across="x", cell=None, gap=None, connect=False)` | `across`: `"x"` a row, `"y"` a column, an int a grid of that many columns. Default gap 80 / 60 / `(40, 30)` |
| `s.row(items, at, …)` / `s.column(items, at, …)` / `s.grid(items, at, cols, …)` | `arrange()` with `across` filled in |
| `s.pipeline(steps, at, gap=80, band=None, font=…, connect=True, numbered=False, line=None)` | a horizontal flowchart band on one midline, chained with arrows. `numbered=True` opens each step with ①②③; `line="accent"` paints the chaining arrows as the headline path |
| `s.enclose(ids, label=None, pad=24, paint=None, caption=None)` | a frame sized around placed nodes — dashed unless `paint` is given; the caption goes where no arrow already drawn crosses it, so draw the arrows first → frame id |
| `s.lane(ids, label, pad=24, paint=None, caption=None)` | a solid frame with a top-left header, one per actor or tool → frame id |
| `s.align(ids, axis)` / `s.distribute(ids, axis, gap=40)` | move placed nodes (and their labels); `axis`: left/right/center_x/top/bottom/center_y, or `"x"`/`"y"` |
| **Text and keys** | |
| `s.title(text, at, font=…)` | a heading: 28px, left-aligned on `at` |
| `s.label(text, at, font=…)` | a caption: 14px, grey, centred on `at` |
| `s.section(heading, x=40, gap=70, font=…) → y` | a heading below *all* content so far; returns the y for this region's shapes. The viewer gives each heading a button |
| `s.role(name, colour)` | declare a semantic colour so `paint="agent"` works and `legend()` can list it |
| `s.legend(entries=None, at=(0, 0), title="Legend", font=…)` | colour → meaning key; `entries=[(label, colour), …]` or omit for the roles |
| `s.glossary(entries, at, title="Glossary", font=…)` | term → meaning key; overlap-checked like a box |
| `s.takeaway(text, at, font=…)` | the one line a reader should remember, under the subtitle: 18px black, opened by "Takeaway:" |
| `s.purpose(kind, at, date=None, font=…)` | "Decision of <date>" or "Reference, drawn <day>" over the title, 16px, grey; `kind` is `"decision"`, which needs `date="2026-05-31"`, or `"reference"`, which takes none. One per scene |
| `s.link(id, href)` | a click on that shape or text opens `href`: the `.html` of a diagram beside this one, in the same tab, or a web address. Any other scheme is a `ValueError` |
| `s.note(text, target, at=None, font=…)` | a margin note saying WHY, joined to `target` by a dashed right-angle leader. Omit `at` and it goes in the margin level with the target (right, left, then below, above) where its leader cuts no shape and no frame the target is outside of. In a diagram with lanes, explain a node in the outer lane, or pass `at` to set the note inside the node's own lane. At most two per scene; a third raises `ValueError`. The note is overlap-checked; the leader is judged by the `crossing` gate |
| **Connectors** — each returns its id | |
| `s.arrow(src, dst, label=None, paint=…, heads="end", curve=False, elbow=False)` | a bound arrow node → node; `heads`: end, start, both, none. `elbow=True` draws it with right angles only: one straight leg when the shapes share a row or column, else three legs turning in the gap between them, with the label on the middle leg. Each elbow end takes its own point on the side it meets, 24px from any other, so arrows into one box never share an attach point. It stays bound, so moving a box in the editor keeps it attached |
| `s.path(points, label=None, paint=…, heads="end")` | an unbound connector through absolute `(x, y)` points; its label gets an overlap-checked knock-out panel |
| `s.free_arrow(p0, p1, …)` | `path()` with two points |
| `s.route_under(src, dst, drop=70, label=None, paint=…)` | a dashed grey feedback connector below the row |
| **Graph layout** | |
| `s.pack(nodes, edges=(), groups=(), at=(40, 0), options=None) → {id: node id}` | the coordinate-free layout; `PackOptions(direction, gap_major, gap_minor, lane_gap, font_size, edge_style)` |
| **Inspection and save** | |
| `s.bounds()` / `s.rect(node_id)` | `(min_x, min_y, max_x, max_y)` of everything / one node's `Rect` |
| `s.check_overlaps()` `check_arrow_crossings()` `check_legend_coverage()` `check_text_overflow()` `check_text_overlaps()` `check_short_arrows()` `check_arrow_label_fit()` | the seven checks, each a list of offenders, `[]` when clean. `check_overlaps()` also names a box inside an `enclose()` frame that was not enclosed; `check_arrow_crossings()` also names an arrow through a frame caption, and judges an elbow arrow, a note leader or an edge `pack()` routed along its actual legs. A connector may cut at most 12px of another box |
| `s.check_focus()` `check_node_budget()` `check_orthogonal_arrows()` `check_small_text()` | the four design checks. `check_focus()`: `[(kind, count, names)]` for more than 2 accent-coloured shapes or more than 4 role fills beside neutral grey and the accent. `check_node_budget()`: `[(region, count)]` for a `section()` region (the whole scene without one) or an `enclose()` frame past 12 nodes, and for the whole file past 40. `check_orthogonal_arrows()`: `[(src, dst)]` for a bound arrow with a diagonal leg. `check_small_text()`: `[(region, body px, px shown, px that would read)]` for a region whose median text falls under 6.5px when it is shrunk to fit a 1500 by 800 window |
| `s.save(basename, out_dir=".", gates=None, offline=None, svg=False) → (excalidraw, html[, svg])` | runs the gates and writes both files, once, with the recipe `rebuild` reads; `svg=True` also writes `<basename>.svg` and returns it third |
| `read_value(path, at=None, match=None) → text` | one value from a file, by the rules of `values`: in a generator, `s.box("port " + read_value("docker-compose.yml", "services.api.ports.0"), …)` |
| `fit_text(text, size=14, max_chars=20, min_size=(120, 48)) → (wrapped, w, h)` | wrap a label and size a box that will not overflow; a `\n` in `text` is kept as a line break |

**Gates.** `Gates(advisory="warn", hard="error", design="warn", oversize=None, **per_gate)` sets each
gate to `"error"` (raise), `"warn"` (print to stderr) or `"off"`. The hard gates are
`overlap` and `short_arrows`; the advisory ones `crossing`, `legend`, `overflow`,
`text_overlap`, `label_fit`. `Gates.strict()` puts those seven at `"error"` — ship with
it. `Gates(overlap="off")` is how a deliberately overlapping demo gets written. Three
**design gates** — `focus`, `orthogonal`, `small_text` — give advice rather than name defects,
so they warn, under `strict()` too; name one (`Gates(focus="error")`) to make it refuse. The
fourth, `node_budget`, refuses by default. `Gates(oversize="why")` and `Gates.strict(oversize="why")`
make it warn and keep the reason in the file; without a reason it cannot be relaxed or switched off.

**The viewer's renderer.** `save()` and `render_html()` inline the vendored Excalidraw
build into the `.html`, so the page opens with no network at all: about 1.6 MB, zero
requests, fonts included. `offline=False` (the CLI's `--cdn`) writes the ~100 KB page
that loads the same pinned build from unpkg — smaller, but it needs a connection and it
tells unpkg who is opening it. `EXCALIDRAW_DIAGRAM_OFFLINE=0` flips the default for a
whole run. The lazily imported `vendor-*.js` chunk is deliberately not vendored, so the
Mermaid-to-Excalidraw dialog is the one thing an offline page cannot open.

**Moving and editing in the page.** The viewer opens at the scene's full width, for looking: a drag
pans, the wheel zooms about the cursor. `Edit` turns Excalidraw's tools on, `Done editing` turns
them off. `Save HTML` and `Download .excalidraw` save the scene as edited. Each `section()` heading
gets a button that shows its region; the button's text stops at the first `(`, `:` or double space.

**The recipe, and `rebuild`.** Every `save()` keeps in the file what the diagram was made from: `kind`
(`graph`, `data-model`, `script`, or `part` of a linked set), the `source`, `made` (the day) and
`commit` (the one checked out in the diagram's repository). It is in the `customData.recipe` of one element,
in the `.excalidraw` and in the `.html`.

```bash
python scripts/excalidraw_builder.py rebuild out/library.excalidraw
```

| It was made from | `rebuild` |
|---|---|
| a `graph.json` | reads the file as it is now; when it is gone, draws the copy kept in the diagram |
| `build_scene`, or a description in memory | draws the copy |
| SQL or dbt | reads the schema and the roles file as they are now; it does not write a `--mapping` again |
| a generator script | names the script and stops. `--run` runs it, with the output folder as its argument if it was given one |
| an overview with `details` | rebuilds the whole set, also when you name one part. A part no longer in the source is named and left |

- **The same drawing is the same bytes.** When nothing changed, the date and the commit stay too, so
  they say when the drawing last changed.
- **Changes made by hand are not lost.** A scene or a page saved from the editor since is refused.
  Save it under another name, or add `--force`.
- **A path is kept only inside the project**: the diagram's git repository or, with none, the
  diagram's own folder. Otherwise the file keeps the source's name alone, and `rebuild` draws the copy
  of a graph and refuses a data model or a script. A script's arguments are never kept.
- **A diagram you share carries its recipe**: the relative path, and the whole description, so an
  overview holds the text of its parts. `EXCALIDRAW_DIAGRAM_RECIPE=0` leaves it out.
- **A diagram from someone else** cannot point outside its folder and repository, a folder above
  included, and never runs a script by itself. Read the script before you add `--run`.

`rebuild(path, run=False, force=False)` is the same call from Python; `rebuild` is the MCP tool, which
never runs a script.

**The SVG.** `save(svg=True)`, `scene --svg`, `render --svg` and `build_scene(svg=true)` also write
`<name>.svg`, drawn from the scene's elements alone by `scene_svg(scene)` / `render_svg(path)`.
Lines are clean, not hand-drawn (the rough outlines are Excalidraw's own renderer), and the
hand-drawn and code typefaces are embedded from the vendored fonts, so a browser shows them;
another SVG reader may fall back to a system font. There is no PNG: the standard library
cannot rasterise that text.

**Items.** An `arrange()` item is `"text"`, a `(text, paint)` pair, or a dict with
`box()`'s option names: `text`, `size` (a `(w, h)` pair), `paint`, `font`, `shape`,
`container`. `cell=` takes the same dict as the default every item overrides. A
pipeline step is `"text"`, `(text, kind[, paint])`, or `{text, kind, paint, size,
label, font}`, where a step's `label` names the arrow leaving it. An unknown key
raises `ValueError` rather than being ignored.

**Colours** are a hex string or a palette name: `grey, red, orange, yellow, green,
teal, blue, indigo, violet, pink` (+ `black`, `transparent`). Each name maps to
Excalidraw's own stroke + light-fill pair, so diagrams look native.

**Grouping pattern** (an "agent" that holds several boxes): draw a `frame()` or an
`ellipse(..., container=True)` first, place the inner boxes on top, and add a
`label()` caption above. Or let `enclose(ids, label=…)` size a frame around boxes
you have already placed.

## MCP tools

`scripts/mcp_server.py` (registered by the plugin's `.mcp.json`) offers the entry
points to an MCP client over stdio: `build_scene(graph, out_dir, name?, svg?)`, which writes the
whole linked set for a graph with `details`, `render_html(scene_path, out_dir?)`,
`rebuild(scene_path, force?)`,
`discover_repo(repo, out_path?)`,
`data_model(ddl_path | dbt_project, out_dir, name?, columns?, roles_path?, lineage?, mapping_path?, svg?)`, and
`graph_schema()`, which returns the `jsonc` block above. A failed gate comes back as
a tool error carrying the gate's message.

## Migrating a 1.x generator

| 1.x | 2.x |
| --- | --- |
| `s.box(t, x, y, w=…, h=…, fill=…, font_size=…)` | `s.box(t, (x, y, w, h), paint=…, font=…)` |
| `stroke=`, `dashed=`, `color=`, `group=` | `paint=Paint(stroke=…, dashed=…, group=…)` |
| `s.title(t, x, y, size=…, color=…, align=…)` | `s.title(t, (x, y), font=Font(size, color, align))` |
| `s.row(items, x, y, w=…, h=…, fill=…, font_size=…)` | `s.row(items, (x, y), cell={"size": (w, h), "paint": …, "font": …})` |
| `s.grid(…, gap_x=…, gap_y=…)` | `s.grid(…, gap=(gx, gy))` |
| item / step keys `fill`, `w`, `h`, `font_size` | `paint`, `size`, `font` |
| `s.arrow(a, b, start="arrow", end="arrow")` | `s.arrow(a, b, heads="both")` |
| `s.legend(x=…, y=…)` / `s.glossary(e, x, y)` | `s.legend(at=(x, y))` / `s.glossary(e, (x, y))` |
| `s.pack(n, e, direction="TB", x=…, y=…)` | `s.pack(n, e, at=(x, y), options=PackOptions(direction="TB"))` |
| `save(…, crossing_check="error", …)` | `save(…, gates=Gates(crossing="error"))`, or `Gates.strict()` |
| `save(…, allow_overlap=True)` | `save(…, gates=Gates(overlap="off"))` |
| `Scene(font="hand")` / `Scene(hand_drawn=True)` | `Scene(typeface="hand", sketch=True)` |
| `Scene.fit_text(t, font=…, min_w=…, min_h=…)` | `fit_text(t, size=…, min_size=(w, h))` |
| `s._geom[node][1]` | `s.rect(node).y` |

The graph JSON (`scene --from-json`) did not change.
