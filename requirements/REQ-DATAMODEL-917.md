---
id: REQ-DATAMODEL-917
status: confirmed
level: code
layer: feature
owner: Alex
satisfies: [ARCH-DATAMODEL-036]
---

# Altered tables, SQL Server scripts, and no foreign key left unread

## Description
> A migration adds columns after the table exists, and SQL Server writes its scripts in a
> dialect of its own. A foreign key lost in either is a relation missing from a picture
> that still looks complete, so the reader says so instead.

Every bullet below is binding.
- `parse_ddl()` adds the columns of an `ALTER TABLE ... ADD`, with their keys, whether or not `COLUMN` is written.
- `parse_ddl()` leaves a column the table already has as it is.
- `parse_ddl()` reads every column of a SQL Server `ADD a int, b int`, and the key a `MODIFY` gives an existing column.
- `parse_ddl()` treats `GO` alone on a line as the end of a statement.
- `parse_ddl()` finds a `CREATE TABLE` or `ALTER TABLE` that follows another statement with no separator, also inside `IF`, `BEGIN` or a `DO` block.
- `parse_ddl()` does not read the body of a function, procedure or trigger that comes before its first `;`.
- `parse_ddl()` reads SQL Server's `WITH CHECK ADD`, `PRIMARY KEY CLUSTERED (id ASC)` and bracketed types.
- `parse_ddl()` raises `ValueError` naming the statement when a `CREATE TABLE` or an `ALTER TABLE` holds a `REFERENCES` it did not read.

## Cases
CASE-1 — an added column brings its key
  Given  an `ALTER TABLE` that adds or modifies columns holding a `REFERENCES`, and others that add an index, a default or a check
  When   `parse_ddl()` reads them
  Then   each column and its foreign key join the table, and the others add no column

CASE-2 — a SQL Server script
  Given  a script in the form Management Studio exports, with `GO`, clustered keys and `WITH CHECK ADD`
  When   `parse_ddl()` reads it
  Then   every table has its own columns, its primary key and its foreign keys

CASE-3 — an unread REFERENCES is refused
  Given  a `REFERENCES` in a form the parser does not know, and the same word in a string, a comment or a quoted name
  When   `parse_ddl()` reads each
  Then   only the first raises `ValueError`, naming the statement

CASE-4 — statements with no separator
  Given  each demo schema without its semicolons, a script using `IF` and `BEGIN`, a `DO` block and a function
  When   `parse_ddl()` reads them
  Then   the tables match the separated schema, and the function's own table is not read

## Context
**Current implementation**
- `_added()`, `_statements()` and `_all_read()` in
  `plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/ddl.py`.
- `TestAlteredTables` in `plugin-full/skills/excalidraw-diagram/scripts/test_data_model.py`.
