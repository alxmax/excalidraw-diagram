---
id: REQ-EXCALIDRAW-863
status: confirmed
level: code
layer: feature
owner: Alex
satisfies: [ARCH-EXCALIDRAW-034]
---

# pack(): nothing asked for is missing from the drawing

## Description
> The gates judge how a diagram looks. One that lacks a relation passes every gate, and
> the reader has no way to tell. So `pack()` compares what it was given with what was
> drawn, and refuses to return a drawing that leaves something out.

Every bullet below is binding.
- `pack()` raises `ValueError` when a node, an edge or a group it was given is not in the drawing, and names each one.
- A label, a sublabel or a group caption that is not drawn counts as missing.
- Two edges between the same pair of nodes need two connectors.
- `left_out()` reads the drawn elements, not the layout's own records, so a step that skips an edge cannot vouch for it.

## Cases
CASE-1 — a complete drawing raises nothing
  Given  a cyclic graph with labels, a sublabel, a step, a repeated edge and a group
  When   `pack()` lays it out in either edge style, on a scene that already holds a title
  Then   it returns every node and raises nothing

CASE-2 — a missing connector or frame is named
  Given  a layout step that skips a routed edge, a bus, a repeated edge or the group frame
  When   `pack()` runs
  Then   `ValueError` names that edge or that group

CASE-3 — a missing text is named
  Given  a layout step that drops an edge label, a group caption or part of a node's label
  When   `pack()` runs
  Then   `ValueError` names the edge, the group or the node

## Context
**Notes**
- A connector that is not bound is matched to the boxes its two ends touch, because a bus
  and a routed edge carry no binding.
- It is not a gate: a gate can be turned off, and no caller wants a relation left out.
- A foreign key lost before the graph exists is out of its reach. [[REQ-DATAMODEL-917]] covers that.

**Current implementation**
- `left_out()` in `plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/complete.py`,
  called at the end of `pack()` in `pack.py`.
- `CasesExcalidraw034` in `plugin-full/skills/excalidraw-diagram/scripts/test_excalidraw.py`.
