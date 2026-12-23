#!/usr/bin/env python3
# tested-by: REQ-DATAMODEL-919  # tested-by: REQ-DATAMODEL-918  # tested-by: REQ-DATAMODEL-917  # tested-by: REQ-DATAMODEL-900  # tested-by: REQ-DATAMODEL-901  # tested-by: REQ-DATAMODEL-902  # tested-by: REQ-DATAMODEL-903  # tested-by: REQ-DATAMODEL-904  # tested-by: ARCH-DATAMODEL-036  # tested-by: REQ-DATAMODEL-905  # tested-by: REQ-DATAMODEL-906  # tested-by: REQ-DATAMODEL-907  # tested-by: REQ-DATAMODEL-908  # tested-by: REQ-DATAMODEL-909  # tested-by: REQ-DATAMODEL-910  # tested-by: REQ-DATAMODEL-911  # tested-by: REQ-DATAMODEL-912  # tested-by: REQ-DATAMODEL-913
"""Tests for the data-model module: DDL parser, table graph, end-to-end scene.

Run:  python -X utf8 -m unittest test_data_model -v   (from this scripts/ dir)
"""
import contextlib
import io
import json
import os
import random
import re
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "examples", "data_model")
sys.path.insert(0, HERE)

from excalidraw_engine import cli  # noqa: E402
from excalidraw_engine import explain  # noqa: E402
from excalidraw_engine.classify import classify_tables  # noqa: E402
from excalidraw_engine.data_model import (  # noqa: E402
    graph_from_tables, scene_from_dbt, scene_from_ddl, unresolved_fks)
from excalidraw_engine.dbt import read_dbt  # noqa: E402
from excalidraw_engine.ddl import Column, ForeignKey, Table, parse_ddl  # noqa: E402
from excalidraw_engine.mapping import mapping_markdown  # noqa: E402
from excalidraw_engine.miniyaml import parse_yaml  # noqa: E402
from excalidraw_engine.names import snake  # noqa: E402
from excalidraw_engine.review import looks_like_warehouse, review_tables  # noqa: E402
from excalidraw_engine import data_model, sides, stars  # noqa: E402
from excalidraw_engine.scene import Scene  # noqa: E402
from excalidraw_engine.roles import parse_roles  # noqa: E402


