---
id: REQ-DATAMODEL-920
status: confirmed
level: code
layer: feature
owner: Alex
satisfies: [ARCH-DATAMODEL-036]
---

# CamelCase names mean the same as snake_case ones

## Description
> SQL Server schemas write CustomerKey where others write customer_key. Rules that know
> one spelling raise false alarms on the other, and miss its fact tables.

Every bullet below is binding.
- `snake(name)` splits a name into lower-case words joined by underscores, and keeps a run of capitals such as `IP` as one word.
- `classify_tables()` and `review_tables()` recognise table and column names in that form.
- `parse_ddl()` keeps the spelling of an unquoted name for the rules, although it folds the name to lower case.
- The diagram and the findings show each name as `parse_ddl()` stores it, never split into words.

## Cases
CASE-1 — words
  Given  names in CamelCase, snake_case and capitals, one with an acronym
  When   `snake()` is called on each
  Then   each gives the same lower-case words

CASE-2 — the same roles
  Given  one star schema written in snake_case, and in CamelCase with brackets, quotes and neither
  When   `classify_tables()` is run on each
  Then   every table has the same role and confidence in all four

CASE-3 — no false alarm
  Given  that star, which has surrogate keys and a full history
  When   `review_tables()` is run on each spelling
  Then   no issue is returned

CASE-4 — a real problem is still found
  Given  the CamelCase star with half a history, and with a source id as its key
  When   `review_tables()` is run on each
  Then   the first raises `scd2` and the second raises `surrogate-key`

CASE-5 — names are shown as stored
  Given  a bracketed CamelCase table and an unquoted one
  When   `parse_ddl()` reads them
  Then   the first keeps its capitals and the second is lower case

## Context
**Current implementation**
- `snake()` in `plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/names.py`,
  called through `Table.words()` in `ddl.py`.
- `TestNames` in `plugin-full/skills/excalidraw-diagram/scripts/test_data_model.py`.
