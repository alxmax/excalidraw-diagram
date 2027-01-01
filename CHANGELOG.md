# Changelog

## plugin `v2.34.1` — 2027-01-01

**`rebuild` stays inside the project, and a wrong value is named.** Full edition only; the directory
edition changes its version number alone.

- **Security.** `rebuild` followed a path in a diagram to a file in any folder above it. A diagram from
  someone else could name such a file, and its text was drawn. Now only the diagram's folder and its
  git repository count, as the README said. Update before you rebuild a diagram you were sent.
- **Security.** A path that is absolute or on the network is refused before it is looked at. On Windows
  the look alone could sign in to another computer. A link to a network path is no longer looked for.
- **With no git repository**, a source in a folder above the diagram is now kept by its name alone.
  `rebuild` then draws the copy of a graph, and refuses a data model or a script. Keep the source in the
  diagram's folder, or the project in git.
- A value of the wrong type in a graph description is refused by name, such as `nodes[1].fill`. It was
  a Python traceback on the command line and an internal error from the MCP tool.
- A number as an arrow's label is drawn. It stopped the builder.

## plugin `v2.34.0` — 2026-12-25

**A refusal says what to change.** Full edition only; the directory edition changes its version
number alone.

- An edge written with `from` and `to`, or `source` and `target`, is refused with the keys it needs
  and the ones it has. It said `edge '' -> '' names a node that does not exist`.
- A graph past the node budget is refused with one way to split it: the nodes of each part, at most
  12, and how many arrows cross between parts. Nodes that talk to each other stay together, and so
  does a group that fits. The budget itself is unchanged.

## plugin `v2.33.0` — 2026-12-24

**A text can come from a file, and a diagram says how far to trust it.** Full edition only; the
directory edition changes its version number alone.

- `"values"` in a graph description names a file and a place in it. `{{name}}` in a text draws what
  is there: a port from `docker-compose.yml`, a version from `package.json`, or, with a regular
  expression, a line of any text file. `rebuild` reads the file again.
- A value that is not there is an error. The diagram keeps the last value, for the day its file is gone.
- `"purpose": "reference"` puts the day the diagram was last drawn over its title. It is refused when
  the diagram could never be made again.
- `"purpose": "decision"`, with a `date`, puts that date over the title. `rebuild` does not draw a
  decision differently under the same date.
- `Scene.purpose()` and `read_value()` do the same in a generator script.
- Both are optional. A description without them draws the same diagram as before.

## plugin `v2.32.0` — 2026-12-24

**A diagram keeps its recipe, and `rebuild` makes it again.** Full edition only; the directory
edition changes its version number alone.

- Every saved diagram keeps what it was made from: the `graph.json`, SQL file, dbt project or script,
  the day, and the commit. A graph description is also kept whole, so it is not lost with its file.
- `rebuild <scene.excalidraw>` draws the diagram again, in place, from the source as it is now. A
  part of a linked set rebuilds the set.
- When nothing changed, no byte changes. The day and the commit say when the drawing last changed.
- A diagram changed by hand since is refused; `--force` writes over it.
- A diagram a script drew names the script. `--run` runs it.
- `rebuild` is an MCP tool as well. It never runs a script.
- A path outside the diagram's folder and repository is not written down.
  `EXCALIDRAW_DIAGRAM_RECIPE=0` leaves the whole recipe out.
- **Diagrams saved from now on differ from the committed ones** by the recipe, once. Those made
  before have none, so make them once more from their source.

## plugin `v2.31.0` — 2026-12-24

**A diagram too large to read is refused, and a large system is drawn as linked diagrams.**

Full edition:
- **An existing generator can stop here.** `save()` now refuses more than 12 nodes in a region or
  a frame, and more than 40 in a file. Before, it printed a warning. To keep one diagram whole, say
  why: `Gates.strict(oversize="printed on one sheet")`, or `"oversize"` in the graph. The reason is
  kept in the file. `Gates(node_budget="off")` is no longer accepted.
- `"details"` in a graph description gives a node a diagram of its own. One run writes the overview
  and every part, each with the colours of the overview and a line that leads back to it.
- In the HTML page, a click or a tap on such a box opens its diagram in the same tab.
- `Scene.link(id, href)`, and `"link"` on a node, make any shape open a page or a web address.
- `references/levels.md` explains it, with a complete example: a library of five modules.
- The `discover` starter lists at most 12 files, so it passes the budget as written.

Directory edition:
- The skill splits a system of more than 40 nodes into an overview and one pair of files per part.

## plugin `v2.30.1` — 2026-12-23

**The `fk-type` review rule no longer calls one type two.** Full edition only; the directory
edition changes its version number alone.

- A key and its foreign key are the same type when one is written `timestamptz` and the other
  `timestamp with time zone`. The same holds for `timetz`, `float8` and `double precision`,
  `float4` and `real`, and the `without time zone` forms.
- `timestamp` against `timestamp with time zone` is still reported.

## plugin `v2.30.0` — 2026-12-23

**The directory edition says exactly what it does, and starts only when a picture is asked for.**
Directory edition only; the full edition changes its version number alone.

- It has a README: what you get, three example requests, what it reads and writes, what happens
  to your data, its limits and where to get help.
- **A plain "explain how X works" no longer starts the skill.** Ask for a diagram, a picture or a
  visual explanation.
- `SKILL.md` lists what the skill reads and writes, and says that it runs no command and sends no data.
- The description no longer says the plugin "ships no code": the HTML page holds a short script,
  and the text now says when it runs and what it does.

## plugin `v2.29.1` — 2026-12-23

**The viewer page opens in three cases where it failed or misled.** Full edition only; the directory
edition changes its version number alone.

- A file name with a double quote in it no longer breaks the page.
- A scene file with no `appState` opens. It used to show "Couldn't load the Excalidraw renderer".
- The button of a heading such as `3: USE` shows the whole heading, not just `3`.
- On a narrow screen the bar drops its secondary text.

## plugin `v2.29.0` — 2026-12-23

**The HTML viewer has a button per region and can save itself.**

Full edition:
- One button per `section()` heading shows that region at full width, and `Whole scene` shows all of
  it. Scenes written before this version have no marked headings, so regenerate them to get buttons.
- `Save HTML` writes the page back with your edits in it, beside `Download .excalidraw`.

Directory edition:
- The skill now tells the reader, on delivery, that the page is only for looking and that changes
  go in the `.excalidraw` file.

## plugin `v2.28.0` — 2026-12-23

**The HTML viewer opens for looking, and edits when you press `Edit`.** Full edition only; the
directory edition changes its version number alone.

- A drag pans the scene instead of selecting shapes, and the wheel zooms about the cursor instead
  of scrolling. `Edit` turns Excalidraw's tools on; `Done editing` turns them off.
- **The page opens at the scene's full width, from the top**, not with the whole scene in the window.
  A tall diagram of stacked regions used to open at about 21 %, too small to read.
- A label that spells `</script>` no longer breaks the page.
- Pages already written keep their old behaviour until `render` rebuilds them.

## plugin `v2.27.1` — 2026-12-22

**The skill-flow example no longer draws arrows through its own captions.** Full edition only; the
directory edition changes its version number alone.