def _read(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as fh:
        return fh.read()


def _tables(sql):
    return {t.name: t for t in parse_ddl(sql)}


class TestParseDdl(unittest.TestCase):
    """REQ-DATAMODEL-900: DDL becomes tables, keys and foreign keys."""

    def test_demo_schema_has_six_tables_in_order(self):  # verifies: REQ-DATAMODEL-900#CASE-1
        names = [t.name for t in parse_ddl(_read("shop_demo.sql"))]
        self.assertEqual(names, ["dim_date", "dim_customer", "dim_category",
                                 "dim_product", "fact_order_line", "stg_payments"])

    def test_primary_keys_inline_and_table_level(self):  # verifies: REQ-DATAMODEL-900#CASE-1
        t = _tables(_read("shop_demo.sql"))
        self.assertEqual(t["dim_product"].primary_key, ["product_id"])
        t = _tables("CREATE TABLE a (x int, y int, PRIMARY KEY (x, y));")
        self.assertEqual(t["a"].primary_key, ["x", "y"])

    def test_inline_and_table_level_foreign_keys(self):  # verifies: REQ-DATAMODEL-900#CASE-2
        t = _tables(_read("shop_demo.sql"))
        fk = {f.ref_table: f for f in t["fact_order_line"].foreign_keys}
        self.assertEqual(sorted(fk), ["dim_customer", "dim_date", "dim_product"])
        self.assertEqual(fk["dim_product"].columns, ["product_id"])
        self.assertEqual(fk["dim_product"].ref_columns, ["product_id"])
        t = _tables("CREATE TABLE p (id int PRIMARY KEY);"
                    "CREATE TABLE c (p_id int, CONSTRAINT fk FOREIGN KEY (p_id) REFERENCES p (id));")
        self.assertEqual(t["c"].foreign_keys[0].ref_table, "p")

    def test_alter_table_adds_foreign_key(self):  # verifies: REQ-DATAMODEL-900#CASE-2
        t = _tables(_read("shop_clean.sql"))
        refs = sorted(f.ref_table for f in t["fact_payment"].foreign_keys)
        self.assertEqual(refs, ["dim_customer", "dim_date"])

    def test_column_types_and_nullability(self):  # verifies: REQ-DATAMODEL-900#CASE-1
        t = _tables("CREATE TABLE a (n numeric(10, 2) NOT NULL, "
                    "s character varying(20) DEFAULT 'x, y', k int PRIMARY KEY);")["a"]
        self.assertEqual([(c.name, c.type, c.nullable) for c in t.columns],
                         [("n", "numeric(10, 2)", False),
                          ("s", "character varying(20)", True),
                          ("k", "int", False)])

    def test_names_fold_quotes_comments_and_schema(self):  # verifies: REQ-DATAMODEL-900#CASE-3
        t = _tables('-- a comment; with a semicolon\n/* block ; */\n'
                    'CREATE TABLE IF NOT EXISTS public."Orders" (Id int PRIMARY KEY, '
                    '"Total" int); CREATE INDEX i ON public."Orders" (id);')
        self.assertEqual(list(t), ["Orders"])
        self.assertEqual([c.name for c in t["Orders"].columns], ["id", "Total"])

    def test_a_column_named_key_is_a_column_but_a_mysql_key_is_an_index(self):  # verifies: REQ-DATAMODEL-900#CASE-3
        t = _tables("CREATE TABLE a (key varchar(20) NOT NULL, n int, KEY idx_n (n), "
                    "UNIQUE KEY u (n), INDEX (n));")["a"]
        self.assertEqual([c.name for c in t.columns], ["key", "n"])
        self.assertEqual(t.columns[0].type, "varchar(20)")

    def test_a_key_with_an_index_name_or_no_constraint_name_is_read(self):  # verifies: REQ-DATAMODEL-900#CASE-7
        for key in ("CONSTRAINT f FOREIGN KEY ix (p_id)", "FOREIGN KEY `ix` (p_id)",
                    "CONSTRAINT FOREIGN KEY (p_id)", "FOREIGN KEY ix(p_id)"):
            t = _tables("CREATE TABLE p (id int, PRIMARY KEY USING BTREE (id));"
                        "CREATE TABLE c (p_id int, %s REFERENCES p (id));" % key)
            self.assertEqual(t["p"].primary_key, ["id"])
            self.assertEqual([c.name for c in t["c"].columns], ["p_id"], key)
            self.assertEqual([(f.columns, f.ref_table) for f in t["c"].foreign_keys],
                             [(["p_id"], "p")], key)

    def test_no_index_becomes_a_column(self):  # verifies: REQ-DATAMODEL-900#CASE-7
        for index in ("FULLTEXT KEY ft (n)", "FULLTEXT (n)", "SPATIAL INDEX `s` (n)",
                      "KEY ix USING BTREE (n)", "INDEX ((n + 1))", "PERIOD FOR SYSTEM_TIME (n, m)"):
            t = _tables("CREATE TABLE a (n int, %s);" % index)["a"]
            self.assertEqual([c.name for c in t.columns], ["n"], index)
        t = _tables("CREATE TABLE a (fulltext varchar(20), period int, `primary` int);")["a"]
        self.assertEqual([c.name for c in t.columns], ["fulltext", "period", "primary"])

    def test_a_key_in_an_unknown_form_is_refused(self):  # verifies: REQ-DATAMODEL-900#CASE-7
        for bad in ("CONSTRAINT k SOMETHING (n)", "PRIMARY KEY BY HASH OF (n)"):
            with self.assertRaisesRegex(ValueError, "table a: cannot read the column or key"):
                parse_ddl("CREATE TABLE a (n int, %s);" % bad)

    def test_a_keyword_inside_a_string_is_not_a_constraint(self):  # verifies: REQ-DATAMODEL-900#CASE-5
        t = _tables("CREATE TABLE users (id int PRIMARY KEY);"
                    "CREATE TABLE log (id int PRIMARY KEY, "
                    "msg text DEFAULT 'REFERENCES users(id)', "
                    "hint text DEFAULT 'PRIMARY KEY', "
                    "note varchar(9) COMMENT 'it''s NOT NULL', "
                    "kind enum('a', 'b') NOT NULL, "
                    "user_id int DEFAULT '0' REFERENCES users (id));")["log"]
        self.assertEqual([(f.columns, f.ref_table) for f in t.foreign_keys],
                         [(["user_id"], "users")])
        self.assertEqual(t.primary_key, ["id"])
        self.assertTrue(t.column("note").nullable)
        self.assertEqual((t.column("kind").type, t.column("kind").nullable),
                         ("enum('a', 'b')", False))

    def test_one_alter_table_adds_every_key_it_lists(self):  # verifies: REQ-DATAMODEL-900#CASE-6
        tables = "CREATE TABLE p (id int PRIMARY KEY); CREATE TABLE c (id int, a int, b int);"
        for second in ("ADD CONSTRAINT f", "CONSTRAINT f"):     # SQL Server writes ADD once
            t = _tables(tables + "ALTER TABLE c ADD PRIMARY KEY (id), %s FOREIGN KEY (a) "
                        "REFERENCES p (id), ADD FOREIGN KEY (b) REFERENCES p (id);" % second)["c"]
            self.assertEqual(t.primary_key, ["id"])
            self.assertEqual([f.columns for f in t.foreign_keys], [["a"], ["b"]], second)

    def test_an_alter_table_that_adds_nothing_is_ignored(self):  # verifies: REQ-DATAMODEL-900#CASE-6
        t = _tables("CREATE TABLE a (id int PRIMARY KEY); ALTER TABLE a DROP PRIMARY KEY;"
                    "ALTER TABLE a_id_seq OWNER TO me;")       # pg_dump names sequences here
        self.assertEqual(t["a"].primary_key, ["id"])

    def test_unreadable_create_table_names_the_statement(self):  # verifies: REQ-DATAMODEL-900#CASE-4
        with self.assertRaisesRegex(ValueError, "CREATE TABLE.*AS SELECT"):
            parse_ddl("CREATE TABLE t AS SELECT 1;")

    def test_script_errors_are_explicit(self):  # verifies: REQ-DATAMODEL-900#CASE-4
        for sql, msg in (("SELECT 1;", "no CREATE TABLE"),
                         ("CREATE TABLE a (x int); CREATE TABLE a (y int);", "twice"),
                         ("ALTER TABLE ghost ADD FOREIGN KEY (x) REFERENCES a (x);", "ghost")):
            with self.assertRaisesRegex(ValueError, msg):
                parse_ddl(sql)


class TestAlteredTables(unittest.TestCase):
    """REQ-DATAMODEL-917: added columns, SQL Server scripts, and no REFERENCES left unread."""

    TWO = "CREATE TABLE p (id int PRIMARY KEY); CREATE TABLE c (id int PRIMARY KEY);"

    def test_an_added_column_brings_its_key(self):  # verifies: REQ-DATAMODEL-917#CASE-1
        for added in ("ADD COLUMN p_id int REFERENCES p (id)", "ADD p_id int REFERENCES p (id)",
                      "ADD COLUMN IF NOT EXISTS p_id int REFERENCES p (id)",
                      "ADD (p_id int REFERENCES p (id))",
                      "ADD COLUMN p_id int AFTER id, ADD FOREIGN KEY (p_id) REFERENCES p (id)"):
            t = _tables(self.TWO + "ALTER TABLE c %s;" % added)["c"]
            self.assertEqual([(c.name, c.type) for c in t.columns],
                             [("id", "int"), ("p_id", "int")], added)
            self.assertEqual([(f.columns, f.ref_table) for f in t.foreign_keys],
                             [(["p_id"], "p")], added)

    def test_what_is_not_a_column_adds_none(self):  # verifies: REQ-DATAMODEL-917#CASE-1
        for added in ("ADD INDEX ix (id)", "ADD CONSTRAINT d DEFAULT (0) FOR id",
                      "ADD FULLTEXT INDEX ft (id)", "ADD CHECK (id > 0)",
                      "ADD COLUMN IF NOT EXISTS id int", "DROP COLUMN x, ADD UNIQUE (id)"):
            t = _tables(self.TWO + "ALTER TABLE c %s;" % added)["c"]
            self.assertEqual([c.name for c in t.columns], ["id"], added)

    def test_a_sql_server_script_is_read(self):  # verifies: REQ-DATAMODEL-917#CASE-2
        sql = ("USE [shop]\nGO\nSET ANSI_NULLS ON\nGO\n"
               "CREATE TABLE [dbo].[customer](\n\t[id] [int] IDENTITY(1,1) NOT NULL,\n"
               "\t[name] [nvarchar](40) NULL,\n CONSTRAINT [PK_c] PRIMARY KEY CLUSTERED \n(\n"
               "\t[id] ASC\n)WITH (PAD_INDEX = OFF) ON [PRIMARY]\n) ON [PRIMARY]\nGO\n"
               "CREATE TABLE [dbo].[sale]([id] [int] NOT NULL, [customer_id] [int] NOT NULL)\ngo\n"
               "ALTER TABLE [dbo].[sale] ADD  CONSTRAINT [DF]  DEFAULT ((0)) FOR [id]\nGO\n"
               "ALTER TABLE [dbo].[sale]  WITH %s ADD  CONSTRAINT [FK] FOREIGN KEY([customer_id])\n"
               "REFERENCES [dbo].[customer] ([id])\nGO\n"
               "ALTER TABLE [dbo].[sale] CHECK CONSTRAINT [FK]\nGO\n"
               "ALTER TABLE [dbo].[sale] ADD [note] [text], [seller_id] [int] "
               "REFERENCES [dbo].[customer] ([id])\nGO\n")
        for check in ("CHECK", "NOCHECK"):
            for newline in ("\n", "\r\n"):
                t = _tables((sql % check).replace("\n", newline))
                self.assertEqual(t["customer"].primary_key, ["id"])
                self.assertEqual([(c.name, c.type) for c in t["customer"].columns],
                                 [("id", "int"), ("name", "nvarchar(40)")])
                self.assertEqual([c.name for c in t["sale"].columns],
                                 ["id", "customer_id", "note", "seller_id"])
                self.assertEqual([(f.columns, f.ref_table, f.ref_columns)
                                  for f in t["sale"].foreign_keys],
                                 [(["customer_id"], "customer", ["id"]),
                                  (["seller_id"], "customer", ["id"])])

    def test_a_references_that_cannot_be_read_is_refused(self):  # verifies: REQ-DATAMODEL-917#CASE-3
        for bad in ("ALTER TABLE c CHANGE id p_id int REFERENCES p (id);",
                    "ALTER TABLE c ADD COLUMN a int, b int REFERENCES p (id);",
                    "CREATE TABLE d (x int REFERENCES p (id) REFERENCES p (id));"):
            with self.assertRaisesRegex(ValueError, "1 of the . REFERENCES.*cannot be read: "):
                parse_ddl(self.TWO + bad)

    def test_one_add_lists_several_columns(self):  # verifies: REQ-DATAMODEL-917#CASE-1
        t = _tables(self.TWO + "ALTER TABLE c ADD a int NOT NULL, p_id int REFERENCES p (id), "
                    "CONSTRAINT u UNIQUE (a), comment varchar(9);")["c"]
        self.assertEqual([(c.name, c.type) for c in t.columns],
                         [("id", "int"), ("a", "int"), ("p_id", "int"), ("comment", "varchar(9)")])
        self.assertEqual([f.columns for f in t.foreign_keys], [["p_id"]])
        # MySQL names an action or an option there instead, and neither is a column
        t = _tables(self.TWO + "ALTER TABLE c ADD a int, DROP b, RENAME TO d, ENGINE=InnoDB, "
                    "LOCK NONE, COMMENT 'x', ORDER BY a;")["c"]
        self.assertEqual([c.name for c in t.columns], ["id", "a"])

    def test_a_modified_column_brings_its_key(self):  # verifies: REQ-DATAMODEL-917#CASE-1
        for change in ("MODIFY COLUMN id bigint REFERENCES p (id)",
                       "MODIFY (id CONSTRAINT f REFERENCES p (id))"):
            t = _tables(self.TWO + "ALTER TABLE c %s;" % change)["c"]
            self.assertEqual([c.name for c in t.columns], ["id"])
            self.assertEqual([(f.columns, f.ref_table) for f in t.foreign_keys], [(["id"], "p")])
        # a table defined elsewhere is none of this script's business unless a key is lost
        self.assertEqual(len(_tables(self.TWO + "ALTER TABLE ghost MODIFY x int;")), 2)

    def test_statements_need_no_separator(self):  # verifies: REQ-DATAMODEL-917#CASE-4
        def shape(sql):
            return [(t.name, [(c.name, c.type, c.nullable) for c in t.columns], t.primary_key,
                     [(f.columns, f.ref_table, f.ref_columns) for f in t.foreign_keys])
                    for t in parse_ddl(sql)]
        for fixture in EXPECTED:
            sql = _read(fixture)
            self.assertEqual(shape(sql.replace(";", "")), shape(sql), fixture)
        sql = ("USE shop\nSET NOCOUNT ON\nIF OBJECT_ID('p') IS NULL\nBEGIN\n"
               "CREATE TABLE p (id int)\nEND\nIF NOT EXISTS (SELECT 1) CREATE TABLE c (id int)\n"
               "ALTER TABLE c ADD p_id int REFERENCES p (id)\nSELECT a, b FROM p\n")
        self.assertEqual(shape(sql), [
            ("p", [("id", "int", True)], [], []),
            ("c", [("id", "int", True), ("p_id", "int", True)], [], [(["p_id"], "p", ["id"])])])

    def test_a_do_block_is_read_and_a_routine_is_not(self):  # verifies: REQ-DATAMODEL-917#CASE-4
        t = _tables(self.TWO + 'DO $$ BEGIN\n ALTER TABLE "c" ADD CONSTRAINT "f" FOREIGN KEY '
                    '("id") REFERENCES "public"."p"("id");\nEXCEPTION\n WHEN duplicate_object '
                    'THEN null;\nEND $$;')
        self.assertEqual([f.ref_table for f in t["c"].foreign_keys], ["p"])
        for routine in ("FUNCTION f() RETURNS void AS $$", "OR ALTER PROCEDURE f AS",
                        "TRIGGER f AFTER INSERT ON p AS"):
            self.assertEqual(sorted(_tables(self.TWO + "CREATE %s BEGIN\nCREATE TABLE tmp (id int)"
                                            "\nEND" % routine)), ["c", "p"])

    def test_the_word_references_elsewhere_is_no_alarm(self):  # verifies: REQ-DATAMODEL-917#CASE-3
        t = _tables(self.TWO + "GRANT REFERENCES ON p TO me; -- REFERENCES p\n"
                    'ALTER TABLE c ADD COLUMN "references" text DEFAULT \'REFERENCES\';')["c"]
        self.assertEqual([c.name for c in t.columns], ["id", "references"])
        self.assertEqual(t.foreign_keys, [])


# the test set: every table of the three fixtures with the role a modeller expects
EXPECTED = {
    "shop_demo.sql": {
        "fact_order_line": "fact", "dim_customer": "dimension", "dim_product": "dimension",
        "dim_date": "dimension", "dim_category": "dimension", "stg_payments": "unknown"},
    "shop_clean.sql": {
        "fact_order_line": "fact", "fact_payment": "fact", "dim_customer": "dimension",
        "dim_product": "dimension", "dim_date": "dimension"},
    "order_process.sql": {
        "calendar": "dimension", "customer": "dimension", "department": "dimension",
        "product_category": "dimension", "product": "dimension", "warehouse": "dimension",
        "promotion": "dimension", "segment": "dimension", "order_line": "fact",
        "order_fulfilment": "fact", "inventory_snapshot": "fact",
        "customer_segment": "bridge", "promotion_coverage": "fact"},
    "shop_noprefix.sql": {
        "sales": "fact", "customers": "dimension", "products": "dimension",
        "calendar": "dimension", "promotions": "dimension", "product_promotion": "bridge"},
}


class TestClassify(unittest.TestCase):
    """REQ-DATAMODEL-902: each table gets a role, a confidence and a written reason."""

    def test_at_least_90_percent_of_the_test_set_is_classified_correctly(self):  # verifies: REQ-DATAMODEL-902#CASE-1
        right = total = 0
        for fixture, expected in EXPECTED.items():
            got = classify_tables(parse_ddl(_read(fixture)))
            self.assertEqual(sorted(got), sorted(expected), fixture)
            for name, role in expected.items():
                total += 1
                right += got[name].role == role
        self.assertGreaterEqual(right / float(total), 0.9, "%d of %d" % (right, total))

    def test_structure_alone_classifies_a_schema_with_no_prefixes(self):  # verifies: REQ-DATAMODEL-902#CASE-2
        got = classify_tables(parse_ddl(_read("shop_noprefix.sql")))
        self.assertEqual(got["sales"].role, "fact")
        self.assertEqual(got["customers"].role, "dimension")
        self.assertNotIn("name prefix", got["sales"].reason)

    def test_every_classification_carries_a_reason_and_a_confidence(self):  # verifies: REQ-DATAMODEL-902#CASE-3
        for fixture in EXPECTED:
            for name, c in classify_tables(parse_ddl(_read(fixture))).items():
                self.assertTrue(c.reason.strip(), name)
                self.assertTrue(0.0 <= c.confidence <= 1.0, name)

    def test_a_table_with_no_evidence_is_unknown_with_zero_confidence(self):  # verifies: REQ-DATAMODEL-902#CASE-4
        c = classify_tables(parse_ddl("CREATE TABLE notes (id int PRIMARY KEY, body text);"))["notes"]
        self.assertEqual((c.role, c.confidence), ("unknown", 0.0))
        self.assertIn("not enough evidence", c.reason)

    def test_staging_prefix_is_unknown_whatever_its_shape(self):  # verifies: REQ-DATAMODEL-902#CASE-4
        sql = ("CREATE TABLE a (k int PRIMARY KEY); CREATE TABLE b (k int PRIMARY KEY);"
               "CREATE TABLE stg_x (a int REFERENCES a (k), b int REFERENCES b (k), amount numeric);")
        c = classify_tables(parse_ddl(sql))["stg_x"]
        self.assertEqual(c.role, "unknown")
        self.assertIn("staging", c.reason)

    def test_a_tie_between_two_roles_is_unknown_with_zero_confidence(self):  # verifies: REQ-DATAMODEL-902#CASE-4
        # `rates` is referenced by another table (dimension +2, no keys out +1) and holds
        # three numbers (fact +3): fact 3, dimension 3
        sql = ("CREATE TABLE rates (rate_key serial PRIMARY KEY, buy numeric, sell numeric, "
               "mid numeric);"
               "CREATE TABLE trades (trade_key serial PRIMARY KEY, "
               "rate_key int REFERENCES rates (rate_key));")
        got = classify_tables(parse_ddl(sql))["rates"]
        self.assertEqual((got.role, got.confidence), ("unknown", 0.0))
        self.assertIn("fact and dimension tie", got.reason)

    @staticmethod
    def _orders_table(types):
        """A dbt-style `orders` that points at `customers`; `types` maps column -> type."""
        orders = Table("orders")
        orders.columns = [Column(n, types.get(n, "")) for n in
                          ("order_id", "customer_id", "status", "amount", "coupon_amount")]
        orders.primary_key = ["order_id"]
        orders.foreign_keys = [ForeignKey(["customer_id"], "customers", ["customer_id"])]
        customers = Table("customers")
        customers.columns = [Column("customer_id", "")]
        customers.primary_key = ["customer_id"]
        return [customers, orders]

    def test_an_untyped_table_is_judged_from_its_column_names_and_says_so(self):  # verifies: REQ-DATAMODEL-902#CASE-7
        got = classify_tables(self._orders_table({}))["orders"]
        self.assertEqual(got.role, "fact")
        self.assertIn("amount, coupon_amount (guessed from the names", got.reason)

    def test_a_declared_type_is_never_overridden_by_a_name(self):  # verifies: REQ-DATAMODEL-902#CASE-7
        typed = {"status": "varchar", "amount": "text", "coupon_amount": "text"}
        got = classify_tables(self._orders_table(typed))["orders"]
        self.assertNotIn("guessed", got.reason)
        self.assertNotEqual(got.role, "fact")

    def test_keys_only_joining_three_tables_is_a_factless_fact_and_two_is_a_bridge(self):  # verifies: REQ-DATAMODEL-902#CASE-1
        dims = "".join("CREATE TABLE d%d (k int PRIMARY KEY, name varchar(10));" % i for i in (1, 2, 3))
        two = classify_tables(parse_ddl(dims + "CREATE TABLE link (a int REFERENCES d1 (k), "
                                        "b int REFERENCES d2 (k), PRIMARY KEY (a, b));"))
        three = classify_tables(parse_ddl(dims + "CREATE TABLE cover (a int REFERENCES d1 (k), "
                                          "b int REFERENCES d2 (k), c int REFERENCES d3 (k), "
                                          "PRIMARY KEY (a, b, c));"))
        self.assertEqual(two["link"].role, "bridge")
        self.assertEqual(three["cover"].role, "fact")
        self.assertIn("factless fact", three["cover"].reason)

    _TWO_KEYS = ("CREATE TABLE student (student_id int PRIMARY KEY, student_name varchar(40));"
                 "CREATE TABLE course (course_id int PRIMARY KEY, title varchar(40));"
                 "CREATE TABLE calendar (date_key int PRIMARY KEY, full_date date);")

    def _joining_two(self, name, other="course (course_id)", column="course_id"):
        sql = self._TWO_KEYS + ("CREATE TABLE %s (student_id int REFERENCES student (student_id), "
                                "%s int REFERENCES %s);" % (name, column, other))
        return classify_tables(parse_ddl(sql))[name]

    def test_a_keys_only_table_joining_two_stays_a_close_call_without_a_hint(self):  # verifies: REQ-DATAMODEL-916#CASE-1
        c = self._joining_two("student_course")
        self.assertEqual(c.role, "bridge")
        self.assertLess(c.confidence, 0.2)

    def test_an_events_name_or_a_date_table_makes_it_a_factless_fact(self):  # verifies: REQ-DATAMODEL-916#CASE-2  # verifies: REQ-DATAMODEL-916#CASE-3
        named = self._joining_two("course_enrollment")
        self.assertEqual(named.role, "fact")
        self.assertIn("name says an event (enrollment)", named.reason)
        dated = self._joining_two("daily_login", "calendar (date_key)", "date_key")
        self.assertEqual(dated.role, "fact")
        self.assertIn("calendar, a date table", dated.reason)

    def test_a_links_name_makes_it_a_bridge_with_more_confidence(self):  # verifies: REQ-DATAMODEL-916#CASE-4
        plain, named = self._joining_two("student_course"), self._joining_two("student_course_map")
        self.assertEqual(named.role, "bridge")
        self.assertIn("name says a link (map)", named.reason)
        self.assertGreater(named.confidence, plain.confidence)

    def test_node_is_coloured_by_role_and_legend_lists_only_roles_in_use(self):  # verifies: REQ-DATAMODEL-902#CASE-5
        spec = graph_from_tables(parse_ddl(_read("shop_clean.sql")))
        keys = {explain.role_key("fact"), explain.role_key("dimension")}
        self.assertEqual({n["fill"] for n in spec["nodes"]}, keys)
        self.assertEqual(set(spec["roles"]), keys)
        self.assertIn("fact", spec["nodes"][3]["label"])


def _review(sql):
    """[(table, rule)] the review finds in a DDL script."""
    tables = parse_ddl(sql)
    return [(i.table, i.rule) for i in review_tables(tables, classify_tables(tables))]


_DIM = "CREATE TABLE dim_a (a_key serial PRIMARY KEY, name varchar(20));"
_DIMS = _DIM + "CREATE TABLE dim_b (b_key serial PRIMARY KEY, label varchar(20));"
_FACT_FKS = "d1 int REFERENCES dim_a (a_key), d2 int REFERENCES dim_b (b_key), amount numeric"
# a keyed fact over dim_a twice: enough structure to be a fact, so only dim_a is under test
_FACT_ON_A = ("CREATE TABLE fact_s (s_key serial PRIMARY KEY, d1 int REFERENCES dim_a, "
              "d2 int REFERENCES dim_a, amount numeric);")


_FACT_ON_P = ("CREATE TABLE fact_s (s_key serial PRIMARY KEY, d1 int REFERENCES dim_p, "
              "d2 int REFERENCES dim_p, amount numeric);")


class TestReview(unittest.TestCase):
    """REQ-DATAMODEL-903: each rule fires on its problem and stays silent without it."""

    def test_the_order_process_gets_exactly_its_three_findings(self):  # verifies: REQ-DATAMODEL-903#CASE-1  # verifies: REQ-DATAMODEL-903#CASE-2
        # modelled by hand from a business description before the tool was run on it
        self.assertEqual(sorted(_review(_read("order_process.sql"))),
                         [("department", "snowflake"), ("product_category", "snowflake"),
                          ("warehouse", "surrogate-key")])

    def test_scd2_ignores_key_columns_and_the_entitys_own_label(self):  # verifies: REQ-DATAMODEL-903#CASE-5
        # department_key is a key, and department_name is the department's own name: neither
        # is an attribute that changes, though both contain a word the rule listens for
        sql = ("CREATE TABLE department (department_key serial PRIMARY KEY, "
               "department_name varchar(40));"
               "CREATE TABLE dim_p (p_key serial PRIMARY KEY, name varchar(20), "
               "department_key int REFERENCES department (department_key));") + _FACT_ON_P
        self.assertNotIn("scd2", [rule for _, rule in _review(sql)])

    def test_scd2_needs_two_places_but_only_one_strong_name(self):  # verifies: REQ-DATAMODEL-903#CASE-5
        def fires(cols):
            sql = ("CREATE TABLE dim_a (a_key serial PRIMARY KEY, %s);" % cols) + _FACT_ON_A
            return ("dim_a", "scd2") in _review(sql)
        self.assertFalse(fires("country varchar(20)"))              # a warehouse does not move
        self.assertTrue(fires("city varchar(20), country varchar(20)"))
        self.assertTrue(fires("email varchar(40)"))

    def test_every_planted_problem_is_found(self):  # verifies: REQ-DATAMODEL-903#CASE-1
        self.assertEqual(sorted(_review(_read("shop_demo.sql"))),
                         [("dim_category", "snowflake"), ("dim_customer", "scd2"),
                          ("dim_product", "surrogate-key"), ("stg_payments", "orphan-fk")])

    def test_clean_schema_raises_no_alarm(self):  # verifies: REQ-DATAMODEL-903#CASE-2
        self.assertEqual(_review(_read("shop_clean.sql")), [])

    def test_grain_fires_on_a_fact_without_primary_key(self):  # verifies: REQ-DATAMODEL-903#CASE-3
        self.assertEqual(_review(_DIMS + "CREATE TABLE fact_s (%s);" % _FACT_FKS),
                         [("fact_s", "grain")])

    def test_grain_is_silent_when_the_fact_has_a_key(self):  # verifies: REQ-DATAMODEL-903#CASE-3
        sql = _DIMS + "CREATE TABLE fact_s (s_key serial PRIMARY KEY, %s);" % _FACT_FKS
        self.assertEqual(_review(sql), [])

    def test_surrogate_key_fires_on_source_id_composite_and_missing_key(self):  # verifies: REQ-DATAMODEL-903#CASE-4
        for ddl in ("CREATE TABLE dim_a (a_id int PRIMARY KEY, name varchar(20));",
                    "CREATE TABLE dim_a (x int, y int, name varchar(20), PRIMARY KEY (x, y));",
                    "CREATE TABLE dim_a (x int, name varchar(20));"):
            self.assertIn(("dim_a", "surrogate-key"), _review(ddl + _FACT_ON_A), ddl)

    def test_surrogate_key_is_silent_for_key_and_sk_columns(self):  # verifies: REQ-DATAMODEL-903#CASE-4
        for col in ("a_key", "a_sk", "key"):
            ddl = "CREATE TABLE dim_a (%s serial PRIMARY KEY, name varchar(20));" % col
            self.assertEqual(_review(ddl + _FACT_ON_A), [], col)

    def test_scd2_fires_on_changing_attributes_without_history_columns(self):  # verifies: REQ-DATAMODEL-903#CASE-5
        ddl = "CREATE TABLE dim_a (a_key serial PRIMARY KEY, address varchar(20));"
        self.assertIn(("dim_a", "scd2"), _review(ddl + _FACT_ON_A))

    def test_scd2_fires_on_half_a_history(self):  # verifies: REQ-DATAMODEL-903#CASE-5
        ddl = "CREATE TABLE dim_a (a_key serial PRIMARY KEY, name varchar(20), valid_from date);"
        self.assertIn(("dim_a", "scd2"), _review(ddl + _FACT_ON_A))

    def test_scd2_is_silent_with_history_or_stable_attributes(self):  # verifies: REQ-DATAMODEL-903#CASE-5
        for cols in ("city varchar(20), valid_from date, valid_to date", "name varchar(20)"):
            ddl = "CREATE TABLE dim_a (a_key serial PRIMARY KEY, %s);" % cols
            self.assertEqual(_review(ddl + _FACT_ON_A), [], cols)

    def test_orphan_fk_fires_on_missing_table_and_missing_column(self):  # verifies: REQ-DATAMODEL-903#CASE-6
        self.assertEqual(_review("CREATE TABLE t (x int REFERENCES ghost (id));"),
                         [("t", "orphan-fk")])
        sql = _DIM + "CREATE TABLE t (x int REFERENCES dim_a (nope));"
        self.assertIn(("t", "orphan-fk"), _review(sql))

    def test_orphan_fk_is_silent_when_the_target_exists(self):  # verifies: REQ-DATAMODEL-903#CASE-6
        self.assertNotIn("orphan-fk", [r for _, r in _review(_read("shop_clean.sql"))])

    def test_snowflake_fires_on_a_sub_dimension(self):  # verifies: REQ-DATAMODEL-903#CASE-7
        sql = ("CREATE TABLE dim_c (c_key serial PRIMARY KEY, c_name varchar(20));"
               "CREATE TABLE dim_a (a_key serial PRIMARY KEY, name varchar(20), "
               "c_key int REFERENCES dim_c (c_key));"
               "CREATE TABLE dim_b (b_key serial PRIMARY KEY, label varchar(20));"
               "CREATE TABLE fact_s (s_key serial PRIMARY KEY, d1 int REFERENCES dim_a, "
               "d2 int REFERENCES dim_b, amount numeric);")
        self.assertEqual(_review(sql), [("dim_c", "snowflake")])

    def test_snowflake_deep_chain_is_called_deep(self):  # verifies: REQ-DATAMODEL-903#CASE-7
        sql = ("CREATE TABLE dim_e (e_key serial PRIMARY KEY, e_name varchar(20));"
               "CREATE TABLE dim_c (c_key serial PRIMARY KEY, c_name varchar(20), "
               "e_key int REFERENCES dim_e (e_key));"
               "CREATE TABLE dim_a (a_key serial PRIMARY KEY, name varchar(20), "
               "c_key int REFERENCES dim_c (c_key));"
               "CREATE TABLE dim_b (b_key serial PRIMARY KEY, label varchar(20));"
               "CREATE TABLE fact_s (s_key serial PRIMARY KEY, d1 int REFERENCES dim_a, "
               "d2 int REFERENCES dim_b, amount numeric);")
        tables = parse_ddl(sql)
        issues = {i.table: i.message for i in review_tables(tables, classify_tables(tables))}
        self.assertIn("deep snowflake", issues["dim_e"])
        self.assertNotIn("deep", issues["dim_c"])

    def test_snowflake_is_silent_for_a_dimension_two_dimensions_share(self):  # verifies: REQ-DATAMODEL-903#CASE-7
        sql = ("CREATE TABLE dim_c (c_key serial PRIMARY KEY, c_name varchar(20));"
               "CREATE TABLE dim_a (a_key serial PRIMARY KEY, name varchar(20), "
               "c_key int REFERENCES dim_c (c_key));"
               "CREATE TABLE dim_b (b_key serial PRIMARY KEY, label varchar(20), "
               "c_key int REFERENCES dim_c (c_key));"
               "CREATE TABLE fact_s (s_key serial PRIMARY KEY, d1 int REFERENCES dim_a, "
               "d2 int REFERENCES dim_b, amount numeric);")
        self.assertEqual(_review(sql), [])

    def test_every_issue_has_a_written_reason(self):  # verifies: REQ-DATAMODEL-904#CASE-1
        tables = parse_ddl(_read("shop_demo.sql"))
        for issue in review_tables(tables, classify_tables(tables)):
            self.assertGreater(len(issue.message.split()), 4, issue.rule)

    def test_each_issue_is_named_in_its_box_and_explained(self):  # verifies: REQ-DATAMODEL-904#CASE-2
        tables = parse_ddl(_read("shop_demo.sql"))
        spec, issues = graph_from_tables(tables), review_tables(tables, classify_tables(tables))
        self.assertEqual(len(issues), 4)
        labels = {n["id"]: n["label"].split("\n")[-1] for n in spec["nodes"]}
        for issue in issues:
            self.assertTrue(labels[issue.table].startswith("review: "), issue)
            self.assertIn(issue.rule, labels[issue.table])
            self.assertIn(["Review of " + issue.table, "%s: %s" % (issue.rule, issue.message)],
                          spec["glossary"])
        self.assertIn('"review:"', spec["subtitle"])

    def test_a_rule_broken_twice_is_named_once(self):  # verifies: REQ-DATAMODEL-904#CASE-2
        self.assertEqual(explain.review_line(["scd2", "fk-type", "scd2"]), "review: scd2, fk-type")

    def test_the_review_line_stands_before_the_columns(self):  # verifies: REQ-DATAMODEL-904#CASE-2
        spec = graph_from_tables(parse_ddl(_read("shop_demo.sql")), columns=True)
        for node in spec["nodes"]:
            starts = [line.split(":")[0].split(" ")[0] for line in node["label"].split("\n")]
            if "review" in starts:
                self.assertEqual(starts.index("review"), 2, node["label"])

    def test_clean_schema_has_no_review_line(self):  # verifies: REQ-DATAMODEL-904#CASE-3
        spec = graph_from_tables(parse_ddl(_read("shop_clean.sql")))
        self.assertFalse(any("review:" in n["label"] for n in spec["nodes"]))
        self.assertFalse(any(row[0].startswith("Review of ") for row in spec["glossary"]))
        self.assertNotIn("review:", spec["subtitle"])


class TestMoreReviewRules(unittest.TestCase):
    """REQ-DATAMODEL-915: five more rules, each on evidence it can quote."""

    def _hits(self, sql, rule):
        return sorted({table for table, found in _review(sql) if found == rule})

    def _typed(self, key_type, fk_type):
        return ("CREATE TABLE dim_a (a_key %s PRIMARY KEY, name varchar(20));"
                "CREATE TABLE fact_s (s_key serial PRIMARY KEY, d1 %s REFERENCES dim_a (a_key), "
                "d2 %s REFERENCES dim_a (a_key), amount numeric);" % (key_type, fk_type, fk_type))

    def test_fk_type_fires_when_a_key_and_its_target_differ(self):  # verifies: REQ-DATAMODEL-915#CASE-1
        self.assertEqual(self._hits(self._typed("bigint", "int"), "fk-type"), ["fact_s"])
        self.assertEqual(self._hits(self._typed("int", "varchar(10)"), "fk-type"), ["fact_s"])

    def test_fk_type_is_silent_for_aliases_lengths_and_undeclared_types(self):  # verifies: REQ-DATAMODEL-915#CASE-1
        for key, fk in (("serial", "int"), ("int", "integer"), ("varchar(40)", "varchar(10)"),
                        ("bigserial", "bigint"), ("numeric(10,2)", "decimal")):
            self.assertEqual(self._hits(self._typed(key, fk), "fk-type"), [], (key, fk))
        untyped = ("CREATE TABLE dim_a (a_key PRIMARY KEY, name varchar(20));"
                   "CREATE TABLE fact_s (s_key serial PRIMARY KEY, d1 int REFERENCES dim_a (a_key), "
                   "d2 int REFERENCES dim_a (a_key), amount numeric);")
        self.assertEqual(self._hits(untyped, "fk-type"), [])

    def test_fk_type_knows_a_type_by_its_long_name(self):  # verifies: REQ-DATAMODEL-915#CASE-1
        for key, fk in (("timestamptz", "timestamp(3) with time zone"),
                        ("timestamp", "timestamp without time zone"),
                        ("timetz", "time with time zone"), ("time", "time without time zone"),
                        ("float8", "double precision"), ("float4", "real"),
                        ("varchar(5)", "char varying(9)")):
            self.assertEqual(self._hits(self._typed(key, fk), "fk-type"), [], (key, fk))
        for key, fk in (("timestamp", "timestamp with time zone"), ("real", "double precision")):
            self.assertEqual(self._hits(self._typed(key, fk), "fk-type"), ["fact_s"], (key, fk))

    def test_a_dimension_holding_only_its_key_is_degenerate(self):  # verifies: REQ-DATAMODEL-915#CASE-2
        bare = "CREATE TABLE dim_a (a_key serial PRIMARY KEY);"
        self.assertEqual(self._hits(bare + _FACT_ON_A, "degenerate-dimension"), ["dim_a"])
        self.assertEqual(self._hits(_DIM + _FACT_ON_A, "degenerate-dimension"), [])

    def test_a_dimension_holding_only_flags_is_a_junk_dimension(self):  # verifies: REQ-DATAMODEL-915#CASE-3
        def dim(cols):
            return "CREATE TABLE dim_a (a_key serial PRIMARY KEY, %s);" % cols
        self.assertEqual(self._hits(dim("is_gift boolean, rush_flag int") + _FACT_ON_A,
                                    "junk-dimension"), ["dim_a"])
        self.assertEqual(self._hits(dim("is_gift boolean, name varchar(20)") + _FACT_ON_A,
                                    "junk-dimension"), [])
        self.assertEqual(self._hits(dim("is_gift boolean") + _FACT_ON_A, "junk-dimension"), [])

    def test_facts_sharing_no_dimension_are_flagged_and_sharing_one_is_not(self):  # verifies: REQ-DATAMODEL-915#CASE-4
        dims = ("CREATE TABLE dim_a (a_key serial PRIMARY KEY, name varchar(20));"
                "CREATE TABLE dim_b (b_key serial PRIMARY KEY, name varchar(20));"
                "CREATE TABLE dim_c (c_key serial PRIMARY KEY, name varchar(20));"
                "CREATE TABLE dim_d (d_key serial PRIMARY KEY, name varchar(20));")

        def fact(name, x, y):
            return ("CREATE TABLE %s (k serial PRIMARY KEY, x int REFERENCES dim_%s, "
                    "y int REFERENCES dim_%s, amount numeric);" % (name, x, y))
        apart = dims + fact("fact_one", "a", "b") + fact("fact_two", "c", "d")
        self.assertEqual(self._hits(apart, "conformed-dimension"), ["fact_one", "fact_two"])
        shared = dims + fact("fact_one", "a", "b") + fact("fact_two", "b", "d")
        self.assertEqual(self._hits(shared, "conformed-dimension"), [])
        self.assertEqual(self._hits(dims + fact("fact_one", "a", "b"), "conformed-dimension"), [])

    def test_several_keys_in_one_column_is_a_many_to_many_without_a_bridge(self):  # verifies: REQ-DATAMODEL-915#CASE-5
        def table(cols):
            return "CREATE TABLE post (post_key serial PRIMARY KEY, %s);" % cols
        for cols in ("tag_ids text", "tag_keys varchar(200)", "tag_id int[]"):
            self.assertEqual(self._hits(table(cols), "many-to-many"), ["post"], cols)
        for cols in ("tags text[]", "author_id int", "title varchar(20)"):
            self.assertEqual(self._hits(table(cols), "many-to-many"), [], cols)

    def test_the_shipped_examples_raise_none_of_the_five(self):  # verifies: REQ-DATAMODEL-915#CASE-6
        new = {"fk-type", "degenerate-dimension", "junk-dimension", "conformed-dimension",
               "many-to-many"}
        for fixture in ("shop_demo.sql", "shop_clean.sql", "shop_noprefix.sql", "order_process.sql"):
            self.assertEqual({r for _, r in _review(_read(fixture))} & new, set(), fixture)
        tables, _ = read_dbt(os.path.join(DATA, "dbt_shop"))
        found = {i.rule for i in review_tables(tables, classify_tables(tables))}
        self.assertEqual(found & new, set())

    def test_each_new_rule_is_defined_in_the_glossary(self):  # verifies: REQ-DATAMODEL-915#CASE-7
        for rule in ("fk-type", "degenerate-dimension", "junk-dimension", "conformed-dimension",
                     "many-to-many"):
            self.assertIn(rule, explain._RULE_TERM)
            self.assertTrue(explain._RULE_TERM[rule][1].strip())


class TestNames(unittest.TestCase):
    """REQ-DATAMODEL-920: a name means the same in CamelCase and in snake_case."""

    # the same star three times: only the spelling of its names differs
    SNAKE = (
        "CREATE TABLE dim_product (product_key int PRIMARY KEY, product_name varchar(40),"
        " status varchar(9), start_date date, end_date date);"
        "CREATE TABLE dim_geography (geography_key int PRIMARY KEY, city varchar(30),"
        " region varchar(30), ip_address_locator varchar(15));"
        "CREATE TABLE dim_department (department_key int PRIMARY KEY, department_name varchar(40));"
        "CREATE TABLE fact_sales (sales_order_number varchar(20) PRIMARY KEY,"
        " product_key int REFERENCES dim_product (product_key),"
        " geography_key int REFERENCES dim_geography (geography_key),"
        " department_key int REFERENCES dim_department (department_key),"
        " tracking_number varchar(25), sales_amount numeric);")

    @staticmethod
    def _camel(quote):
        def name(m):
            return quote % "".join(w.capitalize() for w in m.group().split("_"))
        return re.sub(r"\b[a-z]+(?:_[a-z]+)+\b", name, TestNames.SNAKE)

    def test_a_name_is_split_into_words(self):  # verifies: REQ-DATAMODEL-920#CASE-1
        for name, words in (("CustomerKey", "customer_key"), ("customer_key", "customer_key"),
                            ("CUSTOMER_KEY", "customer_key"), ("IPAddress", "ip_address"),
                            ("OrderID", "order_id"), ("AddressLine1", "address_line1")):
            self.assertEqual(snake(name), words)

    def test_camel_case_gets_the_same_roles(self):  # verifies: REQ-DATAMODEL-920#CASE-2
        want = [(c.role, c.confidence) for c in classify_tables(parse_ddl(self.SNAKE)).values()]
        self.assertEqual([role for role, _ in want], ["dimension"] * 3 + ["fact"])
        for quote in ("[%s]", '"%s"', "%s"):
            got = classify_tables(parse_ddl(self._camel(quote)))
            self.assertEqual([(c.role, c.confidence) for c in got.values()], want, quote)

    def test_camel_case_raises_no_alarm_of_its_own(self):  # verifies: REQ-DATAMODEL-920#CASE-3
        for sql in (self.SNAKE, self._camel("[%s]"), self._camel("%s")):
            self.assertEqual(_review(sql), [])

    def test_a_real_problem_is_found_in_camel_case(self):  # verifies: REQ-DATAMODEL-920#CASE-4
        sql = self._camel("[%s]")
        self.assertIn(("DimProduct", "scd2"), _review(sql.replace(", [EndDate] date", "")))
        self.assertIn(("DimProduct", "surrogate-key"), _review(sql.replace("ProductKey", "ProductId")))

    def test_the_diagram_keeps_the_scripts_own_names(self):  # verifies: REQ-DATAMODEL-920#CASE-5
        self.assertEqual([t.name for t in parse_ddl("CREATE TABLE [DimX] (a int);"
                                                    "CREATE TABLE DimY (a int);")], ["DimX", "dimy"])


class TestWarehouseEvidence(unittest.TestCase):
    """REQ-DATAMODEL-922: warehouse advice is given to a warehouse only."""

    # an application database: customer_id is the right key here, and an address is just current
    APP = ("CREATE TABLE country (country_id int PRIMARY KEY, name varchar(40));"
           "CREATE TABLE customer (customer_id int PRIMARY KEY, name varchar(40), email varchar(80),"
           " country_id int REFERENCES country (country_id));"
           "CREATE TABLE orders (order_id int PRIMARY KEY, ref varchar(9), note varchar(80),"
           " customer_id int REFERENCES customer (customer_id));"
           "CREATE TABLE order_line (order_id int REFERENCES orders (order_id),"
           " customer_id int REFERENCES customer (customer_id), quantity int, price numeric);")
    GATED = {"surrogate-key", "snowflake", "scd2", "conformed-dimension"}

    @staticmethod
    def _found(sql, overrides=None):
        tables = parse_ddl(sql)
        roles = classify_tables(tables, overrides)
        return (looks_like_warehouse(tables, roles),
                {i.rule for i in review_tables(tables, roles)},
                {i.rule for i in review_tables(tables, roles, True)})

    def test_the_example_schemas_are_warehouses(self):  # verifies: REQ-DATAMODEL-922#CASE-1
        for fixture in ("shop_demo.sql", "shop_clean.sql", "shop_noprefix.sql", "order_process.sql"):
            self.assertTrue(self._found(_read(fixture))[0], fixture)

    def test_an_application_database_gets_no_warehouse_advice(self):  # verifies: REQ-DATAMODEL-922#CASE-2
        warehouse, found, forced = self._found(self.APP)
        self.assertFalse(warehouse)
        self.assertTrue({"surrogate-key", "snowflake", "scd2"} <= forced, forced)
        self.assertEqual(found, forced - self.GATED)
        self.assertIn("grain", found)               # a table without a key is weak anywhere

    def test_each_sign_is_enough_alone(self):  # verifies: REQ-DATAMODEL-922#CASE-3
        def with_table(ddl, key):
            return self.APP + ddl + "CREATE TABLE visit (visit_id int PRIMARY KEY, k int REFERENCES %s);" % key
        calendar = "CREATE TABLE calendar (id int PRIMARY KEY, %s);"
        for sql in (self.APP + "CREATE TABLE DimStore (id int, name varchar(9));",
                    with_table("CREATE TABLE store (store_key int PRIMARY KEY);", "store"),
                    with_table(calendar % "fiscal_year int", "calendar")):
            self.assertTrue(self._found(sql)[0], sql)
        for sql in (self.APP + "CREATE TABLE token (api_key varchar(40) PRIMARY KEY);",
                    with_table(calendar % "owner varchar(40)", "calendar"),      # a calendar app
                    self.APP + calendar % "fiscal_year int"):                    # nothing uses it
            self.assertFalse(self._found(sql)[0], sql)

    def test_a_roles_file_turns_the_rules_on(self):  # verifies: REQ-DATAMODEL-922#CASE-4
        warehouse, found, forced = self._found(self.APP, {"customer": "dimension"})
        self.assertTrue(warehouse)
        self.assertEqual(found, forced)
        self.assertFalse(self._found(self.APP, {"customer": "unknown"})[0])

    def test_the_diagram_says_the_rules_were_skipped(self):  # verifies: REQ-DATAMODEL-922#CASE-5
        def subtitle(sql, **more):
            return graph_from_tables(parse_ddl(sql), **more)["subtitle"]
        self.assertTrue(subtitle(self.APP).endswith("\n" + explain.SKIPPED_RULES))
        self.assertNotIn(explain.SKIPPED_RULES, subtitle(self.APP, overrides={"customer": "dimension"}))
        self.assertNotIn(explain.SKIPPED_RULES, subtitle(_read("shop_clean.sql")))
        for rule in self.GATED:
            self.assertIn(rule, explain.SKIPPED_RULES)
        with tempfile.TemporaryDirectory() as d:        # two lines of subtitle clear the drawing
            path = os.path.join(d, "app.sql")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.APP)
            for made in scene_from_ddl(path, d):
                self.assertTrue(os.path.isfile(made))

    def test_a_dbt_project_is_a_warehouse(self):  # verifies: REQ-DATAMODEL-922#CASE-6
        with tempfile.TemporaryDirectory() as d:
            with open(scene_from_dbt(DBT, d)[0], encoding="utf-8") as fh:
                texts = [e.get("text", "") for e in json.load(fh)["elements"]]
        self.assertFalse([t for t in texts if explain.SKIPPED_RULES in t])
        self.assertTrue([t for t in texts if t.startswith("Review of ") and "surrogate-key:" in t])


