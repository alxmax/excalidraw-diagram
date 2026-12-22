---
id: REQ-DATAMODEL-921
status: confirmed
level: code
layer: feature
owner: Alex
satisfies: [ARCH-DATAMODEL-036]
---

# Partitions are drawn as the one table they belong to

## Description
> A database dump lists every monthly partition as a table. Drawn one by one they bury
> the model: one public schema became 72 boxes, 55 of them the same payment table.

Every bullet below is binding.
- `parse_ddl()` reads PostgreSQL's `ATTACH PARTITION` and `CREATE TABLE ... PARTITION OF`, and returns the partitioned table without its partitions.
- The partitioned table takes the foreign keys of its partitions, each once.
- A foreign key that points at a partition points at the partitioned table instead.
- A partition's primary key is not given to the partitioned table, because it makes a row unique in that partition alone.
- `parse_ddl()` raises `ValueError` when a `PARTITION OF` names a table the script does not define.
- `parse_ddl()` keeps a table attached to an undefined table as an ordinary one.
- The box of a partitioned table states its number of partitions, and the glossary explains the line.

## Cases
CASE-1 — attached partitions
  Given  a payment table with three attached partitions, each with the same foreign key
  When   `parse_ddl()` reads the script
  Then   one payment table is returned, with three partitions and that key once

CASE-2 — PARTITION OF
  Given  partitions made with `PARTITION OF`, one split further, and a key that points at one
  When   `parse_ddl()` reads the script
  Then   only the partitioned table remains, and the key points at it

CASE-3 — an undefined parent
  Given  a `PARTITION OF` and an `ATTACH PARTITION` that name a table the script does not define
  When   `parse_ddl()` reads each
  Then   the first raises `ValueError` naming both tables, and the second keeps its table

CASE-4 — the box states the count
  Given  the payment table with three partitions, and the same table with none
  When   `graph_from_tables()` is called on each
  Then   only the first box and glossary mention partitions

## Context
**Current implementation**
- `_partition()` and `_fold_partitions()` in
  `plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/ddl.py`.
- `TestPartitions` in `plugin-full/skills/excalidraw-diagram/scripts/test_data_model.py`.
