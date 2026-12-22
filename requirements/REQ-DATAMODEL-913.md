---
id: REQ-DATAMODEL-913
status: confirmed
level: code
layer: feature
owner: Alex
satisfies: [ARCH-DATAMODEL-036]
---

# Facts sharing dimensions on opposite sides of them

## Description
> Two facts that share dimensions drew their arrows across each other, and a bridge or
> factless table pushed its arrows into long loops round the diagram. Putting a fact on the
> other side of the dimensions lets each arrow run straight into the dimension next to it,
> which is how a star schema is drawn when there is more than one star. Which facts go
> across is measured on the drawn layout, not assumed to alternate.

Every bullet below is binding.
- With two or more fact-like tables, a fact or a bridge, the layout tries each choice of which sit on the far side of the dimensions and keeps the one with the fewest routed edges, then the fewest crossing pairs.
- The first fact-like table stays on the near side, because a mirrored layout costs the same.
- Every second fact-like table in schema order is the baseline: it wins any tie, and it is the answer beyond either search limit.
- The search has two limits: eight fact-like tables, and 40000 for layouts to try times edges squared. Both count work, so one schema draws the same on every machine.
- The only fact-like table, when there is one, is never moved; [[REQ-DATAMODEL-919]] places its dimensions.
- The foreign-key arrow of a laid-out table still runs from that table to the dimension.

## Cases
CASE-1 — two facts, no crossing
  Given  two fact tables that share two dimensions
  When   the graph is built and drawn
  Then   the second fact is flipped, and the drawing has no crossing pair of arrows and no routed edge

CASE-2 — one fact, nothing flipped
  Given  a schema with one fact table and a few dimensions
  When   the graph is built
  Then   no edge carries `flip`

CASE-3 — many facts, measured
  Given  an order process of five fact-like tables and eight dimensions, one dimension reached only by a flipped bridge
  When   it is drawn with its columns listed
  Then   at most one edge is routed and at most five pairs of arrows cross, and that dimension shares its column with the others

CASE-4 — the search beats alternating
  Given  five fact-like tables for which alternating sides routes an edge round the diagram
  When   the graph is built and drawn
  Then   one table is flipped instead of two, and the drawing has no routed edge and two crossing pairs

CASE-5 — too many to search
  Given  more than eight fact-like tables
  When   the sides are chosen
  Then   every second one is flipped, and no candidate layout is drawn to measure it

CASE-6 — a large schema stays inside the work limit
  Given  schemas of a hundred tables with two to ten facts
  When   the graph is built
  Then   the layouts measured times edges squared never pass the limit

## Context
**Notes**
- Measured on the order process: routed edges 3 to 1 and crossing pairs 11 to 10 by alternating,
  then 10 to 9 by the search. With many facts crossings are a property of the graph, so the
  layout reduces them and does not remove them. The two-fact case goes from one crossing pair
  to none.
- Those figures date from when review findings were boxes of their own. Without the boxes the
  order process has no routed edge and two crossing pairs, or one and five with columns listed.
- On the no-prefix shop of that time, two fact-like tables, alternating gave one routed edge and three
  crossing pairs, and the search gives none and one.
- A hundred tables with five facts took 49 seconds when only the number of facts was limited,
  because one layout of them takes about two seconds.
- Routed edges weigh more than crossings because a line looping round the diagram is the
  worse defect.

**Current implementation**
- `best_right()` in `plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/sides.py`;
  `_flipped()` and `graph_from_tables()` in `data_model.py`; the layout in `pack.py`.
- `TestStarLayout` in `plugin-full/skills/excalidraw-diagram/scripts/test_data_model.py`.
