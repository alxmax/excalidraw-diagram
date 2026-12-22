---
id: REQ-DATAMODEL-923
status: confirmed
level: code
layer: feature
owner: Alex
satisfies: [ARCH-DATAMODEL-036]
---

# The review leaves the layout of the tables alone

## Description
> Each finding used to be a box of its own, laid out among the tables. On a large schema those
> boxes pushed tables apart and sent foreign keys round the diagram. The advice made
> the picture it was about harder to read.

Every bullet below is binding.
- A finding adds no node and no edge to the graph description.
- Three schemas, each in five table orders, stay within limits recorded before the change. The limits count routed foreign keys and crossing pairs.
- A table with several findings is drawn, and the glossary explains every one of them.

## Cases
CASE-1 — no worse than before
  Given  the order-process, demo and school schemas, each in five table orders
  When   each is laid out
  Then   the routed foreign keys and the crossing pairs, summed per schema, stay within the recorded limits

CASE-2 — no node, no edge
  Given  those schemas with the review on and with it off
  When   `graph_from_tables()` is called on each
  Then   the nodes are exactly the tables, and both graphs join the same pairs

CASE-3 — many findings on one table
  Given  a fact table with at least three findings
  When   its scene is saved through every gate
  Then   the files are written, and the glossary holds each finding

## Context
**Notes**
- Pinning the amber boxes above their own table was built and measured first. On the public
  AdventureWorksDW sample it raised the routed foreign keys from 15 to 25, because the
  boxes make each column taller. The line in the box lowered them to 12.
- Table order alone moves that count by five or six, so one order proves nothing.

**Current implementation**
- `graph_from_tables()` and `_label()` in
  `plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/data_model.py`.
- `TestNotesLeaveTheTablesAlone` in `plugin-full/skills/excalidraw-diagram/scripts/test_data_model.py`.
