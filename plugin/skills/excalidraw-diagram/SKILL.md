---
name: excalidraw-diagram
description: >-
  Generate Excalidraw diagrams (.excalidraw scene files) AND an HTML viewer
  from a description of a system, flow, or architecture. Use this when the
  user asks for a picture of one: an Excalidraw diagram, a hand-drawn / whiteboard style
  schematic, an architecture poster, a flowchart, a sub-agent or pipeline
  diagram, or says things like "draw the architecture", "make a schema",
  "diagram this repo", "schemă excalidraw", or "put the diagram in an HTML".
  Also use it for an explanation the user wants to see: "explain X with a
  diagram", "show me how X works in a picture", "explică-mi cu o schemă". Do
  not use it for a plain "explain how X works" that asks for no picture, or for
  charts of numbers. Produces two files: a valid .excalidraw to edit in the
  Excalidraw editor and an .html page to look at.
---

# Excalidraw diagram

Turn a description of a system into a real **Excalidraw scene** (`.excalidraw`), editable
in the Excalidraw editor, plus an **HTML viewer** (`.html`): a read-only, offline picture of it that zooms and pans.
There is no program to run. **You write the scene JSON yourself**, so you carry the
invariants and the seven readability checks below.
[`references/excalidraw_format.md`](references/excalidraw_format.md) has every field;
[`references/example_scene.json`](references/example_scene.json) is a correct scene to copy from;
[`references/worked_examples.md`](references/worked_examples.md) has the layouts;
[`references/viewer_template.md`](references/viewer_template.md) has the HTML page.

## What this skill does and does not do

- **Reads** only the files in the user's project that the requested diagram is about.
- **Writes** exactly two files per diagram, `<name>.excalidraw` and `<name>.html`, in the folder
  the user names or the current one. A system too large for one diagram gets several.
- **Runs no command or script.** Every check below is arithmetic on your own table.
- **Sends no data anywhere.** It opens no network connection, changes no setting and keeps
  nothing between conversations.
- The HTML page holds one short script. It runs only in the user's browser, when they open the
  page, and only draws the diagram and moves or zooms it.

## The goal

**A schematic an outsider can understand with no prior context**: real components,
the flow between them, how it is invoked, how it ships. Three things pass:
1. **Substance**: real identifiers (`viewer.py`, `save()`), the actual workflow, and each
   layer (internal flow, integration, distribution) that carries information for *this*
   reader; a layer that tells them nothing stays out.
2. **Readability**: a title, a one-line subtitle, one focus, a legend when colour means a
   role, a glossary for jargon, one reading direction, zero overlaps or crossings.
3. **Self-check**: you work out the seven checks below on your coordinates before saving, and
   the three design checks after them.

## Workflow

**Ask before writing files.** If the request turns out to ask for no picture or file, answer
it, then offer the diagram. Write nothing until the user says yes.

1. **Understand the subject.** When it is the user's project, read its README and layout first. List the
   nodes, the directed edges (each with a verb), the groups and the reading direction.
2. **State the plan before drawing.** Write down the regions, the node count per region
   (12 at most, 40 in the file), the focal path and its one or two focal nodes, and what you cut to
   stay in budget. Then **plan on a grid, in a table, before any JSON.** One row per node: id, label,
   shape, role colour, `x`, `y`, `w`, `h`. Compute sizes and positions with the rules
   below; never guess a coordinate by eye.
3. **Write the elements** in paint order: frames and containers first, then shapes, each
   followed by its bound text, then arrows, each followed by its label, then free text.
4. **Do the self-check** on the table, by calculation. Fix the coordinates and re-check until all seven
   checks are clean.
5. **Write both files**: `<name>.excalidraw`, then `<name>.html` from the viewer template.
   ONE scene per request; several views stack as labelled regions in it. Past 40 nodes, one scene
   per level (see the node budget).

## Element invariants (break one and the import misbehaves)

- **Envelope:** `{"type":"excalidraw","version":2,"source":"excalidraw-diagram-skill",
  "elements":[…],"appState":{"gridSize":null,"viewBackgroundColor":"#ffffff"},"files":{}}`.
