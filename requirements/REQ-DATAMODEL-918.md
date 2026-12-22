---
id: REQ-DATAMODEL-918
status: confirmed
level: code
layer: feature
owner: Alex
satisfies: [ARCH-DATAMODEL-036]
---

# A large schema: one picture of all of it, and one per fact

## Description
> A schema of a hundred tables drawn as one picture shows that it is large and little else,
> and a fact with some twenty dimensions could not be drawn at all, because the key names on
> its arrows landed on each other. The reader needs the whole and each star on its own.

Every bullet below is binding.
- `graph_from_tables()` leaves the key names off every arrow when a trial layout shows one of them on top of something, and the subtitle then points at `--columns`.
- The `data-model` command also draws one scene per fact-like table when the schema has more than 25 tables and at least two such tables. Each is called `<name>-<table>`.
- Such a scene holds the table, every table its foreign keys reach, and what the review found on them, with the roles the whole schema gave them.
- Its legend, its "Why" rows and its "Review of" rows name only what it draws.
- The command prints a warning naming the table when its own scene fails a gate, and keeps the other scenes.

## Cases
CASE-1 — the key names go only when they would meet
  Given  one fact with 99 dimensions, drawn as usual and with its dimensions kept in one column
  When   each is drawn
  Then   the first passes every gate with every key name, and the second leaves them all off

CASE-2 — one scene per fact above the limit
  Given  three facts in a schema of 26 tables, and three in a schema of 25
  When   the `data-model` command draws each
  Then   the first writes the whole and three stars, each holding its fact and that fact's dimensions. The second writes one scene

CASE-3 — a star keeps its own findings and reasons
  Given  a large schema with one finding, on a dimension only the second fact uses
  When   the stars are cut
  Then   only the second star shows the finding, and the first explains no table it does not draw

CASE-4 — a star that cannot be drawn
  Given  a large schema with one star that fails a gate
  When   the `data-model` command draws it
  Then   a warning names that table, and the whole and the other stars are written

## Context
**Notes**
- The stars are added to the whole picture, not drawn instead of it, so a table no fact
  reaches is still on a page.
- One fact with 99 dimensions gave 456 overlapping labels and no output. [[REQ-DATAMODEL-919]]
  now gives the labels room, so leaving them off is the last resort.

**Current implementation**
- `stars()` in `plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/stars.py`;
  `_labels_meet()` and `_draw()` in `data_model.py` beside it.
- `TestLargeSchema` in `plugin-full/skills/excalidraw-diagram/scripts/test_data_model.py`.
