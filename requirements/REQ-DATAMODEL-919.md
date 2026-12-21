---
id: REQ-DATAMODEL-919
status: confirmed
level: code
layer: feature
owner: Alex
satisfies: [ARCH-DATAMODEL-036]
---

# One fact with many dimensions, drawn with straight arrows

## Description
> All the dimensions of a fact stood in one column beside it. From about eight on, the arrows
> to the ends were so steep that they would cut the neighbouring boxes, so they were sent
> round the whole diagram instead, and the star no longer looked like one.

Every bullet below is binding.
- `spread_star()` returns a star with no routed edge as it is.
- `spread_star()` puts about half of the tables the fact points at on its other side, and widens the columns in fixed steps until no edge is routed.
- When no step removes every routed edge, `spread_star()` keeps the layout with the fewest, then the fewest crossing pairs. The original wins a tie.
- Tables joined to each other, and a table and its review notes, stay on the same side.
- The layout applies to a schema with one fact-like table and to each fact's own scene.
- A graph description takes `gap`, the space between two layers in pixels.

## Cases
CASE-1 — many dimensions, no detour
  Given  one fact with 8, 16 or 40 dimensions, with and without a review note on each
  When   the graph is built and drawn
  Then   no edge is routed, no pair of edges crosses, and the two sides hold the same number of tables

CASE-2 — a small star does not change
  Given  one fact with six dimensions, and one whose dimensions form a cycle that no layout can draw straight
  When   the graph is built
  Then   no edge carries `flip` and the description sets no `gap`

CASE-3 — joined tables stay together
  Given  one fact with ten dimensions, one of them split into a sub-table
  When   the graph is built
  Then   the sub-table is on the side of the dimension that points at it

CASE-4 — each fact's own scene
  Given  a schema of 30 tables with three facts
  When   the stars are cut
  Then   no star has a routed edge

## Context
**Notes**
- Before, 10 dimensions gave 4 routed edges and 16 gave 10. A review note counts as a table
  here, because it takes the same place in a column.

**Current implementation**
- `spread_star()` and `_halved()` in
  `plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/sides.py`.
- `TestSpreadStar` in `plugin-full/skills/excalidraw-diagram/scripts/test_data_model.py`.