class TestPartitions(unittest.TestCase):
    """REQ-DATAMODEL-921: the partitions of a table are drawn as that one table."""

    BASE = ("CREATE TABLE customer (customer_id int PRIMARY KEY, name varchar(20));"
            "CREATE TABLE payment (payment_id int, customer_id int, amount numeric, paid date)"
            " PARTITION BY RANGE (paid);")
    ATTACHED = BASE + "".join(
        "CREATE TABLE payment_%d (payment_id int, customer_id int, amount numeric, paid date);"
        "ALTER TABLE ONLY public.payment ATTACH PARTITION public.payment_%d FOR VALUES FROM ('a') TO ('b');"
        "ALTER TABLE ONLY payment_%d ADD CONSTRAINT k%d FOREIGN KEY (customer_id)"
        " REFERENCES customer(customer_id);" % (n, n, n, n) for n in (1, 2, 3))

    def test_attached_partitions_become_one_table(self):  # verifies: REQ-DATAMODEL-921#CASE-1
        t = _tables(self.ATTACHED)
        self.assertEqual(sorted(t), ["customer", "payment"])
        self.assertEqual(t["payment"].partitions, 3)
        self.assertEqual([(f.columns, f.ref_table) for f in t["payment"].foreign_keys],
                         [(["customer_id"], "customer")])

    def test_partition_of_is_read(self):  # verifies: REQ-DATAMODEL-921#CASE-2
        t = _tables(self.BASE +
                    "CREATE TABLE p1 PARTITION OF payment FOR VALUES FROM ('a') TO ('b')"
                    " PARTITION BY LIST (customer_id);"
                    "CREATE TABLE p1a PARTITION OF p1 FOR VALUES IN (1);"
                    "CREATE TABLE p2 PARTITION OF public.payment DEFAULT;"
                    "ALTER TABLE p1a ADD FOREIGN KEY (customer_id) REFERENCES customer;"
                    "CREATE TABLE refund (payment_id int REFERENCES p2 (payment_id));")
        self.assertEqual(sorted(t), ["customer", "payment", "refund"])
        self.assertEqual(t["payment"].partitions, 2)        # p1 is only split further
        self.assertEqual([f.ref_table for f in t["payment"].foreign_keys], ["customer"])
        self.assertEqual([f.ref_table for f in t["refund"].foreign_keys], ["payment"])

    def test_a_partition_of_an_unknown_table(self):  # verifies: REQ-DATAMODEL-921#CASE-3
        with self.assertRaisesRegex(ValueError, "p1 is a partition of gone"):
            parse_ddl(self.BASE + "CREATE TABLE p1 PARTITION OF gone DEFAULT;")
        kept = _tables(self.BASE + "CREATE TABLE p1 (a int);"
                                   "ALTER TABLE gone ATTACH PARTITION p1 DEFAULT;")
        self.assertIn("p1", kept)

    def test_the_box_says_how_many_partitions(self):  # verifies: REQ-DATAMODEL-921#CASE-4
        def drawn(sql):
            spec = graph_from_tables(parse_ddl(sql))
            return ({n["id"]: n["label"] for n in spec["nodes"]}["payment"],
                    [term for term, _ in spec["glossary"]])
        label, terms = drawn(self.ATTACHED)
        self.assertIn("in 3 partitions", label)
        self.assertIn("In N partitions", terms)
        label, terms = drawn(self.BASE)
        self.assertNotIn("partition", label)
        self.assertNotIn("In N partitions", terms)