- **Every element carries the full base**: `id, type, x, y, width, height, angle:0,
  strokeColor, backgroundColor, fillStyle:"solid", strokeWidth:2, strokeStyle,
  roughness, opacity:100, groupIds:[], frameId:null, roundness, seed, version:1,
  versionNonce, isDeleted:false, boundElements:[], updated, link:null, locked:false`.
- **Ids are unique** across the scene. Use `<type>-<n>-<8 hex>`, with `n` counting up.
- **`seed` and `versionNonce`** are distinct random integers in 1..2147483647, two per
  element. Never reuse one; the seed drives the hand-drawn wobble.
- **Text in a shape is two-way.** The text has `containerId` = shape id,
  `textAlign:"center"`, `verticalAlign:"middle"`. The shape lists
  `{"type":"text","id":<text id>}` in `boundElements`. Centre the text's box in the shape.
- **An arrow between shapes is two-way.** The arrow has `startBinding` and `endBinding`
  `{elementId, focus:0, gap:14}`. BOTH shapes list `{"type":"arrow","id":<arrow id>}`.
  An arrow label is text with `containerId` = arrow id, listed in the arrow's `boundElements`.
- **Arrow geometry:** `x,y` is the start point; `points` are relative to it, the first
  always `[0,0]`. Start and end 14px outside each border. `width`/`height` span the
  points. Add `lastCommittedPoint:null`, `startArrowhead:null`, `endArrowhead:"arrow"`,
  `elbowed:false`.
- **Right angles only.** Shapes sharing a row or column get one straight leg in the
  shared span. Any other arrow is a right-angle elbow written as multi-point `points`
  (out of the facing side, turn in the gap, into the facing side; still bound at both
  ends, which works in Excalidraw 0.17.6). Each connector on a shared side gets its own
  attach point, 12px+ apart. A diagonal leg fails the check.
- **Text fields:** `text`, `originalText` (identical), `fontSize`, `fontFamily`
  (1 hand-drawn, 2 normal, 3 code), `lineHeight:1.25`, `autoResize:true`.
- **Style:** `roughness` 0 (clean, the default) or 1 (sketch), the same for every element.
  Rectangles take `roundness:{"type":3}`; ellipses, diamonds and text take `null`.
- **Frames go behind.** A grouping rectangle is listed before its members so they paint on top.

## Sizing and layout (the grid)

- **Text extent:** width = longest line's characters × fontSize × 0.58; height =
  lines × fontSize × 1.25.
- **Box size:** `w ≥ chars × size × 0.65 + 20` and `h ≥ lines × size × 1.6 + 16`.
  Keep labels to 2–3 words per line; detail goes in a free caption under the box.
- **Columns:** `col_x[i+1] ≥ col_x[i] + col_w[i] + 80`. **Rows:** at least 60px apart
  vertically. Two shapes joined by a labelled arrow need a gap of at least the label's
  width plus 76px (14px off each border, then 24px of line each side of the label).
- **Frames:** 24px padding round their members. Their caption sits 24px above the top edge.
- **Free text** stays 16px clear of every shape and arrowhead.
- **Parallel nodes** go in one frame with ONE arrow in and ONE out, never N×N arrows.
- **Feedback edges** never run straight back across the flow. Route them below the row
  as an unbound arrow (`startBinding:null`, `endBinding:null`) through 4 points, dashed,
  in grey `#343a40`.
- **9–12 nodes per region, 40 per file.** Past either, split into levels: an overview with one box
  per part, and a scene per part, `<name>-<part>`. The second line of a part's box names that file.
- **Expand, don't cram.** The canvas is unlimited; never shrink type below 12px.

## The seven self-checks (work through all of them on your table before saving)

A scene that fails any of these is not delivered.

1. **overlap**: no two non-frame shapes overlap by more than 1px on both axes, and no
   shape sits inside a frame that does not group it.
2. **short_arrows**: every bound arrow is at least 24px long.
3. **crossing**: the straight line between a bound arrow's two centres cuts no unrelated
   shape (inset 4px) and no frame caption. Move the box or route the arrow under.
4. **legend**: once a legend exists, every non-white `backgroundColor` on a shape appears
   in it.
5. **overflow**: every bound text's width and height fit inside its shape.
6. **text_overlap**: no two free texts (titles, captions, legend rows) overlap.
7. **label_fit**: an arrow's length minus its label's extent along it leaves at least
   24px of visible line at each end.

