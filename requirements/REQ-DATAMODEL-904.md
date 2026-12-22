---
id: REQ-DATAMODEL-904
status: confirmed
level: code
layer: feature
owner: Alex
satisfies: [ARCH-DATAMODEL-036]
---

# Review findings named in the table's box and explained

## Description
> A finding is only useful if the reader can check it and find the table it is about. So
> every issue carries a sentence saying why, and the box of the table it concerns names it.

Every bullet below is binding.
- Each issue from `review_tables()` carries a message that states the cause in a sentence, not a bare label.
- The box of a table with issues holds one line, `review:` and the rules it breaks, each named once.
- That line stands before the table's columns when they are listed.
- The glossary holds one "Review of" row per issue: the table, the rule and the message.
- The subtitle says what a `review:` line is only when at least one issue exists.

## Cases
CASE-1 — every issue is explained
  Given  the issues found in the demo schema
  When   their messages are read
  Then   each message is a sentence stating the cause, not a bare label

CASE-2 — issues are named and explained
  Given  the demo schema
  When   `graph_from_tables()` is called
  Then   each of the four issues is named in its table's box and explained in the glossary

CASE-3 — a clean schema shows no finding
  Given  the demo schema with every problem fixed
  When   `graph_from_tables()` is called
  Then   no box has a `review:` line, and neither the glossary nor the subtitle mentions one

## Context
**Notes**
- Each issue used to be an amber box joined to its table by a dashed line. [[REQ-DATAMODEL-923]]
  records what that cost.

**Current implementation**
- `graph_from_tables()` in
  `plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/data_model.py`.
- `TestReview` in `plugin-full/skills/excalidraw-diagram/scripts/test_data_model.py`.