class TestGraph(unittest.TestCase):
    """REQ-DATAMODEL-901: one node per table, one edge per foreign-key relationship."""

    def test_one_node_per_table_one_edge_per_fk(self):  # verifies: REQ-DATAMODEL-901#CASE-1
        spec = graph_from_tables(parse_ddl(_read("shop_demo.sql")))
        self.assertEqual(len(spec["nodes"]), 6)
        pairs = sorted((e["src"], e["dst"]) for e in spec["edges"] if not e.get("dashed"))
        self.assertEqual(pairs, [("dim_product", "dim_category"),
                                 ("fact_order_line", "dim_customer"),
                                 ("fact_order_line", "dim_date"),
                                 ("fact_order_line", "dim_product")])

    def test_two_fks_to_one_table_make_one_labelled_edge(self):  # verifies: REQ-DATAMODEL-901#CASE-1
        spec = graph_from_tables(parse_ddl(
            "CREATE TABLE d (k int PRIMARY KEY);"
            "CREATE TABLE f (a int REFERENCES d (k), b int REFERENCES d (k));"))
        fk_edges = [e for e in spec["edges"] if not e.get("dashed")]
        self.assertEqual([(e["src"], e["dst"], e["label"]) for e in fk_edges],
                         [("f", "d", "a, b")])

    def test_foreign_key_to_missing_table_is_listed_not_drawn(self):  # verifies: REQ-DATAMODEL-901#CASE-2
        tables = parse_ddl(_read("shop_demo.sql"))
        spec = graph_from_tables(tables)
        self.assertNotIn("stg_payments", [e["src"] for e in spec["edges"] if not e.get("dashed")])
        self.assertEqual([(t.name, fk.ref_table) for t, fk in unresolved_fks(tables)],
                         [("stg_payments", "orders")])

    def test_a_key_to_its_own_table_is_written_in_the_box(self):  # verifies: REQ-DATAMODEL-901#CASE-6
        sql = ("CREATE TABLE employees (id int PRIMARY KEY, name varchar(40), "
               "manager_id int REFERENCES employees (id));")
        for columns in (False, True):
            spec = graph_from_tables(parse_ddl(sql), columns=columns)
            self.assertEqual(spec["edges"], [])
            self.assertIn("points at itself: manager_id", spec["nodes"][0]["label"])
            self.assertIn("Points at itself", [term for term, _ in spec["glossary"]])
            self.assertNotIn("groups", spec)        # a key joins it: not "outside the star"
        self.assertNotIn("Points at itself", [term for term, _ in graph_from_tables(
            parse_ddl(_read("shop_clean.sql")))["glossary"]])
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "staff.sql")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(sql)
            for made in scene_from_ddl(path, d):
                self.assertTrue(os.path.isfile(made))

    def test_clean_schema_has_nothing_unresolved(self):  # verifies: REQ-DATAMODEL-901#CASE-2
        self.assertEqual(unresolved_fks(parse_ddl(_read("shop_clean.sql"))), [])