Also check that every `boundElements` entry points to an element that points back, and
that every `containerId`, `elementId` and `id` resolves.

**The three design checks** (fix every one):
- **focus**: at most 2 shapes in the accent colour, and at most 4 role fills beside
  neutral grey and the accent.
- **node_budget**: no region or frame holds more than 12 nodes, no file more than 40 (a group of
  cells that reads as one thing, like one waveform row, counts once).
- **orthogonal**: no bound arrow has a leg that is neither horizontal nor vertical.

## Quality rules (required, not polish)

1. **Title (28–32px) plus a one-line subtitle (14–16px)** saying what the diagram shows
   and its reading direction.
2. **One focus.** Fills default to neutral grey. One accent colour marks the headline
   path (its arrows) and at most 2 focal nodes. Role colours, at most 4, only where
   colour carries a meaning the legend explains. If you want to accent four things, you
   have not decided what matters yet.
3. **Legend whenever colour means a role.** Use a frame titled "Legend" with an 18×18
   swatch and a label per colour. One colour per distinct meaning, and every colour used.
4. **Label cross-role edges** with a short verb phrase (`validates`, `places order`).
5. **Real identifiers** as node names, never "Service A". Any term a newcomer cannot decode
   goes in a **Glossary** frame (term, then meaning) beside the legend.
6. **Two-tier node text.** The name in the body font (`fontFamily: 2`); the technical
   detail (file, port, command) beneath it as separate free text in `fontFamily: 3` at
   12–13px, inside the shape and grouped with it. Both tiers pass overflow and
   text_overlap. Title ~28–32, body ~14–16, never below 12.
7. **"Explain how X works"** means a teaching diagram. Use everyday words in the boxes,
   read top to bottom, and give one region per idea (the problem, how you use it, what
   is inside), each opened by a section title. Number the main path ①②③, add ONE
   takeaway line under the subtitle (what the reader should remember), and at most 2
   margin notes saying *why*, each joined to its element by a dashed leader and kept
   outside the diagram area.

Palette (fill / stroke): grey `#e9ecef`/`#343a40` (the neutral default), orange
`#ffd8a8`/`#e8590c` (the usual accent), blue `#a5d8ff`/`#1971c2`, green
`#b2f2bb`/`#2f9e44`, violet `#d0bfff`/`#6741d9`, red
`#ffc9c9`/`#e03131`, yellow `#ffec99`/`#f08c00`, teal `#99e9f2`/`#0c8599`, pink
`#fcc2d7`/`#c2255c`. Text and outlines use `#1e1e1e`.

## The HTML viewer

Copy the page in [`references/viewer_template.md`](references/viewer_template.md). Its
short script draws the embedded scene as SVG, opened at full width with zoom and pan: it loads
nothing and works offline. Substitute the title, the text's language code and the scene JSON. **Escape every `</` in the JSON as `<\/`** before embedding it, or a label
containing `</script>` ends the script early. The page is a read-only view; the
`.excalidraw` file is what opens in the Excalidraw editor for editing.

## Pre-delivery checklist

- [ ] Ids unique; every binding two-way; seeds and nonces distinct
- [ ] The seven self-checks clean, with numbers you computed rather than eyeballed
- [ ] Title and subtitle, with the reading direction stated
- [ ] Legend lists every colour used; glossary covers every acronym or project term
- [ ] Every cross-role or non-obvious arrow labelled; real identifiers, no placeholders
- [ ] The three design checks clean: one focus, ≤12 nodes per region, right angles only
- [ ] Every layer drawn tells this reader something
- [ ] **Remove test:** no node can go, no two can merge, no arrow repeats what the layout
  says, no label repeats what colour or shape says
- [ ] A 3-column table would not say the same thing — if it would, make a table instead
- [ ] None of the anti-patterns in `references/worked_examples.md`
- [ ] `</` escaped in the HTML's embedded scene

Then deliver **both** files and say three things: **what it shows** (one sentence),
**how to read it** (the direction, how regions stack), and the **colour legend**.
`<name>.excalidraw` opens in the Excalidraw editor to edit; `<name>.html` opens by double-click.
**Say plainly that the page is only for looking**, and that changes go in the `.excalidraw` file.