- `make_excalidraw_skill_flow.py` writes each step's detail inside its box, and says that `save()`
  runs seven gates, not three.

## plugin `v2.27.0` — 2026-12-22

**`data-model` names a table's problems inside its box, not in amber boxes beside it.** Full
edition only; the directory edition changes its version number alone.

- A table with findings gets one line, such as `review: scd2, surrogate-key`. The glossary has one
  "Review of <table>" row for each finding, with the full sentence.
- **The amber note boxes, their dashed lines and their legend entry are gone.** They were laid out
  among the tables and sent foreign keys round the diagram.
- On Microsoft's AdventureWorksDW sample, 12 foreign keys are routed round the diagram instead of
  15, and 68 pairs of lines cross instead of 128. Over five table orders the medians went from 19 to
  16 and from 133 to 89.
- The glossary is longer and can be wider than before, because it now holds those sentences.
- A schema with no findings is drawn as before.

## plugin `v2.26.0` — 2026-12-22

**`data-model` gives data-warehouse advice only to a data warehouse.** Full edition only; the
directory edition changes its version number alone.

- `surrogate-key`, `snowflake`, `scd2` and `conformed-dimension` run only when the schema shows a
  sign of a warehouse: a `fact_` or `dim_` table, a referenced table keyed by `*_key` or `*_sk`, a
  calendar table, or a role set in the roles file. A dbt project always counts as one.
- **An application database loses those notes.** On the Pagila and Chinook samples they were all
  the notes there were, 25 and 16. A second subtitle line says the checks were skipped and how to
  run them.
- The other six rules run on every schema, as before.
- A subtitle in a graph description may take several lines.

## plugin `v2.25.1` — 2026-12-22

**`data-model` reads CamelCase names and draws a partitioned table once.** Full edition only;
the directory edition changes its version number alone.

- `CustomerKey`, `StartDate` and `DimProduct` are recognised like `customer_key`, `start_date`
  and `dim_product`, with or without brackets. On Microsoft's AdventureWorksDW sample, review
  notes fell from 29 to 11, and `FactInternetSales` is now a fact instead of unknown.
  **Roles, confidences and notes change for a schema written in CamelCase.**
- PostgreSQL partitions are drawn as the table they belong to, whose box says how many there are.
  The Pagila sample went from 72 tables to 17. `CREATE TABLE ... PARTITION OF` used to be an error.
- The `scd2` rule no longer flags the name column of a `dim_` table (`department_name` in
  `dim_department`), the places in a table of places, or an IP address.

## plugin `v2.25.0` — 2026-12-22

**Text is larger, small text is reported, and a note's line stays out of other lanes.**
Full edition only; the directory edition changes its version number alone.

- **Built-in text sizes went up**, so an unchanged generator draws larger text: `pack()` nodes 13
  to 16, arrow labels 13-14 to 16, notes and legends 13 to 16, the takeaway 15 to 18, sublabels
  and captions 12 to 14. **A gap that just held its arrow label may now be reported as too
  narrow**, and text in a box of fixed size may no longer fit.
- New design gate `small_text`: it warns when a region's body text falls under 6.5px once the
  region is shrunk to fit a 1500 by 800 window, and names the size that would read. Like the
  other design gates it never refuses a file.
- `pack()` top to bottom keeps the labels of neighbouring routed lanes apart.
- The `crossing` gate reports a `note()` whose dashed line passes through a frame its box is not
  in. **A generator that passed before may now be reported.** A note placed without `at` no
  longer takes such a path.
- The skill asks for 18-20px names, 16px for the rest, and regions wider than tall.

## plugin `v2.24.0` — 2026-12-21

**Large schemas are drawn, MySQL keys are read, and the viewer zooms.** Both editions.

Directory edition:

- The viewer zooms and pans: wheel, pinch, double-click, drag, `+`, `-`, `0` and buttons. It
  opens at the scene's full width instead of shrinking a tall scene until its text is unreadable.
- The page carries the language of the diagram's text instead of always `en`.

Full edition:

- `data-model` draws 100 tables in under 4 seconds. Two to nine facts took from 10 seconds to
  over a minute. The search for each fact's side now has a limit on its work.
- One fact with many dimensions has them on both sides, with every arrow straight. From eight
  dimensions on, arrows used to loop round the diagram, and past twenty their overlapping
  labels stopped the output.
- A graph description takes `gap`, the space between two layers.
- Above 25 tables, each fact also gets a scene of its own beside the whole.
- MySQL's `FOREIGN KEY ix (col)`, a `CONSTRAINT` with no name, `FULLTEXT`, `SPATIAL` and
  `USING BTREE` indexes no longer become columns. A key in an unknown form is an error.
- New MCP tool `data_model`.
- The `crossing` gate checks the edges `pack()` routes, and reports a cut of more than 12px. It let
  through a line 19px inside another box. **A generator that passed before may now be reported.**
- The viewer fits the scene when the renderer is ready, not 600 ms after loading.

## plugin `v2.23.2` — 2026-12-20

**The instructions-only edition states its scope.** Directory edition.

- `SKILL.md` no longer refers to another edition. Each check stands on its own wording.
- It says where the two files go: the folder the user names, or the current one. Claude
  writes no other file and changes no setting.
- A question about how something works gets an answer and an offer of a diagram. No file is
  written until the user accepts.

## plugin `v2.23.1` — 2026-12-17

**Valid SQL no longer stops at the new `REFERENCES` error.** Full edition.

- `data-model` reads every column of SQL Server's `ALTER TABLE t ADD a int, b int`. It read
  the first, and failed if a later one held a `REFERENCES`.
- Statements need no separator: a `CREATE TABLE` or `ALTER TABLE` is found after another
  statement, inside `IF` or `BEGIN`, and in a PostgreSQL `DO` block. The second table, or the
  block's foreign key, used to be lost.
- `ALTER TABLE ... MODIFY` brings the foreign key it gives a column.
- A `REFERENCES` in a form the parser does not know is still an error.

## plugin `v2.23.0` — 2026-12-17

**Nothing described is lost or invented without a word.** Full edition.

- `pack()` compares the finished drawing with what it was given and raises `ValueError` if a
  node, an edge, a group or one of their labels is missing. The gates judge the layout, so
  none of them could see a relation that was never drawn.
- `data-model` reads columns added by `ALTER TABLE ... ADD [COLUMN]`, with their keys, and
  scripts exported by SQL Server Management Studio: `GO`, `WITH CHECK ADD`, bracketed types
  and `PRIMARY KEY CLUSTERED`, which used to become a column called `constraint`.
- **A `REFERENCES` the parser cannot read is now an error** naming the statement. It used to
  be skipped, and the diagram lacked the relation.
- `data-model` no longer reads a keyword inside a string as a constraint: `DEFAULT
  'REFERENCES users(id)'` drew a foreign key that does not exist, and `DEFAULT 'PRIMARY KEY'`
  moved the table's primary key to that column.