class TestScene(unittest.TestCase):
    """REQ-DATAMODEL-901: the graph renders through the existing gates, byte-stable."""

    def _render(self, name, out):
        return scene_from_ddl(os.path.join(DATA, name), out)

    def test_demo_and_clean_render_through_every_gate(self):  # verifies: REQ-DATAMODEL-901#CASE-3
        with tempfile.TemporaryDirectory() as out:
            for name in ("shop_demo.sql", "shop_clean.sql"):
                for path in self._render(name, out):
                    self.assertTrue(os.path.getsize(path) > 0, path)

    def test_same_schema_gives_identical_files(self):  # verifies: REQ-DATAMODEL-901#CASE-4
        blobs = []
        for _ in range(2):
            with tempfile.TemporaryDirectory() as out:
                path = self._render("shop_demo.sql", out)[0]
                with open(path, "rb") as fh:
                    blobs.append(fh.read())
        self.assertEqual(blobs[0], blobs[1])

    def test_a_ddl_drawing_takes_only_its_own_options(self):
        with tempfile.TemporaryDirectory() as out:
            path = os.path.join(DATA, "shop_demo.sql")
            for bad in ({"mapping_path": os.path.join(out, "m.md")}, {"draw_lineage": True},
                        {"no_such_option": 1}):
                with self.assertRaises(TypeError):
                    scene_from_ddl(path, out, **bad)
            self.assertEqual(os.listdir(out), [])       # a refused call wrote nothing

    def test_a_dbt_drawing_also_takes_lineage_and_a_mapping_path(self):
        with tempfile.TemporaryDirectory() as out:
            target = os.path.join(out, "m.md")
            paths = scene_from_dbt(DBT, out, draw_lineage=True, mapping_path=target, columns=True)
            self.assertEqual(paths[-1], target)
            self.assertTrue(all(os.path.getsize(p) > 0 for p in paths))

    def test_bad_ddl_error_names_the_file(self):  # verifies: REQ-DATAMODEL-900#CASE-4
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "bad.sql")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("CREATE TABLE t AS SELECT 1;")
            with self.assertRaisesRegex(ValueError, "bad.sql"):
                scene_from_ddl(path, d)


class TestCli(unittest.TestCase):
    """REQ-DATAMODEL-901: the data-model verb draws a schema from the command line."""

    def test_data_model_verb_writes_both_files(self):  # verifies: REQ-DATAMODEL-901#CASE-3
        with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(io.StringIO()):
            code = cli.main(["data-model", "--from-ddl",
                             os.path.join(DATA, "shop_demo.sql"), "-o", out])
            self.assertEqual(code, 0)
            self.assertEqual(sorted(os.listdir(out)), ["shop_demo.excalidraw", "shop_demo.html"])

    def test_name_sets_the_title_and_the_file_name(self):  # verifies: REQ-DATAMODEL-901#CASE-5
        with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(io.StringIO()):
            code = cli.main(["data-model", "--from-ddl", os.path.join(DATA, "shop_demo.sql"),
                             "-o", out, "--name", "Orders"])
            self.assertEqual(code, 0)
            self.assertEqual(sorted(os.listdir(out)), ["Orders.excalidraw", "Orders.html"])
            with open(os.path.join(out, "Orders.excalidraw"), encoding="utf-8") as fh:
                texts = [e.get("text") for e in json.load(fh)["elements"]]
            self.assertIn("Orders", texts)

    def test_data_model_without_input_is_a_usage_error(self):  # verifies: REQ-DATAMODEL-901#CASE-3
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["data-model"]), 2)


ROLES_FILE = os.path.join(DATA, "shop_demo.roles.yml")


def _node(spec, table):
    return next(n for n in spec["nodes"] if n["id"] == table)


class TestColumns(unittest.TestCase):
    """REQ-DATAMODEL-905: --columns lists each table's columns, off by default."""

    def test_columns_are_off_by_default(self):  # verifies: REQ-DATAMODEL-905#CASE-1
        spec = graph_from_tables(parse_ddl(_read("shop_demo.sql")))
        self.assertEqual(_node(spec, "dim_date")["label"].split("\n"),
                         ["dim_date", "dimension · 100%"])

    def test_columns_listed_in_order_with_key_marks(self):  # verifies: REQ-DATAMODEL-905#CASE-2
        spec = graph_from_tables(parse_ddl(_read("shop_demo.sql")), columns=True)
        self.assertEqual(_node(spec, "fact_order_line")["label"].split("\n")[2:],
                         ["PK order_line_key", "FK date_key",
                          "FK customer_key", "FK product_id",
                          "quantity", "unit_price", "line_amount"])

    def test_a_key_that_is_both_primary_and_foreign_carries_both_marks(self):  # verifies: REQ-DATAMODEL-905#CASE-2
        spec = graph_from_tables(parse_ddl(
            "CREATE TABLE p (k int PRIMARY KEY);"
            "CREATE TABLE c (k int PRIMARY KEY REFERENCES p (k), v text);"), columns=True)
        self.assertIn("PK FK k", _node(spec, "c")["label"].split("\n"))

    def test_columns_flag_renders_through_every_gate(self):  # verifies: REQ-DATAMODEL-905#CASE-3
        with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(io.StringIO()):
            code = cli.main(["data-model", "--from-ddl", os.path.join(DATA, "shop_demo.sql"),
                             "--columns", "-o", out])
            self.assertEqual(code, 0)
            with open(os.path.join(out, "shop_demo.excalidraw"), encoding="utf-8") as fh:
                texts = [e["text"] for e in json.load(fh)["elements"] if e["type"] == "text"]
        self.assertTrue(any("PK order_line_key" in t.split("\n") for t in texts))


class TestRoles(unittest.TestCase):
    """REQ-DATAMODEL-906: a roles file overrides the classifier, and says so."""

    def test_flat_lines_comments_and_quotes_are_read(self):  # verifies: REQ-DATAMODEL-906#CASE-1
        got = parse_roles('# note\na: fact\n"b c": Dimension   # trailing\n\n\'d\': bridge\n')
        self.assertEqual(got, {"a": "fact", "b c": "dimension", "d": "bridge"})

    def test_anything_richer_or_wrong_names_the_line(self):  # verifies: REQ-DATAMODEL-906#CASE-2
        for text, msg in (("a: fact\nb:\n  c: dimension\n", "line 2"),
                          ("a: fact\n- b\n", "line 2"),
                          ("a: hub\n", "line 1.*not a role"),
                          ("a: fact\na: dimension\n", "line 2.*twice")):
            with self.assertRaisesRegex(ValueError, msg):
                parse_roles(text)

    def test_override_replaces_the_role_and_keeps_what_the_rules_said(self):  # verifies: REQ-DATAMODEL-906#CASE-3
        got = classify_tables(parse_ddl(_read("shop_demo.sql")),
                              {"stg_payments": "fact"})["stg_payments"]
        self.assertEqual((got.role, got.confidence, got.overridden), ("fact", 1.0, True))
        self.assertIn("rules had said unknown", got.reason)

    def test_tables_not_named_keep_the_rules_answer(self):  # verifies: REQ-DATAMODEL-906#CASE-3
        got = classify_tables(parse_ddl(_read("shop_demo.sql")), {"stg_payments": "fact"})
        self.assertFalse(got["dim_date"].overridden)
        self.assertEqual(got["dim_date"].role, "dimension")

    def test_a_table_the_schema_lacks_is_an_error(self):  # verifies: REQ-DATAMODEL-906#CASE-4
        with self.assertRaisesRegex(ValueError, "ghost.*does not define"):
            classify_tables(parse_ddl(_read("shop_demo.sql")), {"ghost": "fact"})

    def test_the_override_feeds_the_review_and_the_label(self):  # verifies: REQ-DATAMODEL-906#CASE-5
        tables = parse_ddl(_read("shop_demo.sql"))
        before = [(i.table, i.rule) for i in review_tables(tables, classify_tables(tables))]
        self.assertIn(("dim_product", "surrogate-key"), before)
        spec = graph_from_tables(tables, overrides={"dim_product": "unknown"})
        self.assertNotIn("surrogate-key", " ".join(n["label"] for n in spec["nodes"]))
        self.assertIn("unknown · set by you", _node(spec, "dim_product")["label"])

    def test_roles_file_errors_name_the_roles_file(self):  # verifies: REQ-DATAMODEL-906#CASE-6
        with tempfile.TemporaryDirectory() as d:
            for text, msg in (("a: hub\n", "line 1"), ("ghost: fact\n", "ghost")):
                path = os.path.join(d, "r.yml")
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(text)
                with self.assertRaisesRegex(ValueError, "r.yml.*" + msg):
                    scene_from_ddl(os.path.join(DATA, "shop_demo.sql"), d, roles_path=path)

    def test_roles_flag_renders_and_marks_the_override(self):  # verifies: REQ-DATAMODEL-906#CASE-6
        with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(io.StringIO()):
            code = cli.main(["data-model", "--from-ddl", os.path.join(DATA, "shop_demo.sql"),
                             "--roles", ROLES_FILE, "-o", out])
            self.assertEqual(code, 0)
            with open(os.path.join(out, "shop_demo.excalidraw"), encoding="utf-8") as fh:
                texts = [e["text"] for e in json.load(fh)["elements"] if e["type"] == "text"]
        self.assertTrue(any("fact · set by you" in t for t in texts))


class TestConfidence(unittest.TestCase):
    """REQ-DATAMODEL-902: confidence rests on the lead AND on how much evidence there is."""

    def _conf(self, fixture, table):
        return classify_tables(parse_ddl(_read(fixture)))[table].confidence

    def test_strong_evidence_and_no_rival_reads_one(self):  # verifies: REQ-DATAMODEL-902#CASE-6
        self.assertEqual(self._conf("shop_demo.sql", "fact_order_line"), 1.0)
        self.assertEqual(self._conf("shop_demo.sql", "dim_date"), 1.0)

    def test_thin_evidence_or_a_close_rival_reads_lower(self):  # verifies: REQ-DATAMODEL-902#CASE-6
        strong = self._conf("shop_demo.sql", "dim_date")
        self.assertLess(self._conf("shop_noprefix.sql", "calendar"), strong)    # few points
        self.assertLess(self._conf("shop_noprefix.sql", "products"), strong)    # a rival role
        self.assertLess(self._conf("shop_noprefix.sql", "product_promotion"), 0.5)  # lead of 1


class TestNodeWidth(unittest.TestCase):
    """A node's `max_chars` sets its label's wrap width; the default is unchanged."""

    def _lines(self, **extra):
        from excalidraw_engine.scene import Scene
        s = Scene(seed=1)
        s.pack([dict(id="a", label="one two three four five six seven eight nine ten eleven", **extra)])
        return max(len(ln) for e in s.elements if e["type"] == "text"
                   for ln in e["text"].split("\n"))

    def test_default_wraps_at_22_and_max_chars_widens_it(self):
        self.assertLessEqual(self._lines(), 22)
        wide = self._lines(max_chars=40)
        self.assertGreater(wide, 22)
        self.assertLessEqual(wide, 40)


class TestFitTextKeepsLines(unittest.TestCase):
    """A newline in a label is a line break the author chose, not a space."""

    def test_each_line_is_wrapped_on_its_own(self):
        from excalidraw_engine.geometry import fit_text
        text, _, _ = fit_text("name\nrole · 100%\nPK key\nFK other_key", max_chars=40)
        self.assertEqual(text.split("\n"), ["name", "role · 100%", "PK key", "FK other_key"])

    def test_text_without_newlines_wraps_as_before(self):
        from excalidraw_engine.geometry import fit_text
        text, _, _ = fit_text("one two three four five six", max_chars=10)
        self.assertEqual(text.split("\n"), ["one two", "three four", "five six"])


DBT = os.path.join(DATA, "dbt_shop")


class TestMiniYaml(unittest.TestCase):
    """REQ-DATAMODEL-908: the YAML subset a dbt schema.yml uses, and a refusal for the rest."""

    def test_nested_maps_and_lists_of_maps(self):  # verifies: REQ-DATAMODEL-908#CASE-1
        got = parse_yaml("a:\n  b: 1\n  c:\n    - x\n    - y\nmodels:\n  - name: m\n"
                         "    columns:\n      - name: c1\n      - name: c2\n  - name: n\n")
        self.assertEqual(got["a"], {"b": 1, "c": ["x", "y"]})
        self.assertEqual(got["models"][0]["columns"], [{"name": "c1"}, {"name": "c2"}])
        self.assertEqual(got["models"][1], {"name": "n"})

    def test_a_list_at_the_same_indent_as_its_key(self):  # verifies: REQ-DATAMODEL-908#CASE-1
        self.assertEqual(parse_yaml("tests:\n- unique\n- not_null\nnext: 1\n"),
                         {"tests": ["unique", "not_null"], "next": 1})

    def test_scalars_and_flow_collections(self):  # verifies: REQ-DATAMODEL-908#CASE-2
        got = parse_yaml("""a: true\nb: ~\nc: 3\nd: 2.5\ne: 'it''s'\nf: "x\\ty"\ng: ref('m')\n"""
                         "h: [1, 'a, b', {k: v}]\ni: {x: 1, y: [2]}\nj: {{ doc('d') }}\n")
        self.assertEqual((got["a"], got["b"], got["c"], got["d"]), (True, None, 3, 2.5))
        self.assertEqual((got["e"], got["f"], got["g"]), ("it's", "x\ty", "ref('m')"))
        self.assertEqual(got["h"], [1, "a, b", {"k": "v"}])
        self.assertEqual(got["i"], {"x": 1, "y": [2]})
        self.assertEqual(got["j"], "{{ doc('d') }}")

    def test_block_scalars_comments_and_leading_marker(self):  # verifies: REQ-DATAMODEL-908#CASE-3
        got = parse_yaml("---\n# top\nd: >\n  one\n  two\ne: |\n  l1\n  l2\nf: 1  # trailing\n")
        self.assertEqual(got, {"d": "one two", "e": "l1\nl2", "f": 1})

    def test_anything_outside_the_subset_names_the_line(self):  # verifies: REQ-DATAMODEL-908#CASE-4
        for text, msg in (("a: &x 1\n", "line 1.*anchors"),
                          ("a:\n\t- 1\n", "line 2.*tab"),
                          ("a: 1\na: 2\n", "line 2.*twice"),
                          ("a: 1\nb\n", "line 2"),
                          ("a: 1\n---\nb: 2\n", "line 2.*several documents"),
                          ("a: 'open\n", "line 1.*unterminated")):
            with self.assertRaisesRegex(ValueError, msg):
                parse_yaml(text)


