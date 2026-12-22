"""The words that let a stranger read a data-model diagram.

Someone who has never met a star schema, or this repository, should not need to look
anything up: every colour has a plain sentence in the legend, every term the
picture uses is defined in the glossary in everyday words, and every table says why it was
given its role. Only the terms that actually appear on the diagram are defined, so a small
schema gets a small glossary.

Nothing here decides anything. data_model.py decides what is drawn; this module only says
what it means.
"""

ROLE_MEANING = {
    "fact": "events and measurements: what happened and how much",
    "dimension": "the context of an event: who, what, when, where",
    "bridge": "links two tables that relate many-to-many",
    "unknown": "the rules could not decide this one",
}
OUTSIDE_LABEL = "outside the star"

ROLE_PHRASE = {"fact": "a fact table", "dimension": "a dimension", "bridge": "a bridge",
               "unknown": "unknown"}

SUBTITLE = ("How to read: every box is a table; an arrow from A to B means A holds a key "
            "that points at B. Colour shows each table's role.")
SUBTITLE_NO_COLUMNS = " Add --columns to see which column joins each pair."
SUBTITLE_REVIEW = (" A line starting with \"review:\" names a modelling problem of its table; "
                   "the glossary explains it.")
SKIPPED_RULES = ("Data-warehouse checks skipped (surrogate-key, snowflake, scd2, "
                 "conformed-dimension): nothing here looks like a data warehouse. "
                 "To run them, name a fact or dimension table in a roles file.")
SUBTITLE_LINEAGE = " Dashed lines labelled ref: the model reads from the one they point to."

_ROLE_TERM = {
    "fact": ("Fact table", "records events and measurements: one row per thing that happened, "
                           "with the numbers worth adding up"),
    "dimension": ("Dimension", "describes the context of events (who, what, when, where); "
                               "fact tables point at it"),
    "bridge": ("Bridge table", "sits between two tables that relate many-to-many, holding "
                               "only their keys"),
    "unknown": ("Unknown", "the rules found too little evidence to call it a fact or a "
                           "dimension; a roles file can settle it"),
}
_RULE_TERM = {
    "grain": ("Grain", "what one row of a fact table stands for; every other choice follows "
                       "from it, so it must be clear"),
    "surrogate-key": ("Surrogate key", "an artificial key (a *_key column) that never changes, "
                                       "instead of an id borrowed from the source system"),
    "scd2": ("SCD type 2", "keeping every old version of a row, with valid_from and valid_to, "
                           "instead of overwriting it, so history is not lost"),
    "orphan-fk": ("Orphan key", "a foreign key that points at a table or column that does "
                                "not exist"),
    "snowflake": ("Snowflake", "a dimension split into sub-tables; usually simpler folded "
                               "back into one table"),
    "fk-type": ("Key type mismatch", "a foreign key declared with a different type from the "
                                     "key it points at, so every join has to convert values"),
    "degenerate-dimension": ("Degenerate dimension", "a key that describes nothing else; it is "
                                                     "kept in the fact table, not in a table of "
                                                     "its own"),
    "junk-dimension": ("Junk dimension", "one table holding the many yes/no flags of a fact, "
                                         "with a row for each combination that occurs"),
    "conformed-dimension": ("Conformed dimension", "a dimension two fact tables share, which is "
                                                   "what lets their numbers be read side by "
                                                   "side"),
    "many-to-many": ("Many-to-many", "each row of one table can match several rows of another "
                                     "and the other way round; it is kept in a separate table with one row for "
                                     "each matching pair"),
}


def role_key(role):
    """The legend text, which is also the colour alias, for a role: its name and meaning."""
    # implements: REQ-DATAMODEL-911
    return "%s — %s" % (role, ROLE_MEANING[role])


def review_line(rules):
    """The line in a table's box that names the rules it breaks, each once."""
    return "review: %s" % ", ".join(dict.fromkeys(rules))


def review_term(table):
    """The glossary term of what the review found on one table."""
    return "Review of %s" % table


def column_line(name, primary, foreign):
    """One column of a node: the words PK and FK ahead of a key column's name."""
    marks = (["PK"] if primary else []) + (["FK"] if foreign else [])
    return " ".join(marks + [name])


def self_key_line(names):
    """The line in a table's box for its keys that point back at the same table."""
    return "points at itself: %s" % ", ".join(names)


def partitions_line(count):
    """The line in a table's box for the pieces it is stored in."""
    return "in %d partition%s" % (count, "" if count == 1 else "s")


def glossary(tables, roles, issues, columns, lineage_drawn, outside=False, self_keys=False):
    """[[term, meaning]] for everything the diagram shows, each of the review's findings, then
    why each table has its role.

    `roles` is classify_tables()'s map; `issues` the review's findings; `outside` is True when
    a frame of unplaced tables is drawn, `self_keys` when a table points at itself. Plain words: no
    term is explained with another one that is not defined here."""
    # implements: REQ-DATAMODEL-911
    used = [r for r in ("fact", "dimension", "bridge", "unknown")
            if any(c.role == r for c in roles.values())]
    rows = [["Arrow", "an arrow from table A to table B means A holds a key that points at "
                      "a row of B"]]
    if self_keys:
        rows.append(["Points at itself", "a key that names another row of the same table, such as "
                                         "an employee's manager; no arrow is drawn for it"])
    if any(t.partitions for t in tables):
        rows.append(["In N partitions", "one table that the database stores in N pieces, such as "
                                        "one for each month; it is drawn once"])
    rows += [list(_ROLE_TERM[r]) for r in used]
    if columns:
        rows += [["PK (primary key)", "the column that identifies one row of its own table"],
                 ["FK (foreign key)", "a column holding another table's key: it is what the "
                                      "arrows follow"]]
    if any(c.role != "unknown" and not c.overridden for c in roles.values()):
        rows.append(["NN%", "how sure the role is: the lead over the next-best role, times how "
                            "much evidence there is"])
    if any(c.overridden for c in roles.values()):
        rows.append(["set by you", "the role came from your roles file, not from the rules"])
    seen = []
    for issue in issues:
        if issue.rule not in seen:
            seen.append(issue.rule)
    rows += [list(_RULE_TERM[r]) for r in seen]
    if outside:
        rows.append(["Outside the star", "tables the rules could not place and that no key joins, "
                                         "such as raw or staging tables; framed so they are not "
                                         "mistaken for a missing link"])
    if lineage_drawn:
        rows.append(["ref", "a dbt model reads from the model the dashed line points to"])
    rows += [[review_term(i.table), "%s: %s" % (i.rule, i.message)] for i in issues]
    rows += [["Why %s is %s" % (t.name, ROLE_PHRASE[roles[t.name].role]), roles[t.name].reason]
             for t in tables]
    return rows
