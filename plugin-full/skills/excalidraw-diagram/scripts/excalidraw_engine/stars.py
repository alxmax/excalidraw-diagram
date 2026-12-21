# implements: REQ-DATAMODEL-918
"""One diagram per fact, cut out of the diagram of a large schema.

Past SPLIT_ABOVE tables a single picture shows that a schema is big and little else, so
each fact-like table also gets a scene of its own: the table, everything its foreign keys
reach, and their review notes. A star is cut from the finished graph description rather than
built from fewer tables, so a table keeps the role and the notes the whole schema gave it.
"""

import re

from .sides import spread_star

SPLIT_ABOVE = 25        # tables one picture holds before each fact gets its own


def stars(spec, tables, fact_like, note_key):
    """[(file suffix, graph description)], one per name in `fact_like`; [] for a schema of
    at most SPLIT_ABOVE tables, or one with a single fact, whose star is the whole picture."""
    if len(tables) <= SPLIT_ABOVE or len(fact_like) < 2:
        return []
    out, taken = [], set()
    for fact in fact_like:
        suffix = re.sub(r"[^\w.-]+", "_", fact)
        while suffix.lower() in taken:          # file names that differ only by case are one file
            suffix += "_"
        taken.add(suffix.lower())
        out.append((suffix, _star(spec, tables, fact, note_key)))
    return out


def _reached(tables, start):
    """`start` and every table its foreign keys lead to, directly or through another."""
    by_name, seen, todo = {t.name: t for t in tables}, set(), [start]
    while todo:
        name = todo.pop()
        if name in by_name and name not in seen:
            seen.add(name)
            todo += [fk.ref_table for fk in by_name[name].foreign_keys]
    return seen


def _star(spec, tables, fact, note_key):
    """The part of `spec` around `fact`. A glossary row that explains one table ("Why x is")
    goes with its table; every other row defines a term and stays."""
    keep = _reached(tables, fact)
    notes = {n["id"] for n in spec["nodes"] if n["fill"] == note_key}
    keep |= {e["dst"] for e in spec["edges"] if e["dst"] in notes and e["src"] in keep}
    nodes = [n for n in spec["nodes"] if n["id"] in keep]
    fills = {n["fill"] for n in nodes}
    gone = tuple("Why %s is " % t.name for t in tables if t.name not in keep)
    part = dict(spec, nodes=nodes,
                edges=[{k: v for k, v in e.items() if k != "flip"} for e in spec["edges"]
                       if e["src"] in keep and e["dst"] in keep],
                roles={k: v for k, v in spec["roles"].items() if k in fills},
                glossary=[row for row in spec["glossary"] if not row[0].startswith(gone or ("\0",))])
    part.pop("groups", None)            # the frame holds only tables nothing joins
    part["title"] = "%s: %s" % (spec["title"], fact) if spec.get("title") else fact
    return spread_star(part, fact)