class TestReadDbt(unittest.TestCase):
    """REQ-DATAMODEL-907: a dbt project becomes tables, foreign keys and lineage."""

    def test_models_come_from_sql_and_schema_files_sorted(self):  # verifies: REQ-DATAMODEL-907#CASE-1
        tables, _ = read_dbt(DBT)
        self.assertEqual([t.name for t in tables],
                         ["customers", "orders", "stg_customers", "stg_orders", "stg_payments"])

    def test_unique_plus_not_null_is_the_primary_key(self):  # verifies: REQ-DATAMODEL-907#CASE-2
        t = {t.name: t for t in read_dbt(DBT)[0]}
        self.assertEqual(t["orders"].primary_key, ["order_id"])
        self.assertEqual(t["orders"].column("customer_id").nullable, False)
        self.assertEqual(t["orders"].column("amount").type, "numeric")

    def test_a_relationships_test_is_a_foreign_key(self):  # verifies: REQ-DATAMODEL-907#CASE-3
        t = {t.name: t for t in read_dbt(DBT)[0]}
        fk = t["orders"].foreign_keys
        self.assertEqual([(f.columns, f.ref_table, f.ref_columns) for f in fk],
                         [(["customer_id"], "customers", ["customer_id"])])

    def test_ref_gives_lineage_and_sources_comments_and_unknowns_do_not(self):  # verifies: REQ-DATAMODEL-907#CASE-4
        _, lineage = read_dbt(DBT)
        self.assertIn(("customers", "stg_orders"), lineage)
        self.assertIn(("orders", "stg_payments"), lineage)
        self.assertFalse([p for p in lineage if p[1] in ("raw", "customers") and p[0] == "orders"])
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "models"))
            with open(os.path.join(d, "models", "m.sql"), "w", encoding="utf-8") as fh:
                fh.write("{# ref('ghost') #}\n-- ref('ghost2')\nselect * from {{ ref('m') }} "
                         "join {{ ref('pkg', 'ghost3') }} on 1=1")
            self.assertEqual(read_dbt(d)[1], [])

    def test_lineage_is_drawn_dashed_unless_a_foreign_key_already_joins_the_pair(self):  # verifies: REQ-DATAMODEL-907#CASE-5
        tables, lineage = read_dbt(DBT)
        spec = graph_from_tables(tables, lineage=lineage)
        dashed = {(e["src"], e["dst"]) for e in spec["edges"] if e.get("dashed")}
        self.assertIn(("customers", "stg_orders"), dashed)
        both = graph_from_tables(tables, lineage=lineage + [("orders", "customers")])
        self.assertEqual(len([e for e in both["edges"]
                              if (e["src"], e["dst"]) == ("orders", "customers")]), 1)

    def test_a_broken_schema_file_and_an_empty_project_are_errors(self):  # verifies: REQ-DATAMODEL-907#CASE-6
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError, "no dbt model"):
                read_dbt(d)
            os.makedirs(os.path.join(d, "models"))
            with open(os.path.join(d, "models", "schema.yml"), "w", encoding="utf-8") as fh:
                fh.write("models:\n  - name: a\n    columns: &x []\n")
            with self.assertRaisesRegex(ValueError, "schema.yml.*line 3"):
                read_dbt(d)

    def test_from_dbt_renders_through_every_gate_and_needs_exactly_one_input(self):  # verifies: REQ-DATAMODEL-907#CASE-7
        with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["data-model", "--from-dbt", DBT, "-o", out]), 0)
            self.assertEqual(sorted(os.listdir(out)), ["dbt_shop.excalidraw", "dbt_shop.html"])
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["data-model"]), 2)
            self.assertEqual(cli.main(["data-model", "--from-dbt", DBT, "--from-ddl", "x.sql"]), 2)


def _project(models, schema=""):
    """A throwaway dbt project in a temp dir: {model: sql} plus an optional schema.yml
    text. Returns (TemporaryDirectory, path); the caller keeps the first alive."""
    tmp = tempfile.TemporaryDirectory()
    root = os.path.join(tmp.name, "models")
    os.makedirs(root)
    for name, sql in models.items():
        with open(os.path.join(root, name + ".sql"), "w", encoding="utf-8") as fh:
            fh.write(sql)
    if schema:
        with open(os.path.join(root, "schema.yml"), "w", encoding="utf-8") as fh:
            fh.write(schema)
    return tmp, tmp.name


def _row(markdown, model, column):
    """The table row for `column` in the `model` section, or None."""
    section = markdown.split("## %s\n" % model)[1].split("\n## ")[0]
    return next((ln for ln in section.splitlines() if ln.startswith("| `%s` |" % column)), None)


class TestMapping(unittest.TestCase):
    """REQ-DATAMODEL-909: a source-to-target mapping that says when it cannot tell."""

    def setUp(self):
        self.md = mapping_markdown(DBT, title="dbt_shop")

    def test_plain_columns_are_traced_through_aliases_and_pass_through_ctes(self):  # verifies: REQ-DATAMODEL-909#CASE-1
        self.assertIn("| `customer_id` | `stg_customers.customer_id` | copy | unique, not_null |",
                      _row(self.md, "customers", "customer_id"))
        self.assertIn("`stg_orders.status` | copy", _row(self.md, "orders", "status"))

    def test_a_renamed_column_and_a_source_table_are_named(self):  # verifies: REQ-DATAMODEL-909#CASE-1
        self.assertIn("`raw.customers.id` | rename", _row(self.md, "stg_customers", "customer_id"))
        self.assertIn("`raw.orders.user_id` | rename", _row(self.md, "stg_orders", "customer_id"))

    def test_an_expression_keeps_its_text_and_lists_the_columns_it_reads(self):  # verifies: REQ-DATAMODEL-909#CASE-2
        self.assertIn("`stg_orders.order_date` | min(orders.order_date)",
                      _row(self.md, "customers", "first_order"))
        self.assertIn("`raw.payments.amount` | amount / 100",
                      _row(self.md, "stg_payments", "amount"))

    def test_rules_come_from_the_schema_tests(self):  # verifies: REQ-DATAMODEL-909#CASE-3
        self.assertIn("not_null, relationships to customers.customer_id",
                      _row(self.md, "orders", "customer_id"))
        self.assertIn("accepted_values: placed, shipped, completed, returned",
                      _row(self.md, "orders", "status"))

    def test_models_are_listed_upstream_first_with_what_they_are_built_from(self):  # verifies: REQ-DATAMODEL-909#CASE-3
        self.assertLess(self.md.index("## stg_customers"), self.md.index("## customers"))
        self.assertIn("Built from: `stg_orders`, `stg_payments`", self.md.split("## orders")[1])

    def test_select_star_copies_what_is_produced_and_flags_a_declared_column_that_is_not(self):  # verifies: REQ-DATAMODEL-909#CASE-4  # verifies: REQ-DATAMODEL-909#CASE-6
        tmp, path = _project(
            {"a": "select 1 as x", "b": "select * from {{ ref('a') }}"},
            "models:\n  - name: a\n    columns:\n      - name: x\n"
            "  - name: b\n    columns:\n      - name: x\n      - name: y\n")
        with tmp:
            md = mapping_markdown(path)
        self.assertIn("`a.x` | copy (via *)", _row(md, "b", "x"))
        self.assertIn("needs review", _row(md, "b", "y"))
        self.assertIn("SQL produces no column y", _row(md, "b", "y"))

    def test_what_it_cannot_read_is_marked_needs_review_with_the_reason(self):  # verifies: REQ-DATAMODEL-909#CASE-5  # verifies: REQ-DATAMODEL-909#CASE-6
        cases = {
            "u": ("select a from {{ ref('s') }} union select a from {{ ref('t') }}", "union"),
            "j": ("{% if true %}select a from {{ ref('s') }}{% endif %}", "Jinja"),
            "q": ("select a from (select a from {{ ref('s') }}) z", "subquery"),
            "m": ("select a from {{ ref('s') }} x join {{ ref('t') }} y on x.k = y.k", "2 relations"),
            "r": ("with c as (select a from {{ ref('s') }} union select a from {{ ref('t') }}) "
                  "select c.a from c", "not traced"),
            "n": ("select count(*) from {{ ref('s') }}", "no alias"),
        }
        schema = "models:\n" + "".join("  - name: %s\n    columns:\n      - name: a\n" % k
                                       for k in cases)
        models = dict({k: v[0] for k, v in cases.items()}, s="select 1 as a", t="select 1 as a")
        tmp, path = _project(models, schema)
        with tmp:
            md = mapping_markdown(path)
        for model, (_, why) in cases.items():
            row = _row(md, model, "a") if model != "n" else _row(md, model, "(unnamed)")
            self.assertIn("needs review", row, model)
            self.assertIn(why, row, model)
        # model n also declares column a, which its SELECT never produces
        self.assertIn("SQL produces no column a", _row(md, "n", "a"))

    def test_a_model_with_no_sql_file_is_marked_needs_review(self):  # verifies: REQ-DATAMODEL-909#CASE-6
        tmp, path = _project({"b": "select 1 as c"},
                             "models:\n  - name: ghost\n    columns:\n      - name: c\n")
        with tmp:
            self.assertIn("no SQL file", _row(mapping_markdown(path), "ghost", "c"))

    def test_a_column_is_traced_through_every_cte_to_the_source_table(self):  # verifies: REQ-DATAMODEL-909#CASE-1
        # the usual dbt shape: read the table, rename in a CTE, select * from the last CTE
        tmp, path = _project(
            {"stg": "with source as (select * from {{ ref('raw_c') }}),\n"
                    "renamed as (select id as customer_id, first_name from source)\n"
                    "select * from renamed"},
            "models:\n  - name: stg\n    columns:\n      - name: customer_id\n")
        with tmp:
            md = mapping_markdown(path)
        self.assertIn("`raw_c.id` | rename (via *)", _row(md, "stg", "customer_id"))
        self.assertIn("`raw_c.first_name` | copy (via *)", _row(md, "stg", "first_name"))
        self.assertNotIn("renamed", md.split("## stg")[1])      # a CTE is never named as a source
        self.assertNotIn("needs review", md.split("## stg")[1])

    def test_an_expression_inside_a_cte_is_shown_not_hidden_behind_a_copy(self):  # verifies: REQ-DATAMODEL-909#CASE-2
        tmp, path = _project(
            {"stg": "with source as (select * from {{ ref('raw_p') }}),\n"
                    "renamed as (select amount / 100 as amount from source)\n"
                    "select * from renamed"})
        with tmp:
            row = _row(mapping_markdown(path), "stg", "amount")
        self.assertIn("`raw_p.amount` | amount / 100", row)

    def test_a_bare_name_over_two_relations_goes_to_the_one_that_holds_it(self):  # verifies: REQ-DATAMODEL-909#CASE-1
        tmp, path = _project(
            {"orders": "select 1 as order_id, 2 as customer_id",
             "payments": "select 1 as order_id, 5 as amount",
             "m": "select sum(amount) as total from {{ ref('payments') }} p "
                  "left join {{ ref('orders') }} o on p.order_id = o.order_id"},
            "models:\n  - name: m\n    columns:\n      - name: total\n")
        with tmp:
            row = _row(mapping_markdown(path), "m", "total")
        self.assertIn("`payments.amount` | sum(amount)", row)
        self.assertNotIn("needs review", row)

    def test_a_column_the_sql_produces_is_listed_though_the_schema_omits_it(self):  # verifies: REQ-DATAMODEL-909#CASE-4
        tmp, path = _project(
            {"a": "select 1 as x, 2 as z", "b": "select * from {{ ref('a') }}"},
            "models:\n  - name: b\n    columns:\n      - name: x\n")
        with tmp:
            md = mapping_markdown(path)
        self.assertIn("`a.z` | copy (via *)", _row(md, "b", "z"))
        self.assertNotIn("needs review", _row(md, "b", "z"))

    def test_a_pipe_in_an_expression_does_not_break_the_table(self):  # verifies: REQ-DATAMODEL-909#CASE-7
        tmp, path = _project({"s": "select 1 as a", "m": "select a || 'x' as b from {{ ref('s') }}"},
                             "models:\n  - name: m\n    columns:\n      - name: b\n")
        with tmp:
            row = _row(mapping_markdown(path), "m", "b")
        self.assertIn("a \\|\\| 'x'", row)

    def test_the_same_project_gives_the_same_text(self):  # verifies: REQ-DATAMODEL-909#CASE-7
        self.assertEqual(self.md, mapping_markdown(DBT, title="dbt_shop"))

    def test_the_mapping_flag_writes_markdown_beside_the_scene(self):  # verifies: REQ-DATAMODEL-912#CASE-1
        with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(io.StringIO()):
            target = os.path.join(out, "mapping.md")
            self.assertEqual(cli.main(["data-model", "--from-dbt", DBT, "-o", out,
                                       "--mapping", target]), 0)
            with open(target, encoding="utf-8") as fh:
                self.assertEqual(fh.read(), self.md)

    def test_a_scene_that_fails_a_gate_leaves_no_mapping_file(self):  # verifies: REQ-DATAMODEL-912#CASE-2
        with tempfile.TemporaryDirectory() as out:
            target = os.path.join(out, "m.md")
            with mock.patch("excalidraw_engine.data_model.scene_from_spec",
                            side_effect=ValueError("1 overlapping shape(s)")):
                with self.assertRaisesRegex(ValueError, "overlapping"):
                    scene_from_dbt(DBT, out, mapping_path=target)
            self.assertFalse(os.path.exists(target))

    def test_mapping_needs_dbt_and_writes_nothing_when_the_project_is_unreadable(self):  # verifies: REQ-DATAMODEL-912#CASE-3  # verifies: REQ-DATAMODEL-912#CASE-4
        with tempfile.TemporaryDirectory() as out, contextlib.redirect_stderr(io.StringIO()):
            target = os.path.join(out, "m.md")
            self.assertEqual(cli.main(["data-model", "--from-ddl",
                                       os.path.join(DATA, "shop_demo.sql"),
                                       "--mapping", target]), 2)
            self.assertEqual(cli.main(["data-model", "--from-dbt", out, "--mapping", target]), 1)
            self.assertFalse(os.path.exists(target))