- `data-model` reads every key one `ALTER TABLE` adds. It kept the first and dropped the rest.
- `data-model` draws a table whose foreign key points at itself (an employee's manager)
  instead of failing: the box says "points at itself: manager_id" and the glossary defines it.
- With `edge_style="orthogonal"`, two equally wide buses in one layer swapped places from one
  process to the next, so a seeded scene was not byte-identical. The node id now settles the tie.
- A group that names an unknown node, or no node, raises `ValueError` from `pack()`. The
  frame used to lose that member, or disappear, and the call reported success. **A
  description that relied on this now fails**; correct the group's `members`.
- An entry of the wrong type in a graph description is named by its place (`nodes[0] must be
  an object, not null`). `build_scene` returned an internal error instead. A glossary entry
  with no meaning is an error too; it was dropped.
- `save()` can be retried on the same scene after a failed write.

## plugin `v2.22.5` — 2026-12-16

**The directory edition no longer points at MCP tools it does not declare.**
Directory edition.

- `SKILL.md` drops its "Builder available? Use it." paragraph, which told Claude to use
  `build_scene`, `render_html` and `graph_schema` from the full edition. Those are MCP
  tools this edition does not declare, so the directory could not review them. Claude now
  always writes the scene JSON itself, which is what this edition always did without them.
- `plugin.json`'s description says "It ships no code." instead of naming an MCP server.

## plugin `v2.22.4` — 2026-12-10

**The directory edition's viewer draws the scene itself and names no web address.**
Directory edition.

- `references/viewer_template.md` no longer loads Excalidraw, React and ReactDOM from a
  CDN. A short inline script draws the embedded scene as SVG, fitted to the window: the
  page loads nothing and works offline. It is a read-only view; the `.excalidraw` file
  is what opens in the Excalidraw editor. The download buttons are gone with the runtime.
- `SKILL.md` and `references/excalidraw_format.md` name "the Excalidraw editor" instead
  of its web address, and `SKILL.md` drops its line about installing or downloading.
- `plugin.json` drops `repository` and `homepage`.

## plugin `v2.22.3` — 2026-12-07

**The directory edition names its author and no longer points at an MCP install.**
Directory edition.

- `plugin.json` gains a `displayName`, "Excalidraw Diagram by Schipor Alexandru
  (Unofficial)", and its description says the plugin is not affiliated with Excalidraw.
- The description no longer says the full edition "installs from the GitHub marketplace",
  and `SKILL.md` names the `excalidraw-diagram-full` plugin without its marketplace address.

## plugin `v2.22.2` — 2026-11-23

**A routed edge no longer cuts its target's bus.** Full edition.

- `pack()` routed a feedback edge into its target through the strip after the target's
  layer. With `edge_style="orthogonal"` that strip also carries the target's bus, so the
  detour cut a branch (`docs/ratchet_graph.json`: `_baseline.json -> any count different?`
  crossed the `up` branch). Detours are now routed after every straight arrow and bus.
  Each end may use the strip on either side of its layer, and `pack()` keeps the one
  crossing the fewest connectors. The default still wins a tie, so a layout that had no
  crossing keeps its geometry.
- `make_full_architecture.py` counts its generators instead of naming a number, and
  drops the test and requirement counts it could not keep current.

## plugin `v2.22.1` — 2026-11-16

**Labels in capitals are no longer cut off in the viewer.** Full edition.

- `text_extent` counted every character as 0.58 em, but Helvetica/Arial capitals run 0.61–0.94 em.
  Excalidraw paints a text element into a canvas of its stored width, so a short estimate clipped
  the last letters (`SHUTDOWN`: 60 px stored, 75 px drawn). Capitals and the wide glyphs (`m`,
  `w`, `W`, `%`, `@`) now count their own width.
- `fit_text` sizes its box from `text_extent`, so a box it returns still clears the overflow check.

## plugin `v2.22.0` — 2026-11-16

**A visual hierarchy pass: one focus, a node budget, right angles, two tiers of text,
and a teaching shape that says what to remember and why.** Both editions.

- **One focus (rule and design gate).** Fills default to neutral grey; one accent colour
  (`Scene(accent="orange")`, `paint="accent"`) marks the headline path and at most two
  focal nodes; role colours, at most four, only where the legend explains them. "If you
  want to accent four things, you have not decided what matters yet." The new `focus`
  gate flags more than 2 accent-coloured shapes or more than 4 role fills.
- **Node budget 9–12 per region** (was 20). The `node_budget` gate flags a `section()`
  region (or the scene) or an `enclose()` frame past 12 nodes; shapes sharing a
  `Paint(group=…)`, like the cells of one waveform row, count once.
- **Right angles, never diagonals.** `arrow(..., elbow=True)` draws a bound arrow as one
  straight leg, or three legs turning in the gap between the shapes, with its label on the
  middle leg; connectors sharing a side each get their own attach point. The `orthogonal`
  gate flags a bound arrow with a diagonal leg, and the crossing gate now judges an elbow
  along its actual legs. `PackOptions(edge_style="orthogonal")` is the recommended style;
  it stays opt-in because making it the default moved labels in the frozen layout corpus
  and the data-model star layout. A bus label between two members of a group now stays
  inside their frame.
- **The three design gates warn, under `Gates.strict()` too** (`Gates(design="warn")`);
  name one (`Gates(focus="error")`) to make it refuse. Every worked example holds to all
  three: the skill flow, the architecture poster, the ISO flowchart, the explainer, the
  ER diagram, the state machine and both timing diagrams were reworked to pass.
- **Two-tier node text.** `box(..., sublabel="pack.py")` sets the file, port or command
  under the name in the code typeface at 12px, grouped with the shape; the overflow gate
  checks both tiers fit. `pack()` and `graph.json` take a node `"sublabel"`.
- **Teaching additions** for "explain how X works": `pipeline(numbered=True)` and a node
  `"step"` number the main path ①②③; `takeaway()` (graph.json `"takeaway"`) states the
  one line to remember under the subtitle; `note()` (graph.json `"notes"`) adds at most
  two margin notes saying *why*, joined by a dashed right-angle leader that the crossing
  gate checks. `make_explainer.py` shows all of them.
- **State the plan before drawing**, a new workflow step: the regions, the node count per
  region, the focal path and what was cut. The pre-delivery checklist gains the **remove
  test** (can a node go, two merge, an arrow or a label go?) and "would a 3-column table
  say the same thing?". The three-layers rule now includes a layer only when it carries
  information for this reader.
- **Anti-patterns** listed in both editions' `references/worked_examples.md`: identical
  boxes, rainbow colouring, shadows, labels on the line, a legend inside the diagram,
  vertical text, more than two accents, diagonal connectors, placeholder names.
- **Instructions-only edition:** off-axis arrows are right-angle elbows written as
  multi-point `points` (works in Excalidraw 0.17.6), each with its own attach point 12px+
  apart; the sublabel tier is `fontFamily: 3` free text grouped with its shape; three
  design checks join the seven self-checks.
- Requirements: `REQ-EXCALIDRAW-860` (focus, node budget), `REQ-EXCALIDRAW-861` (elbow
  arrows, orthogonal gate), `REQ-EXCALIDRAW-862` (steps, takeaway, notes, sublabels).

## plugin `v2.21.0` — 2026-11-14

**The two editions swapped folders: `plugin/` is now the instructions-only edition and the
full builder edition moved to `plugin-full/`.**

v2.20.0 was refused again: the Claude plugin directory's submission is pinned to the
`plugin/` path and does not read `.claude-plugin/marketplace.json`, so it kept fetching the
full edition (93 files, the MCP server, the Python builder and the vendored runtime). Now
`plugin/` holds only the 7 Markdown, JSON and icon files the directory accepts.

- **Marketplace installs are unaffected.** The plugin names did not change:
  `excalidraw-diagram` is still the instructions-only edition (now `./plugin`) and
  `excalidraw-diagram-full` is still the full edition (now `./plugin-full`). The
  plugin-cache resolver keys on names, not folders, so it needs no change.
- Every repo path to the full edition now reads `plugin-full/`: CI, `.gitignore`,
  `.reqmapignore`, `scripts/check_versions.py` and its test, the examples' usage lines,
  the README, `CLAUDE.md` and the requirement corpus's Context paths.

## plugin `v2.20.0` — 2026-11-14

**Breaking for marketplace installs: `excalidraw-diagram` is now the instructions-only
edition; the full builder edition is `excalidraw-diagram-full`.**

The Claude plugin directory resolves a submission through this repository's
`.claude-plugin/marketplace.json`, and that file pointed `excalidraw-diagram` at `./plugin`,
the full edition it refuses. So the marketplace now lists two plugins:

- **`excalidraw-diagram`** → `./directory-plugin`, the Markdown-and-JSON edition. Anyone who
  installed `excalidraw-diagram` from this marketplace receives this edition on the next
  update: no Python builder, no MCP server, no offline viewer runtime.
- **`excalidraw-diagram-full`** → `./plugin`, unchanged apart from its name. To keep the
  builder, the gates and the MCP tools, run
  `/plugin install excalidraw-diagram-full@excalidraw-diagram`.

Also in this release:

- The plugin-cache resolver in `discover`'s stub and in `references/builder_api.md` matches
  `excalidraw-diagram*`, so a stub finds the builder under the new name and under an
  install from before the rename.
- `scripts/check_versions.py` now checks five copies of the version: both `plugin.json`
  files, the marketplace top level and each `plugins[]` entry. `--bump` and `--fix` write
  all of them.

## plugin `v2.19.0` — 2026-11-14

**An instructions-only edition for the Claude plugin directory.**

The directory refused 2.18.0. It accepts local MCP servers, scripts, fonts and other
non-text files only from Verified organizations, and its security scan cannot read a
minified bundle. The full plugin ships all four: the stdio MCP server, the Python builder,
the `.woff2` fonts and `excalidraw.production.min.js`.

- **`directory-plugin/`** is a second edition holding only Markdown, JSON and the icon.
  Its `SKILL.md` is a contract for writing the scene JSON by hand. It states the format
  invariants the builder owns: unique ids, distinct seeds and nonces, and two-way text and
  arrow bindings. It gives the sizing and column rules as arithmetic, and the seven gates
  as checks Claude runs on its own coordinates before saving.
- **`references/example_scene.json`** is a scene the builder emitted under
  `Gates.strict()`, so the shape Claude copies is one the gates passed.
- **`references/viewer_template.md`** is the CDN viewer page (`@excalidraw/excalidraw@0.17.6`,
  React 18.2.0, the versions the full edition vendors). It escapes `</` in the embedded scene.
- `plugin/` is unchanged and remains what the GitHub marketplace installs. When the full
  edition's MCP tools are present, the directory edition defers to them.

## plugin `v2.18.0` — 2026-11-07

**Five more review rules, and a better call on a table of only keys.**

- **`fk-type`:** a foreign key declared with a different type from the key it points at (`int`
  to a `bigint` key). `int` and `integer`, a `serial` key and an `int`, and two lengths of one
  `varchar` are the same type; a column with no declared type is never a mismatch.
- **`degenerate-dimension`:** a dimension whose columns are all keys, so it holds nothing but its
  key. That key belongs in the fact.
- **`junk-dimension`:** a dimension with two or more non-key columns that are all flags (boolean, or
  named `is_*`, `has_*`, `can_*`, `*_flag`, `*_ind`).
- **`conformed-dimension`:** a fact with dimensions that shares none of them with any other fact,
  so its numbers cannot be read beside theirs.
- **`many-to-many`:** a column named `*_ids`, `*_keys` or `*_codes`, or an array column named like
  a key, that is not itself a key: several keys in one column with no bridge table.

Each rule fires only on evidence it quotes. Run over the demo, clean, no-prefix and order-process
schemas and the dbt example before they were written down, none raised anything, and a test pins that.
Each new rule has a plain-words term in the glossary.

**A table of only keys that joins two tables.** It is a bridge or a factless fact and structure cannot
tell which, so it sat at about 12% bridge. Now a calendar among the two, or a name that says an
event (`enrollment`, `attendance`, `booking`), makes it a factless fact; a name that says a link
(`map`, `xref`, `link`) makes it a bridge at about 50%. With no hint it stays a close call, on
purpose, and the reason says what would settle it.

## plugin `v2.17.0` — 2026-11-07

**The data-model picture: fewer crossings, no forgotten-looking boxes, a title you choose.**

- **The sides of the facts are searched, not alternated.** With two or more fact-like tables,
  `data-model` packs each choice of which ones go on the far side of the dimensions and keeps the one
  with the fewest routed edges, then the fewest crossing pairs. Measured: the five-fact order
  process went from 10 crossing pairs to 9, and a two-fact schema with no name prefixes from 1 routed
  edge and 3 crossings to none and 1. Every second one in schema order stays the baseline and the
  answer beyond eight fact-like tables, where trying every choice would take too long.
- **Outside the star.** A table the rules could not place (role unknown) that no foreign key and no
  `ref()` line joins is drawn in one frame labelled "outside the star", and the glossary says what
  that means. Before it was a box with no arrow, which read as a forgotten table.
- **A detour no longer looks like a review link.** A connector `pack()` routes round the diagram was
  always dashed grey, the same as the line from a review note to its table. It is now grey, and dashed
  only when its own edge is dashed, as a straight arrow already was. This applies to every graph
  drawn with `pack()` or `scene --from-json`: a routed edge that is not dashed is now solid grey.
- **`data-model --name <title>`** sets the title and the output file name. Without it the title was the
  input's own name, which for a dbt project is its folder's (a picture titled `jaffle_dl`).
- **The `.html` viewer opens with the whole scene in view.** It used to open at 100%, centred, with a
  large diagram mostly off screen; after the renderer mounts it now fits the scene to the window.
  Checked by opening the page in Chrome: a five-fact schema opened at 100% with most of it hidden
  and opens at 41% with all of it visible.

## plugin `v2.16.0` — 2026-11-07

**The data-model pictograms are gone.** v2.12.0 gave every role, key column and review rule an
emoji. Rendered, they drew small and uneven beside the text and added no meaning the words did not
already carry, so they were removed. The words stay: the legend still gives each colour a plain
sentence (`fact — events and measurements: what happened and how much`), key columns still start
with `PK` or `FK`, and a review note still starts with its rule's name. A node reads `fact · 75%`
under its name, with no symbol in front.

## plugin `v2.15.1` — 2026-11-07

**Design review: nine candidates cleared, behaviour unchanged.** The advisory `ask --design`
report flagged nine shapes; each is fixed, and the report now says "No design candidates".

`scene_from_ddl()` took seven loose arguments and `scene_from_dbt()` nine, passed on to a
ten-parameter helper. They now take `out_dir` and keyword `**options`, built into a `DrawOptions`
(and a `DbtOptions` for dbt's `mapping_path` and `draw_lineage`), the way `PackOptions` works.
Calls that pass options by keyword, as the CLI and the tests do, are unchanged; an unknown option,
or a dbt-only one on a DDL file, is a `TypeError`. The one thing that no longer works is passing
`name` as the third positional argument. The review rules take one `_Schema` instead of the same
three arguments each; `miniyaml.py` nests less deeply; two lines over 120 columns are wrapped, one
in `viewer.py` that had been a single 131-column line since 3 October.

## plugin `v2.15.0` — 2026-11-07

**Facts that share dimensions no longer cross each other.** With two or more fact tables (a bridge
counts), `data-model` now lays every second one out on the far side of the dimensions, so each
arrow runs straight into the dimension beside it. Two facts sharing dimensions went from one
crossing pair of arrows to none. On a five-fact order process the long routed loops fell from 3 to
1 but crossing pairs only from 11 to 10: with many facts crossings are a property of the graph, so
the layout reduces them and does not remove them. The facts are assigned in schema order, not by
searching for the fewest crossings.

It rests on a new optional `"flip": true` on a `graph.json` edge: the edge is laid out as if it ran
target to source, while its arrow still runs source to target. A node that only flipped edges reach
sits beside the nearest of them. Without the key a graph is laid out exactly as before.

## plugin `v2.14.0` — 2026-11-07

**Modelled by hand first, then compared: two defects the fixtures hid.** An order process
(customer with history, a three-level snowflake, an accumulating snapshot, a periodic
snapshot, a many-to-many link and a factless table) was written from a business description
and its expected roles and findings recorded before the tool ran. 12 of 13 roles matched; the
review found all three planted problems and added four false ones.

The `scd2` rule listened to words inside key columns and entity names: `department_key`,
`segment_name` in a `segment` table, `country` on a warehouse. Key columns and an entity's own
name column are no longer attributes, and a place name (city, country, region) now needs a
second one to count, since places move for a person and not for a depot. One strong name (an
address, email, status, segment ...) is still enough.

A table of only keys that joins three or more tables is now a **factless fact** (an event with
nothing to measure), not a bridge; two tables is still a bridge. `promotion_coverage` was the
one role the tool got wrong.

## plugin `v2.13.0` — 2026-11-07

**Run on a real dbt project, the mapping was wrong in a way it did not admit.** On the public
dbt-labs `jaffle_shop` (Apache-2.0) the usual shape, `with source as (...), renamed as (...)
select * from renamed`, gave sources like `renamed.customer_id`: the name of a CTE, not marked
for review. A column is now traced through every CTE's own SELECT to the models and source
tables underneath, so `customer_id` reads `raw_customers.id`, `rename`, and an expression done
inside a CTE (`amount / 100`) is shown rather than hidden behind `copy`.

A model's rows are now the columns its SQL produces, followed through `*`, not only those its
schema.yml lists. That adds columns the schema omits, drops a false "does not declare" warning
(schema.yml usually names only the columns it tests), and finds a real inconsistency in the
public project: its schema documents `total_order_amount` and the SQL produces
`customer_lifetime_value`. A bare name over several relations (`sum(amount)` over a join) goes to
the one relation known to hold it. Jinja control flow (a `{% for %}` loop, as in `orders`) is
still marked "needs review", never guessed.

**A model with no declared types is no longer always "unknown".** dbt schema files usually
declare none, so the measures-and-descriptions rule had nothing to read: `jaffle_shop`'s `orders`,
with five `*_amount` columns, came out unknown. A column with no type is now read from its name
(`amount`, `*_amount`, `number_of_*` as measures; `status`, `*_name` as descriptive), and the
reason says "guessed from the names". A declared type is never overridden by a name.

## plugin `v2.12.0` — 2026-11-07

**Changed: dbt lineage is drawn only with `--lineage`.** Rendered, a real dbt project's
`ref()` lines outnumbered its foreign keys and ran round the whole diagram, and a dashed
lineage line looked exactly like the dashed line to a review note. Without the flag the
diagram now shows models, foreign keys, roles and review notes; with it, each `ref()` is a
dashed line labelled `ref`. v2.10.0 drew lineage by default. The mapping file is unchanged
and always says what each model is built from.

**Confidence now means something.** It was the winner's share of the top two scores, so it
read 100% whenever no other role scored. It is now the winner's lead over the runner-up
times how much evidence it has, and reaches 100% only with a clear lead and eight points
or more: a well-evidenced table still reads 100%, a table that rests on little or has a
close rival reads lower, and a table that is only keys reads low.

**A data-model diagram a stranger can read.** The subtitle says how to read it (a box is a
table, an arrow from A to B means A holds a key that points at B). The legend gives every
colour an icon and a plain meaning; the glossary defines only the terms the picture uses (fact,
dimension, PK, SCD type 2 ...) in everyday words and says why each table has its role; key
columns and review notes carry icons beside the words. Arrows name their key column only where
labels cannot collide: with two facts sharing dimensions they used to stack on top of each
other, so the diagram now says to add `--columns` instead.

**A wide legend no longer overlaps the glossary.** `graph.json`'s glossary starts to the right
of the legend whatever its width, not at a fixed position.

**Review notes wrap wide.** A node in a `graph.json` takes an optional `max_chars` (the
wrap width of its label, default 22, so nothing existing changes). `data-model` sets 40 on
its review notes, which were 12-line towers.

## plugin `v2.11.0` — 2026-11-06

**`data-model --from-dbt ... --mapping map.md` writes a source-to-target mapping.** One
section per model, upstream models first; one row per target column with its source
(`model.column`, or `source.table.column` for a dbt source), the transformation (`copy`,
`rename`, or the expression as written) and the rule (the column's schema.yml tests,
including the target of a `relationships` test and the values of `accepted_values`).

The source is traced through aliases, joins and CTEs that only pass a table through. What
the reader cannot follow is not guessed: a union, Jinja control flow, a subquery in `FROM`,
a CTE that reshapes its input, an unaliased expression, a bare column over several
relations, or a model with no SQL file is marked **needs review** with the reason. The file
is written only after the diagram has passed its gates.

## plugin `v2.10.0` — 2026-11-06

**`data-model --from-dbt <project>` draws a dbt project.** One node per model under
`models/`. A `relationships` test on a column becomes a foreign key, so the model is
classified and reviewed like any DDL table; a column with `unique` and `not_null` tests is
the primary key; `data_type` gives the column type. A `ref()` in a model's SQL is lineage,
drawn as a dashed line from the model to what it is built from. Without `data_type` a model
may classify as unknown; `--roles` corrects it.

`schema.yml` is read by a small YAML subset reader written for this (the plugin installs
nothing from PyPI): maps, lists, scalars, flow collections and `|` / `>` blocks. Anchors,
tags, tabs, repeated keys and several documents are refused with the line number.

## plugin `v2.9.0` — 2026-11-06

**`data-model --columns` and `--roles`.** `--columns` lists each table's columns under its
name, `PK` / `FK` marked. `--roles roles.yml` corrects the classifier with flat
`table: role` lines; the table is drawn `set by you`, the review rules use the new role,
and a table the schema does not define is an error. The file is a small YAML subset, since
the plugin carries no YAML parser; anything richer is refused with the line number.

**A label's line breaks are kept.** `fit_text()`, and so every `pack()` and `pipeline()`
node, joined a label's lines into one run and re-wrapped it, so a label written as
several lines came out as one jumbled paragraph. Each line is now wrapped on its own;
a label without a newline is wrapped exactly as before.

## plugin `v2.8.0` — 2026-11-06

**Draw and review a data model from its SQL.** `data-model --from-ddl schema.sql -o out/`
reads `CREATE TABLE` and `ALTER TABLE ... ADD ... FOREIGN KEY` (PostgreSQL and generic
SQL, standard library only) and draws one node per table and one arrow per foreign key
through the same layout and gates as every other diagram.

Each table is classified as a fact, dimension, bridge or unknown, coloured by role, and
labelled with a confidence; the glossary gives the reason for every call. Five review
rules (`grain`, `surrogate-key`, `scd2`, `orphan-fk`, `snowflake`) draw their findings as
amber notes joined to the table they concern. The roles and the `scd2` rule are
heuristics on names and structure. The fact sits in one column with its dimensions
beside it rather than at the centre of a star. Not an MCP tool yet.

## plugin `v2.7.0` — 2026-10-21

**The viewer's download button saves your edits.** The page is a full editor, but the
button serialised the scene embedded when it was built, so a reader who edited the
page got back the file they were sent. It now saves the scene as it stands in the
page. A refresh or a closed tab with unsaved edits asks first.

**A fan-out can be drawn as a bus.** `PackOptions(edge_style="orthogonal")`, or
`"edge_style": "orthogonal"` in `graph.json`, draws every edge between neighbouring
layers as a trunk beside its source with a square branch into each target. A
one-to-eight fan-out lays out clean in both directions, with no leg cutting a box and
no detour round the diagram. A bus nested inside a wider one never crosses it.

**Labels stay readable on dark fills.** A shape's label with no colour of its own is
now white wherever black would fall short of WCAG's 4.5:1 against the fill. A colour
you give still wins.

**`pack()` nodes take a `font`**: a `Font`, a size, or a `{size, color, align}` dict in
`graph.json`. The box is sized at that size.

**Decision diamonds fit their question.** A `diamond` or `decision` node is sized so
its wrapped label sits inside the rhombus rather than inside its bounding box.

**Every `pack()` shape carries its node id** in `customData`, which survives an edit in
the viewer, so an edited scene can be matched back to the description that drew it.

**The plugin-cache resolver honours `CLAUDE_CONFIG_DIR`.** The import snippet in
`builder_api.md` and the fallback in every `discover` stub looked only under
`~/.claude`, and failed for a non-default config directory.

`REQ-EXCALIDRAW-858` holds the per-node contract with seven cases; `REQ-EXCALIDRAW-848`,
`-853` and `-854` gained one or two cases each.
## plugin `v2.6.0` — 2026-10-13

**The licence is Apache 2.0.** `LICENSE` holds the Apache License 2.0 and `plugin.json` says
`Apache-2.0`, the same licence as the other plugins by the same author. Releases up to v2.5.0
stay under MIT. The bundled Excalidraw, React and React DOM builds keep their own MIT licences.
No code change.

## plugin `v2.5.0` — 2026-10-03

**SVG export, on request.** A scene can now also be written as a standalone `<name>.svg`,
to go into a document or a slide: `save(svg=True)`, `scene --from-json ... --svg`,
`render <scene> --svg`, and `build_scene` with `svg: true`. It is opt-in, so the two-file
output existing callers rely on does not change, and `save()` returns a third path only
when asked.

The SVG is drawn from the scene's elements alone, so it also works on a scene edited on
excalidraw.com, and the same scene gives the same text. Lines come out clean, not
hand-drawn: the rough outlines are Excalidraw's own renderer. The hand-drawn and code
typefaces are embedded from the vendored fonts, so a browser shows them. There is no PNG;
rasterising that text needs a font rasteriser the standard library does not have.

`REQ-EXCALIDRAW-856` holds the contract, with six cases.

## plugin `v2.4.3` — 2026-10-03

**Tool annotations on the MCP server.** The directory policy asks an MCP server to give
every tool all of its applicable annotations, and the four tools had none. All four now
declare `readOnlyHint`, `destructiveHint`, `idempotentHint` and `openWorldHint`.
`build_scene`, `render_html` and `discover_repo` write files and replace a same-named
one, so they are destructive and not read-only; `graph_schema` is read-only. All four
are idempotent, since the same input writes the same bytes, and none is open-world.

**A privacy section in the README**, which the policy asks to be reachable from a link.

## plugin `v2.4.2` — 2026-10-03

**A listing icon.** The directory asks for a square PNG, and the icon can be set only
when the plugin is first saved or submitted, so it goes in before the first submission:
`.claude-plugin/icon.png`, 512 by 512.

**README corrections found while reading the directory policy.** `discover_repo` always
writes a starter script, to `make_diagram.py` in the server's working directory unless
given a path, and overwrites a file of that name; the README had said it wrote only when
given a path. It now also says where the local MCP server runs, and that a generated
starter script falls back to the plugin cache to find the builder. No code changed.

## plugin `v2.4.1` — 2026-10-03

**A README inside the plugin folder.** The directory listing shows the README that sits
beside `.claude-plugin/plugin.json`, and until now only the repository root had one. It
says what the plugin runs, what it writes and that it makes no network call, and it
records where the vendored renderer comes from and how to reproduce its one edit.

**macOS and Linux without `python`.** The MCP server starts with `python`, which a system
that ships only `python3` does not have. No single command works on every system, so
`.mcp.json` is unchanged and both skill contracts now say to run the builder with
`python3` where there is no `python`. The README explains how to get the MCP tools too.

**Independence from Excalidraw.** The README now says the plugin is not affiliated with
Excalidraw, writes its open file format and bundles its MIT-licensed library.

**A way to send feedback.** `homepage` in the manifest, a Feedback section in the README,
and two issue forms: something went wrong, and a diagram type you wish it had.

## plugin `v2.4.0` — 2026-09-21

**Three more diagram types, as worked examples.** No new builder primitive; each
generator asserts what the gates cannot see.

- `make_sequence_diagram.py`: participants, lifelines, requests and dashed replies, a
  self-call and an `alt` fragment. It asserts every message ends on a lifeline and
  messages run strictly downwards.
- `make_state_machine.py`: an order's life cycle through `pack()`, with a group and a
  back transition. It asserts every state is reachable and only final states are dead
  ends.
- `make_er_diagram.py`: tables as a header box over a column box, relationships as
  headless arrows labelled `1 x : N y`. It asserts foreign keys and relationships agree.

Worked example 8 in `references/worked_examples.md` is the recipe for all three, and
`mermaid_to_graph.md` now points sequence and ER diagrams at it instead of saying to
flatten them into a flow.

**Two builder bugs the examples found.**

- `frame(paint=Paint(fill="<role>"))` ignored `Scene(roles=…)`: `box()` resolved a
  role name, `frame()` did not, so a legended fragment colour never showed.
- A routed edge between neighbouring layers sent both legs through the same channel.
  The connector went down and came straight back up one vertical line, a stub instead
  of a loop. It now leaves through the far side of its source and enters through the
  near side of its target.

## plugin `v2.3.0` — 2026-09-21

**Group frames are no longer invisible to the gates.** `enclose()` now records which
ids a frame was drawn around, and two existing checks read it:

- `check_overlaps()`, the hard `overlap` gate, also names a box that sits inside a frame
  (or on its caption) without having been enclosed. A frame that claims a box it does
  not group now fails `save()` by default, like any other overlap.
- `check_arrow_crossings()`, the `crossing` gate, also names any arrow or routed line
  that runs through a frame caption.

Still seven gates; no gate changed its name or default.

**`pack()` stops producing both.** A non-member in a layer a group's frame spans is
pushed along its layer out past the frame. The arrows are drawn before the frames, so
`enclose()` can put the caption where nothing crosses it. It tries the top centre, then
the widest clear stretch above or below the frame, wrapped onto two or three lines if
that is what fits. Routed lanes keep a frame's width clear of groups.

`layout_corpus/` gains `group_with_outsider_tb` and `caption_under_fan_out_tb`. With
the new checks and the old `pack()`, the corpus reads nine hits (three captions crossed,
six boxes in frames that do not hold them); with the new `pack()`, none.

**Minor bump because the `overlap` gate is stricter.** A hand-written generator that
placed a box inside an `enclose()` frame without enclosing it now raises. Enclose it,
move it, or pass `Gates(overlap="warn")`. Every example in this repo stays clean.

## plugin `v2.2.1` — 2026-09-21

**A group on the first row no longer fails `scene --from-json`.** The title and subtitle
sat at a fixed height above `y = 0`, but a group frame that encloses first-row nodes puts
its label above `y = 0` too, so any description with a subtitle and such a group was
refused by the `text_overlap` gate. They now sit above the highest thing `pack()` drew.

**A layout ratchet.** `TestLayoutRatchet` packs the fourteen graphs in
`scripts/layout_corpus/`, which were written to stress the layout (a K5, a 12-way fan-out
and fan-in, skip edges, shared group members, forced tiny boxes, the case above) and not
to pass. It counts what each of the seven checks finds and compares that with
`_baseline.json`: a count that rises fails as a regression, and a count that falls must
be re-recorded (`EXCALIDRAW_RATCHET_UPDATE=1`) so the gain cannot slip back. The baseline
is not all zeros, so a change that silences a check shows up too.

## plugin `v2.2.0` — 2026-09-20

**Mermaid in, without a parser.** `references/mermaid_to_graph.md` says how a Mermaid
flowchart maps onto `graph.json`, node shape by node shape and edge kind by edge kind,
with a worked line-by-line translation and an explicit list of what Mermaid expresses and
this builder does not. The model reads it and writes the graph; nothing parses anything,
so there is no second authoring language to keep working. The output is a real editable
scene, which is what the official JS bridge gives up on for every diagram type but
flowcharts.

**The timing generators are examples now.** `make_timing_diagrams.py` and
`make_autosar_timing.py` moved from `docs/` into
`plugin/skills/excalidraw-diagram/examples/`, so `TestExampleDiagrams` runs them and
holds them to the same seven checks as every other example — they were outside the suite
while being cited as proof that timing diagrams need no builder primitive. Worked example
7 in `references/worked_examples.md` is the recipe: one unbound `path(heads="none")` per
signal, one `box()` per bus cell, and your own asserts, because three of the seven gates
never see an unbound trace.

## plugin `v2.1.0` — 2026-09-20

**The viewer no longer fetches anything.** `<name>.html` used to load Excalidraw, React
and its fonts from unpkg on first open; now it carries them. The pinned runtime is
vendored in `excalidraw_engine/runtime/` (1.6 MB) and inlined into the page, so opening a
diagram issues **zero network requests** — verified against a Chrome net log with DNS
pointed at nothing. Nothing about the build changed: the builder still imports no HTTP
client and downloads nothing, at any point.

```python
s.save("flow", out_dir)                    # 1.6 MB page, opens offline (the default)
s.save("flow", out_dir, offline=False)     # ~100 KB page, loads the runtime from unpkg
```

```bash
python excalidraw_builder.py scene --from-json graph.json -o out/ --cdn
python excalidraw_builder.py render flow.excalidraw out/ --cdn
EXCALIDRAW_DIAGRAM_OFFLINE=0 python docs/make_repo_map.py out/   # the default, flipped
```

- **Fixed: the CDN page linked a stylesheet that does not exist.**
  `excalidraw.production.min.css` is not published in `dist/` for 0.17.6, so every viewer
  page has been 404-ing on it; the styles come from the bundle. The `<link>` is gone.
- **Fixed: an empty asset path sent the page to unpkg.** The bundle reads
  `window.EXCALIDRAW_ASSET_PATH || <unpkg>`, so `""` was falsy and the fonts and the lazy
  chunk were fetched anyway. The offline page sets `"./"`.
- The vendored bundle carries one edit: Excalidraw's `VITE_APP_FIREBASE_CONFIG` — the
  config for *their* collaboration backend, which this viewer never starts — is replaced
  by `'{}'`. Its `apiKey` is a Google API key by format, and a public repository is the
  wrong place to store another project's, however public it already is upstream.
- The lazily imported `vendor-*.js` chunk (2.96 MB) is deliberately **not** vendored: a
  scene renders identically without it. The Mermaid-to-Excalidraw dialog is the one
  feature that needs it, and `--cdn` still serves it.
- A scene that spells `__RUNTIME__` in a label can no longer forge part of the page: the
  template is filled in a single pass.
- New `REQ-EXCALIDRAW-854` with `CasesOfflineViewer`; `README.md` gains
  "Everything happens on your machine".

## plugin `v2.0.0` — 2026-09-16

**Breaking: the `Scene` API takes values, not argument lists.** A 1.x generator
passed `x, y, w=, h=, fill=, stroke=, dashed=, font_size=, color=, align=` to
nearly every call, and the same few names travelled through forty signatures.
Each call now takes one `at`, one `paint` and one `font`:

```python
s.box("API", (320, 60), paint="blue", font=14)          # was box("API", 320, 60, fill="blue", font_size=14)
s.label("note", (40, 90), font=Font(12, align="left"))  # was label("note", 40, 90, size=12, align="left")
s.save("flow", out_dir, gates=Gates.strict())           # was five *_check="error" arguments
```

`at` is `(x, y)`, `(x, y, w, h)` or a `Rect`. `paint` and `font` accept a plain
colour or size. A mistyped 1.x key raises instead of being silently dropped.
`row`/`column`/`grid` are now forms of one `arrange()`. `save()` takes one `Gates`
value in place of seven keyword arguments. `Gates.strict()` is the ship setting,
and `"off"` replaces `allow_overlap=` / `allow_short_arrows=`. `references/builder_api.md`
ends with a 1.x → 2.x migration table. **The graph JSON did not change.**

**Output did not change either.** Every example and `docs/repo_graph.json` was
rendered before and after, and the `.excalidraw` files match value for value.

**The 2,298-line file is now a package.** `excalidraw_builder.py` keeps the import
name and the CLI. The code lives in `excalidraw_engine/`, one module per
responsibility, none over 500 lines. `Scene` is assembled from focused mixins over
a shared `Canvas`. `pack()` is a run object with one method per step. The
requirement engine's design review goes from 48 candidates to none.

**An MCP server.** `scripts/mcp_server.py`, registered by `plugin/.mcp.json`, gives
an MCP client `build_scene`, `render_html`, `discover_repo` and `graph_schema`. It is
stdlib only, and new `REQ-EXCALIDRAW-852` covers it with 16 tests.

- Gate warnings print to stderr, not stdout.
- `Scene(font=…)` is `Scene(typeface=…)`; the `hand_drawn=` alias is gone.
- `s.rect(node)` replaces reaching into `s._geom`.
- `fit_text()` is a module function taking `size=` and `min_size=(w, h)`.
- `pipeline()` and `arrange()` refuse an unknown step kind or item key.
- `ARCH-EXCALIDRAW-031` CASE-2 described a legend check that fires with no legend
  drawn; it now matches the behaviour its child requirement always stated.
- `test_excalidraw.py` called `unittest.main()` mid-file, so running it as a
  script skipped the last three test classes. The call is now at the end.

## plugin `v1.1.0` — 2026-09-07

**A diagram without writing Python.** Until now the only way in was to write a
generator script and choose every coordinate — right when the layout carries
meaning, and a poor trade when you just want a picture of a fifteen-node flow.

```
python scripts/excalidraw_builder.py scene --from-json graph.json -o out/
```

`graph.json` names nodes, edges, groups and a direction. No coordinates anywhere.
`Scene.pack()` layers the graph by depth, orders each layer to keep connected
nodes together, places everything, and runs the same seven gates a hand-written
generator answers to. `pack()` is also callable from a generator, for a diagram
that is auto-laid-out in one region and hand-placed in another.

**The routing is the part that matters.** Barycenter ordering — the classic
second pass — minimises crossings between *edges*; this builder's gate measures
an edge cutting through a *box*. So ordering narrows the problem and never closes
it: an edge whose straight line would cut a third box is routed instead, out
through the gap between rows, across the empty strip between two layers, and
along a lane of its own past the diagram. Feedback edges are always routed, so a
cycle never cuts back across the flow.

Fifteen tests cover it (65 → 80), including two independently authored
feedback-edge graphs — a layout that only works on the graph it was written
against is not a layout — plus both orientations, a 200-node chain, disconnected
components, a 12-way fan-out, and every malformed description.

**`SKILL.md` is 196 lines, down from 731.** Every binding rule still states
itself in the file. What moved out is the material that *illustrates* them:
`references/builder_api.md` (every call, how to import the builder, the
`graph.json` schema) and `references/worked_examples.md` (the repo-poster recipe
and the ❌ → ✅ variants). `SKILL.universal.md` is 200 lines and back in step.

- New `ARCH-EXCALIDRAW-034` (auto-layout) with `REQ-EXCALIDRAW-851` (`pack()`),
  and `REQ-EXCALIDRAW-850` (the `scene` verb) under the CLI capability.
  `ARCH-EXCALIDRAW-032` / `REQ-EXCALIDRAW-848` now say four verbs, not three.
- `check_arrow_crossings()` and `pack()` read one geometry helper, so the layout
  cannot disagree with the check that judges it.
- `ARCH-EXCALIDRAW-033` cited a quality rule by its number; it now cites the rule
  by name, because renumbering the list would have broken the link silently.

**The skill no longer explains someone else's tool.** Three of the four worked
generators drew requirement-manager — the repo this skill was split out of. They
draw *this* one now: `make_explainer.py` teaches what the skill is,
`make_full_architecture.py` is the layered poster of this plugin, and
`make_iso5807_flowchart.py` is the builder's own path from a description to two
files. The ❌ → ✅ variants and the quality rules stopped citing `reqmap.py` as
their example of a real identifier.

That pass found one real defect: the stub `discover` writes into an external repo
still resolved the builder from the **old** plugin's cache path, so every
scaffold it generated would have failed to import. Fixed.

**The no-arg smoke test, `render` and `discover` are untouched.**

## plugin `v1.0.1` — 2026-09-06

**The skill now says out loud that it is for people who do not understand the thing.**
Most of the time this skill is reached for by someone who wants a picture *because*
the prose did not land. The contract only implied that: the readability rules were
there, `examples/make_explainer.py` was there, but nothing in the trigger phrases or
the worked examples named the case, and no requirement held the obligation.

- `SKILL.md` / `SKILL.universal.md` — "explain how X works" / "I don't understand X"
  (and the Romanian forms) are now triggers; a **When to use** bullet and worked
  example **6** show the teaching-diagram shape, with `make_explainer.py` as the
  template.
- `ARCH-EXCALIDRAW-033` (explanatory output) and `REQ-EXCALIDRAW-849` (the `legend()`
  and `glossary()` keys) are the requirement-side of that promise, tagged into the
  builder and covered by five new tests (60 → 65).

**Fixed: the import resolver pointed at the old plugin.** Both contracts told an
external generator to look in `~/.claude/plugins/cache/requirement-manager/...` and,
on failure, to `/plugin install requirement-manager`. That was where the skill lived
before the split; installing *this* plugin put the builder somewhere the resolver
never looked. Now `excalidraw-diagram/excalidraw-diagram`.

**Fixed: `SKILL.universal.md` had drifted.** It was missing the minimal example, the
full quality rules, the tips and all the worked examples — none of which are Claude
Code-specific. Re-synced; the two files differ only in the tool-specific parts again.

**Housekeeping in `requirements/`.** `ARCH-EXCALIDRAW-030/031/032` still carried
`milestone: v2.4` and `skills/...` paths from the repository they came from; now
`v1.0.0` and `plugin/skills/...`.

## plugin `v1.0.0` — 2026-09-06

First release as its own plugin. The skill was developed inside
[requirement-manager](https://github.com/alxmax/requirement-manager) and shipped there
through plugin `v6.0.0`; this is the same code, split into a repository of its own.

**Why split.** It shared a repository with the requirement engine and nothing else — no
imports in either direction, no shared runtime, no shared configuration. The only mentions
of `reqmap.py` inside the skill are strings drawn *inside* example diagrams. A consumer who
wanted diagrams had to install a requirements engine to get them, and a change to either
one took the other's CI with it.

**What came across.** Every file, and the history: `git log` reaches the original 43
commits through a `git subtree split`, so `git blame` still answers.

**What is new here.**

- `scripts/check_versions.py` — `plugin.json` is the source of truth and
  `marketplace.json` repeats the version twice; a bump that misses either place ships a
  release nobody receives, silently. Now checked, with `--fix` to sync.
- CI runs the builder smoke on **six** platform/version combinations (3.9, 3.12, 3.13 ×
  ubuntu, windows) rather than the two it had as a guest job, plus a job that runs every
  example generator — a worked example that raises is a documentation defect.
- A CHANGELOG-entry check on the version bump.

**Nothing about the skill's behaviour changed.** Same builder, same 60 tests, same output.
