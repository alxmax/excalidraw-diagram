---
id: REQ-DATAMODEL-922
status: confirmed
level: code
layer: feature
owner: Alex
satisfies: [ARCH-DATAMODEL-036]
---

# Warehouse advice is given to a warehouse only

## Description
> Four review rules are advice for a data warehouse. On the database behind an application
> they are wrong: there `customer_id` is the right key. On two public application schemas
> those rules wrote 25 of 25 and 16 of 16 findings.

Every bullet below is binding.
- `review_tables()` runs `surrogate-key`, `snowflake`, `scd2` and `conformed-dimension` only on a schema that `looks_like_warehouse()`.
- The other six rules run on every schema.
- `looks_like_warehouse()` is true when it finds one sign, and false when it finds none.
- A table named `fact_`, `fct_`, `dim_` or `dimension_`, in any spelling, is a sign.
- A table that another one references and whose single key is a `*_key` or `*_sk` column is a sign.
- A referenced table named `calendar` or `date` is a sign when it holds a year, quarter or month column.
- A fact, dimension or bridge set in the roles file is a sign.
- A role that the classifier inferred is not a sign.
- A dbt project always counts as a warehouse.
- When the rules are skipped, a second subtitle line names them and says that a roles file turns them on.

## Cases
CASE-1 — the example schemas
  Given  the demo, clean, no-prefix and order-process schemas
  When   `looks_like_warehouse()` is called on each
  Then   it is true for all four

CASE-2 — an application database
  Given  an order database keyed by source ids, with an email column and a chain of lookups
  When   `review_tables()` is run
  Then   none of the four rules raises an issue, and `grain` still does

CASE-3 — one sign is enough
  Given  that database with one sign added, and with a lookalike such as an `api_key` table or a calendar of an application
  When   `looks_like_warehouse()` is called on each
  Then   it is true for each sign and false for each lookalike

CASE-4 — the roles file decides
  Given  that database with one table set as a dimension, and with one set as unknown
  When   `review_tables()` is run on each
  Then   the first runs all ten rules and the second skips the four

CASE-5 — the diagram says so
  Given  that database, the same with a roles file, and a warehouse
  When   `graph_from_tables()` is called on each
  Then   only the first has the line about skipped checks, and its scene passes the gates

CASE-6 — dbt
  Given  the dbt example, whose tables show no sign
  When   `scene_from_dbt()` draws it
  Then   the surrogate-key finding is shown and no check is reported as skipped

## Context
**Notes**
- `degenerate-dimension` and `junk-dimension` stay on for every schema. They fire rarely, and a
  table of nothing but its key is worth a look in any database.

**Current implementation**
- `looks_like_warehouse()` and `WAREHOUSE_RULES` in
  `plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/review.py`.
- `TestWarehouseEvidence` in `plugin-full/skills/excalidraw-diagram/scripts/test_data_model.py`.