class TestLineageFlag(unittest.TestCase):
    """REQ-DATAMODEL-910: lineage is drawn only on request, and labelled `ref`."""

    def _ref_labels(self, *flags):
        with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["data-model", "--from-dbt", DBT, "-o", out] + list(flags)), 0)
            with open(os.path.join(out, "dbt_shop.excalidraw"), encoding="utf-8") as fh:
                return [e for e in json.load(fh)["elements"]
                        if e["type"] == "text" and e["text"] == "ref"]

    def test_no_lineage_line_without_the_flag(self):  # verifies: REQ-DATAMODEL-910#CASE-1
        self.assertEqual(self._ref_labels(), [])

    def test_the_flag_draws_one_ref_label_per_lineage_line(self):  # verifies: REQ-DATAMODEL-910#CASE-2
        _, lineage = read_dbt(DBT)
        fk_pairs = {(f.columns and t.name, f.ref_table) for t in read_dbt(DBT)[0]
                    for f in t.foreign_keys}
        expected = len([p for p in lineage if p not in fk_pairs])
        self.assertGreater(expected, 0)
        self.assertEqual(len(self._ref_labels("--lineage")), expected)

    def test_lineage_without_dbt_is_a_usage_error(self):  # verifies: REQ-DATAMODEL-910#CASE-3
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["data-model", "--from-ddl",
                                       os.path.join(DATA, "shop_demo.sql"), "--lineage"]), 2)

    def test_the_mapping_is_the_same_with_or_without_the_flag(self):  # verifies: REQ-DATAMODEL-910#CASE-4
        texts = []
        for flags in ([], ["--lineage"]):
            with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(io.StringIO()):
                target = os.path.join(out, "m.md")
                self.assertEqual(cli.main(["data-model", "--from-dbt", DBT, "-o", out,
                                           "--mapping", target] + flags), 0)
                with open(target, encoding="utf-8") as fh:
                    texts.append(fh.read())
        self.assertEqual(texts[0], texts[1])


class TestExplain(unittest.TestCase):
    """REQ-DATAMODEL-911: a diagram a stranger can read without looking anything up."""

    def _spec(self, fixture="shop_demo.sql", **kw):
        return graph_from_tables(parse_ddl(_read(fixture)), **kw)

    @staticmethod
    def _terms(spec):
        return [row[0] for row in spec["glossary"]]

    def test_legend_pairs_each_colour_with_a_plain_meaning(self):  # verifies: REQ-DATAMODEL-911#CASE-1
        spec = self._spec()
        for role in ("fact", "dimension", "unknown"):
            key = explain.role_key(role)
            self.assertIn(key, spec["roles"])
            self.assertTrue(key.startswith(role), key)
            self.assertIn(explain.ROLE_MEANING[role], key)

    def test_the_subtitle_says_how_to_read_arrows_and_colours(self):  # verifies: REQ-DATAMODEL-911#CASE-2
        subtitle = self._spec()["subtitle"]
        self.assertIn("an arrow from A to B means A holds a key that points at B", subtitle)
        self.assertIn("Colour shows each table's role", subtitle)

    def test_the_glossary_defines_the_terms_the_diagram_uses_and_no_others(self):  # verifies: REQ-DATAMODEL-911#CASE-3
        demo = self._terms(self._spec())
        for term in ("Arrow", "Fact table", "Dimension", "Unknown", "NN%", "SCD type 2",
                     "Snowflake", "Surrogate key", "Orphan key"):
            self.assertIn(term, demo)
        for absent in ("PK (primary key)", "Grain", "Bridge table", "set by you"):
            self.assertNotIn(absent, demo)
        clean = self._terms(self._spec("shop_clean.sql"))
        for absent in ("SCD type 2", "Snowflake", "Unknown"):
            self.assertNotIn(absent, clean)
        self.assertIn("PK (primary key)", self._terms(self._spec(columns=True)))
        self.assertIn("set by you", self._terms(self._spec(overrides={"stg_payments": "fact"})))

    def test_every_table_says_why_it_has_its_role(self):  # verifies: REQ-DATAMODEL-911#CASE-4
        spec = self._spec()
        why = {row[0]: row[1] for row in spec["glossary"] if row[0].startswith("Why ")}
        self.assertEqual(len(why), 6)
        self.assertIn("Why fact_order_line is a fact table", why)
        self.assertIn("Why dim_product is a dimension", why)
        self.assertIn("Why stg_payments is unknown", why)
        self.assertTrue(all(len(text.split()) > 3 for text in why.values()))

    def test_key_columns_carry_the_words_pk_and_fk(self):  # verifies: REQ-DATAMODEL-911#CASE-5
        self.assertEqual(explain.column_line("k", True, False), "PK k")
        self.assertEqual(explain.column_line("k", False, True), "FK k")
        self.assertEqual(explain.column_line("k", True, True), "PK FK k")
        self.assertEqual(explain.column_line("k", False, False), "k")
        self.assertEqual(explain.review_line(["scd2"]), "review: scd2")

    def test_arrows_are_labelled_only_where_labels_cannot_collide(self):  # verifies: REQ-DATAMODEL-911#CASE-6
        def labelled(spec):
            return [e for e in spec["edges"] if not e.get("dashed") and e.get("label")]
        one_fact = self._spec()
        self.assertTrue(labelled(one_fact))
        self.assertNotIn("--columns", one_fact["subtitle"])
        two_facts = self._spec("shop_clean.sql")
        self.assertEqual(labelled(two_facts), [])
        self.assertIn("Add --columns to see which column joins each pair", two_facts["subtitle"])
        with_columns = self._spec("shop_clean.sql", columns=True)
        self.assertEqual(labelled(with_columns), [])
        self.assertNotIn("--columns", with_columns["subtitle"])

    def test_a_wide_legend_never_overlaps_the_glossary(self):  # verifies: REQ-DATAMODEL-911#CASE-7
        with tempfile.TemporaryDirectory() as out:
            for fixture in ("shop_demo.sql", "shop_clean.sql", "shop_noprefix.sql",
                        "order_process.sql"):
                for path in scene_from_ddl(os.path.join(DATA, fixture), out, columns=True):
                    self.assertTrue(os.path.getsize(path) > 0, fixture)


def _scene_elements(fixture, columns=True):
    """The elements of the scene data-model draws for a fixture."""
    with tempfile.TemporaryDirectory() as out:
        path = scene_from_ddl(os.path.join(DATA, fixture), out, columns=columns)[0]
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)["elements"]


def _crossing_pairs(elements):
    """(unbound or routed lines, pairs of lines whose segments cross)."""
    def segments(el):
        pts = [(el["x"] + p[0], el["y"] + p[1]) for p in el["points"]]
        return list(zip(pts, pts[1:]))

    def cross(a, b):
        (p1, p2), (p3, p4) = a, b
        def turn(p, q, r):
            return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return (turn(p3, p4, p1) * turn(p3, p4, p2) < 0
                and turn(p1, p2, p3) * turn(p1, p2, p4) < 0)

    lines = [e for e in elements if e["type"] in ("arrow", "line") and len(e.get("points") or ()) >= 2]
    routed = [e for e in lines if e["type"] == "line" or not e.get("startBinding")]
    pairs = sum(1 for i in range(len(lines)) for j in range(i + 1, len(lines))
                if any(cross(a, b) for a in segments(lines[i]) for b in segments(lines[j])))
    return len(routed), pairs


def _wide_schema(facts, tables):
    """DDL of `tables` tables: `facts` facts sharing dim_0, the other dimensions dealt out."""
    dims = tables - facts
    sql = ["CREATE TABLE dim_%d (d%d_key int PRIMARY KEY, name text);" % (d, d) for d in range(dims)]
    for f in range(facts):
        keys = [0] + [d for d in range(1, dims) if d % facts == f]
        sql.append("CREATE TABLE fact_%d (sale%d_key int PRIMARY KEY, %s, amount numeric);" % (f, f, ", ".join(
            "d%d_key int REFERENCES dim_%d (d%d_key)" % (d, d, d) for d in keys)))
    return "\n".join(sql)


class TestStarLayout(unittest.TestCase):
    """REQ-DATAMODEL-913: facts sharing dimensions sit on opposite sides of them."""

    def test_every_second_fact_like_table_is_flipped(self):  # verifies: REQ-DATAMODEL-913#CASE-1
        spec = graph_from_tables(parse_ddl(_read("shop_clean.sql")))
        flipped = {e["src"] for e in spec["edges"] if e.get("flip")}
        self.assertEqual(flipped, {"fact_payment"})
        self.assertFalse(any(e.get("flip") for e in spec["edges"] if e["src"] == "fact_order_line"))

    def test_two_facts_sharing_dimensions_draw_no_crossing_arrows(self):  # verifies: REQ-DATAMODEL-913#CASE-1
        routed, pairs = _crossing_pairs(_scene_elements("shop_clean.sql"))
        self.assertEqual((routed, pairs), (0, 0))

    def test_one_fact_changes_nothing(self):  # verifies: REQ-DATAMODEL-913#CASE-2
        # shop_demo has one fact table (stg_payments is unknown): nothing to put on the other side
        single = graph_from_tables(parse_ddl(_read("shop_demo.sql")))
        self.assertFalse(any(e.get("flip") for e in single["edges"]))

    def test_the_order_process_keeps_its_routed_edges_and_crossings_down(self):  # verifies: REQ-DATAMODEL-913#CASE-3
        # five facts and eight dimensions, columns listed: measured at 1 routed edge and 5
        # crossing pairs. A ratchet: it may fall, it must not rise.
        routed, pairs = _crossing_pairs(_scene_elements("order_process.sql"))
        self.assertLessEqual(routed, 1)
        self.assertLessEqual(pairs, 5)

    def test_the_sides_are_searched_not_alternated(self):  # verifies: REQ-DATAMODEL-913#CASE-4
        # alternating sides puts two of the five on the right, routes one edge round the
        # diagram and leaves nine pairs crossing; one table on the right does better
        tables = parse_ddl(_read("order_process.sql"))
        spec = graph_from_tables(tables)
        self.assertEqual({e["src"] for e in spec["edges"] if e.get("flip")}, {"promotion_coverage"})
        with mock.patch.object(sides, "WORK_MAX", 0):
            alternating = graph_from_tables(tables)
        self.assertEqual([sides.crossings(sides.laid_out(s).elements) for s in (spec, alternating)],
                         [(0, 2), (1, 9)])

    def test_the_search_gives_way_to_alternating_when_there_are_too_many_tables(self):  # verifies: REQ-DATAMODEL-913#CASE-5
        names = ["fact_%d" % n for n in range(sides.FACTS_MAX + 1)]

        def never(_right):
            raise AssertionError("a search this wide must not pack a single layout")
        self.assertEqual(sides.best_right(names, never), set(names[1::2]))

    def test_a_large_schema_is_searched_only_within_the_work_limit(self):  # verifies: REQ-DATAMODEL-913#CASE-6
        # counts the layouts rather than the seconds, which depend on the machine
        for facts in range(2, 11):
            with mock.patch.object(sides, "_cost", return_value=(0, 0)) as cost:
                spec = graph_from_tables(parse_ddl(_wide_schema(facts, 100)))
            self.assertLessEqual(cost.call_count * len(spec["edges"]) ** 2, sides.WORK_MAX, facts)

    def test_a_dimension_only_a_right_hand_table_reaches_sits_beside_it(self):  # verifies: REQ-DATAMODEL-913#CASE-3
        elements = _scene_elements("order_process.sql")
        x = {e["customData"]["id"]: e["x"] for e in elements if e.get("customData")}
        self.assertEqual(x["segment"], x["customer"])           # in the dimensions' column


class TestOutsideTheStar(unittest.TestCase):
    """REQ-DATAMODEL-914: what the rules could not place is framed, and a detour is its own line."""

    def test_an_unplaced_table_is_framed_and_the_term_is_defined(self):  # verifies: REQ-DATAMODEL-914#CASE-1
        spec = graph_from_tables(parse_ddl(_read("shop_demo.sql")))
        self.assertEqual(spec["groups"], [{"label": "outside the star", "members": ["stg_payments"]}])
        self.assertIn("Outside the star", [row[0] for row in spec["glossary"]])

    def test_nothing_unplaced_means_no_frame(self):  # verifies: REQ-DATAMODEL-914#CASE-2
        spec = graph_from_tables(parse_ddl(_read("shop_clean.sql")))
        self.assertNotIn("groups", spec)
        self.assertNotIn("Outside the star", [row[0] for row in spec["glossary"]])

    def test_unknown_tables_that_are_joined_stay_in_the_star(self):  # verifies: REQ-DATAMODEL-914#CASE-3
        tables, _ = read_dbt(os.path.join(DATA, "dbt_shop"))
        self.assertNotIn("groups", graph_from_tables(tables))

    def test_a_routed_connector_is_dashed_only_when_its_edge_is(self):  # verifies: REQ-DATAMODEL-914#CASE-4
        scene = Scene(seed=1)
        scene.pack([{"id": "a"}, {"id": "b"}, {"id": "c"}],
                   [{"src": "a", "dst": "b"}, {"src": "b", "dst": "c"},
                    {"src": "c", "dst": "a"}, {"src": "c", "dst": "b", "dashed": True}])
        routed = [e for e in scene.elements if e.get("type") == "arrow" and not e.get("startBinding")]
        self.assertEqual(sorted(e["strokeStyle"] for e in routed), ["dashed", "solid"])
        self.assertEqual({e["strokeColor"] for e in routed}, {routed[0]["strokeColor"]})


class TestSpreadStar(unittest.TestCase):
    """REQ-DATAMODEL-919: one fact with many dimensions keeps its arrows straight."""

    def test_many_dimensions_draw_no_detour(self):  # verifies: REQ-DATAMODEL-919#CASE-1
        for dims in (8, 16, 40):
            for key in ("_key", "_id"):         # an _id key brings a review note
                spec = graph_from_tables(parse_ddl(_wide_schema(1, dims + 1).replace("_key", key)))
                self.assertEqual(_crossing_pairs(sides.laid_out(spec).elements), (0, 0), (dims, key))
                flipped = {e["dst"] for e in spec["edges"] if e.get("flip")}
                self.assertEqual(2 * len(flipped), len(spec["nodes"]) - 1, (dims, key))

    def test_a_small_star_does_not_change(self):  # verifies: REQ-DATAMODEL-919#CASE-2
        spec = graph_from_tables(parse_ddl(_wide_schema(1, 7)))
        self.assertFalse(any(e.get("flip") for e in spec["edges"]))
        self.assertNotIn("gap", spec)

    def test_a_detour_no_layout_avoids_changes_nothing(self):  # verifies: REQ-DATAMODEL-919#CASE-2
        # two tables that point at each other: the edge that closes the cycle is always routed
        spec = graph_from_tables(parse_ddl(
            "CREATE TABLE dim_a (a_key int PRIMARY KEY, name text, b_key int);"
            "CREATE TABLE dim_b (b_key int PRIMARY KEY, name text, a_key int REFERENCES dim_a (a_key));"
            "ALTER TABLE dim_a ADD FOREIGN KEY (b_key) REFERENCES dim_b (b_key);"
            "CREATE TABLE fact_f (f_key int PRIMARY KEY, a_key int REFERENCES dim_a (a_key), n numeric);"))
        self.assertEqual(sides.crossings(sides.laid_out(spec).elements)[0], 1)
        self.assertNotIn("gap", spec)

    def test_joined_tables_stay_on_one_side(self):  # verifies: REQ-DATAMODEL-919#CASE-3
        for dim in range(10):
            sql = _wide_schema(1, 11).replace(
                "CREATE TABLE dim_%d (" % dim, "CREATE TABLE dim_%d (region_key int REFERENCES "
                "dim_region (region_key), " % dim)
            spec = graph_from_tables(parse_ddl(
                sql + "CREATE TABLE dim_region (region_key int PRIMARY KEY, name text);"))
            side = {e["dst"]: bool(e.get("flip")) for e in spec["edges"]}
            self.assertEqual(side["dim_region"], side["dim_%d" % dim])
            self.assertEqual(len(set(side.values())), 2)

    def test_each_facts_own_scene_is_spread(self):  # verifies: REQ-DATAMODEL-919#CASE-4
        tables = parse_ddl(_wide_schema(3, 30))
        cut = stars.stars(graph_from_tables(tables), tables, ["fact_0", "fact_1", "fact_2"])
        self.assertEqual([sides.crossings(sides.laid_out(s).elements)[0] for _, s in cut], [0, 0, 0])


class TestLargeSchema(unittest.TestCase):
    """REQ-DATAMODEL-918: a large schema still passes its gates, and each fact gets a scene."""

    def _draw(self, sql, *flags):
        self.out = tempfile.TemporaryDirectory()
        self.addCleanup(self.out.cleanup)
        src = os.path.join(self.out.name, "big.sql")
        with open(src, "w", encoding="utf-8") as fh:
            fh.write(sql)
        self.err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(self.err):
            code = cli.main(["data-model", "--from-ddl", src, "-o", self.out.name, "--cdn", *flags])
        self.assertEqual(code, 0, self.err.getvalue())
        return sorted(n[:-11] for n in os.listdir(self.out.name) if n.endswith(".excalidraw"))

    def test_a_wide_star_is_drawn_with_its_labels(self):  # verifies: REQ-DATAMODEL-918#CASE-1
        self.assertEqual(self._draw(_wide_schema(1, 100)), ["big"])
        with open(os.path.join(self.out.name, "big.excalidraw"), encoding="utf-8") as fh:
            texts = {e.get("text") for e in json.load(fh)["elements"]}
        self.assertLessEqual({"d%d_key" % d for d in range(99)}, texts)

    def test_labels_that_would_meet_are_left_off(self):  # verifies: REQ-DATAMODEL-918#CASE-1
        with mock.patch.object(data_model, "spread_star", lambda spec, _fact: spec):
            spec = graph_from_tables(parse_ddl(_wide_schema(1, 100)))
        self.assertFalse(any("label" in e for e in spec["edges"]))
        self.assertIn("--columns", spec["subtitle"])

    def test_a_small_star_keeps_its_labels(self):  # verifies: REQ-DATAMODEL-918#CASE-1
        spec = graph_from_tables(parse_ddl(_wide_schema(1, 12)))
        self.assertTrue(all(e["label"] for e in spec["edges"]))

    def test_each_fact_of_a_large_schema_gets_its_star(self):  # verifies: REQ-DATAMODEL-918#CASE-2
        self.assertEqual(self._draw(_wide_schema(3, 26)),
                         ["big", "big-fact_0", "big-fact_1", "big-fact_2"])
        self.assertNotIn("WARNING [data-model]", self.err.getvalue())
        with open(os.path.join(self.out.name, "big-fact_1.excalidraw"), encoding="utf-8") as fh:
            ids = {(e.get("customData") or {}).get("id") for e in json.load(fh)["elements"]}
        self.assertEqual(ids - {None}, {"fact_1"} | {"dim_%d" % d for d in range(23)
                                                     if d == 0 or d % 3 == 1})

    def test_a_schema_at_the_limit_is_one_picture(self):  # verifies: REQ-DATAMODEL-918#CASE-2
        self.assertEqual(self._draw(_wide_schema(3, 25)), ["big"])

    def test_a_star_keeps_the_notes_and_reasons_of_its_own_tables(self):  # verifies: REQ-DATAMODEL-918#CASE-3
        sql = _wide_schema(2, 26).replace("d1_key int PRIMARY KEY", "d1_id int PRIMARY KEY")
        sql = sql.replace("dim_1 (d1_key)", "dim_1 (d1_id)")
        tables = parse_ddl(sql)
        spec = graph_from_tables(tables, title="Big")
        found = dict(stars.stars(spec, tables, ["fact_0", "fact_1"]))

        def review(part):
            return ([n["id"] for n in part["nodes"] if "review:" in n["label"]],
                    [row[0] for row in part["glossary"] if row[0].startswith("Review of ")])
        self.assertEqual(review(spec), (["dim_1"], ["Review of dim_1"]))
        self.assertEqual(review(found["fact_1"]), review(spec))
        self.assertEqual(review(found["fact_0"]), ([], []))
        why = [row[0] for row in found["fact_0"]["glossary"] if row[0].startswith("Why ")]
        self.assertIn("Why dim_0 is a dimension", why)
        self.assertFalse(any("dim_1 " in row or "fact_1 " in row for row in why))

    def test_a_star_that_fails_a_gate_is_named_and_the_rest_is_kept(self):  # verifies: REQ-DATAMODEL-918#CASE-4
        real = data_model.scene_from_spec

        def refuse(spec, out_dir, name=None, **kw):
            if name.endswith("fact_1"):
                raise ValueError("a gate said no")
            return real(spec, out_dir, name=name, **kw)
        with mock.patch.object(data_model, "scene_from_spec", refuse):
            self.assertEqual(self._draw(_wide_schema(3, 26)), ["big", "big-fact_0", "big-fact_2"])
        self.assertIn("no diagram of its own for fact_1: a gate said no", self.err.getvalue())


class TestNotesLeaveTheTablesAlone(unittest.TestCase):
    """REQ-DATAMODEL-923: what the review may cost the layout of the tables."""

    # (foreign keys routed round the diagram, crossing pairs) summed over five table orders,
    # measured while each finding was still a node of the graph: never worse again
    LIMITS = {"order_process.sql": (1, 15), "shop_demo.sql": (0, 3), "school": (5, 15)}

    @staticmethod
    def _orders(name):
        tables = parse_ddl(TestCapability._SCHOOL if name == "school" else _read(name))
        yield tables
        for seed in range(1, 5):
            mixed = list(tables)
            random.Random(seed).shuffle(mixed)
            yield mixed

    def test_the_layout_is_no_worse_than_the_limits(self):  # verifies: REQ-DATAMODEL-923#CASE-1
        for name, limit in self.LIMITS.items():
            routed = pairs = 0
            for tables in self._orders(name):
                elements = sides.laid_out(graph_from_tables(tables)).elements
                routed += sum(1 for e in elements if e["type"] == "arrow"
                              and not e["startBinding"] and e["strokeStyle"] != "dashed")
                pairs += sides.crossings(elements)[1]
            self.assertLessEqual(routed, limit[0], name)
            self.assertLessEqual(pairs, limit[1], name)

    def test_a_finding_is_no_node_and_no_edge(self):  # verifies: REQ-DATAMODEL-923#CASE-2
        for name in self.LIMITS:
            tables = next(self._orders(name))
            spec = graph_from_tables(tables)
            with mock.patch.object(data_model, "review_tables", lambda *_: []):
                bare = graph_from_tables(tables)
            self.assertNotEqual(spec["nodes"], bare["nodes"], name)
            self.assertEqual([n["id"] for n in spec["nodes"]], [t.name for t in tables])
            self.assertEqual(sorted((e["src"], e["dst"]) for e in spec["edges"]),
                             sorted((e["src"], e["dst"]) for e in bare["edges"]))

    def test_a_table_with_many_findings_is_still_drawn(self):  # verifies: REQ-DATAMODEL-923#CASE-3
        sql = ("CREATE TABLE dim_shop (shop_id int PRIMARY KEY, shop_name text, city text);"
               "CREATE TABLE fact_visit (shop_id bigint REFERENCES dim_shop (shop_id),"
               " guide_id int REFERENCES dim_guide (guide_id), guest_ids text, amount numeric);")
        tables = parse_ddl(sql)
        issues = [i for i in review_tables(tables, classify_tables(tables))
                  if i.table == "fact_visit"]
        self.assertGreaterEqual(len(issues), 3)
        with tempfile.TemporaryDirectory() as out:
            paths = data_model.scene_from_spec(graph_from_tables(tables), out, name="visits")
            with open(paths[0], encoding="utf-8") as fh:
                texts = [e["text"] for e in json.load(fh)["elements"] if e["type"] == "text"]
        self.assertEqual(sum(t.startswith("Review of fact_visit") for t in texts), len(issues))


class TestCapability(unittest.TestCase):
    """ARCH-DATAMODEL-036: the command draws, reviews and refuses end to end."""

    def _reviewed(self, name):
        """The number of findings the saved scene explains, and the boxes that name one."""
        with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["data-model", "--from-ddl",
                                       os.path.join(DATA, name), "-o", out]), 0)
            with open(os.path.join(out, name.replace(".sql", ".excalidraw")), encoding="utf-8") as fh:
                scene = json.load(fh)
        texts = [e["text"] for e in scene["elements"] if e["type"] == "text"]
        return (sum(t.startswith("Review of ") for t in texts),
                sum(any(line.startswith("review: ") for line in t.split("\n")) for t in texts))

    def test_demo_schema_is_drawn_with_its_four_findings(self):  # verifies: ARCH-DATAMODEL-036#CASE-1
        tables = parse_ddl(_read("shop_demo.sql"))
        named = {i.table for i in review_tables(tables, classify_tables(tables))}
        self.assertEqual(self._reviewed("shop_demo.sql"), (4, len(named)))

    def test_clean_schema_is_drawn_with_no_finding(self):  # verifies: ARCH-DATAMODEL-036#CASE-2
        self.assertEqual(self._reviewed("shop_clean.sql"), (0, 0))

    _SCHOOL = (
        "CREATE TABLE dim_student (student_key serial PRIMARY KEY, student_name varchar(40));"
        "CREATE TABLE dim_course (course_key bigint PRIMARY KEY, title varchar(60));"
        "CREATE TABLE dim_room (room_key serial PRIMARY KEY);"
        "CREATE TABLE dim_flags (flags_key serial PRIMARY KEY, is_online boolean, is_paid boolean);"
        "CREATE TABLE dim_calendar (date_key serial PRIMARY KEY, full_date date);"
        "CREATE TABLE fact_grade (grade_key serial PRIMARY KEY,"
        " student_key int REFERENCES dim_student (student_key),"
        " course_key int REFERENCES dim_course (course_key),"
        " room_key int REFERENCES dim_room (room_key),"
        " flags_key int REFERENCES dim_flags (flags_key), score numeric);"
        "CREATE TABLE fact_budget (budget_key serial PRIMARY KEY, amount numeric, approver_ids text);"
        "CREATE TABLE class_attendance (student_key int REFERENCES dim_student (student_key),"
        " date_key int REFERENCES dim_calendar (date_key));")

    def test_every_new_rules_note_is_drawn_through_all_the_gates(self):  # verifies: ARCH-DATAMODEL-036#CASE-1
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            src = os.path.join(d, "school.sql")
            with open(src, "w", encoding="utf-8") as fh:
                fh.write(self._SCHOOL)
            self.assertEqual(cli.main(["data-model", "--from-ddl", src, "-o", d, "--columns"]), 0)
            with open(os.path.join(d, "school.excalidraw"), encoding="utf-8") as fh:
                texts = [e.get("text", "") for e in json.load(fh)["elements"] if e["type"] == "text"]
        for rule in ("fk-type", "degenerate-dimension", "junk-dimension", "many-to-many", "grain"):
            self.assertTrue(any(t.startswith("Review of ") and rule + ":" in t for t in texts), rule)

    def test_a_notes_link_keeps_off_the_other_tables(self):  # verifies: REQ-EXCALIDRAW-846#CASE-6
        # the link from fact_grade to a note box about its fk-type used to cut 19px off dim_flags.
        # data-model draws no such box any more; any graph description still can.
        tables = parse_ddl(self._SCHOOL)
        spec = graph_from_tables(tables)
        nodes = [dict(n, fill=None, label=n["label"].split("\nreview:")[0]) for n in spec["nodes"]]
        edges = list(spec["edges"])
        for k, issue in enumerate(review_tables(tables, classify_tables(tables))):
            nodes.append({"id": "note-%d" % k, "max_chars": 40,
                          "label": "%s: %s" % (issue.rule, issue.message)})
            edges.append({"src": issue.table, "dst": "note-%d" % k, "dashed": True})
        scene = Scene(seed=1)
        scene.pack(nodes, edges)
        self.assertEqual(scene.check_arrow_crossings(), [])

    def test_unreadable_ddl_exits_non_zero_names_the_file_and_writes_nothing(self):  # verifies: ARCH-DATAMODEL-036#CASE-3
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, "bad.sql"), os.path.join(d, "out")
            os.mkdir(out)
            with open(src, "w", encoding="utf-8") as fh:
                fh.write("CREATE TABLE t AS SELECT 1;")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                code = cli.main(["data-model", "--from-ddl", src, "-o", out])
            self.assertEqual(code, 1)
            self.assertIn("bad.sql", err.getvalue())
            self.assertEqual(os.listdir(out), [])


if __name__ == "__main__":
    unittest.main()
