# implements: ARCH-DATAMODEL-036
"""Tables -> the graph description scene_from_spec() already draws.

This module adds no layout and no renderer: it turns the tables ddl.py parsed into the
coordinate-free graph (one node per table, one edge per foreign-key relationship) that
`scene --from-json` takes, so pack() places it and the gates judge it unchanged.

An edge runs from the table holding the foreign key to the table it references, so a
fact points at its dimensions and the arrow reads "belongs to".
"""

import os
import sys

from . import explain
from . import recipe as recipes
from .classify import classify_tables
from .dbt import read_dbt
from .mapping import mapping_markdown
from .ddl import parse_ddl
from .review import looks_like_warehouse, review_tables
from .roles import parse_roles
from .sides import best_right, laid_out, spread_star
from .stars import SPLIT_ABOVE, stars
from .gates import Gates
from .spec import scene_from_spec


ROLE_COLOURS = {"fact": "blue", "dimension": "green", "bridge": "violet", "unknown": "grey"}


def graph_from_tables(tables, title=None, seed=1, columns=False, overrides=None,
                      lineage=(), warehouse=None):
    """A graph description (a dict for scene_from_spec) for `tables`.

    Several foreign keys from one table to the same target become one edge labelled
    with all their columns, unless the labels would be left out (see _labels_meet); a foreign key to a table the script never defines is left
    out of the graph (it has no node to point at) and is listed by `unresolved_fks`.
    `seed` fixes the hand-drawn look, so one schema always gives the same bytes.

    Each node is coloured by the role classify_tables() gives its table, labelled with
    that role and its confidence, and the glossary holds the reason for every role.
    Every finding of review_tables() is named in its table's box and explained in the glossary;
    it is no node and no edge, so it cannot send a foreign key round the diagram.

    `columns=True` lists each table's columns under its name, marking the PK and FK ones;
    `overrides` is a {table: role} map that replaces the classifier's answer.

    `lineage` is a list of (model, upstream) pairs (dbt's ref()); each is drawn as a dashed
    line labelled "ref" from the model to what it is built from, unless a foreign key
    already joins that pair the same way.

    `warehouse` says whether the review's warehouse rules run; None lets the schema decide
    (see review.looks_like_warehouse). When they do not, the subtitle says so."""
    # implements: REQ-DATAMODEL-901
    # implements: REQ-DATAMODEL-904
    # implements: REQ-DATAMODEL-905
    # implements: REQ-DATAMODEL-907
    # implements: REQ-DATAMODEL-911
    # implements: REQ-DATAMODEL-923
    known = {t.name for t in tables}
    roles = classify_tables(tables, overrides)
    # An arrow carries its key column's name only where two labels cannot meet: with several
    # facts sharing dimensions the arrows cross and their labels pile up, and with columns
    # listed in the boxes the FK lines already name the key.
    named = not columns and sum(c.role == "fact" for c in roles.values()) <= 1
    edges, seen = [], {}
    for table in tables:
        for fk in table.foreign_keys:
            if fk.ref_table not in known or fk.ref_table == table.name:
                continue        # a key to its own table is written in the box, see _label()
            label = ", ".join(fk.columns)
            key = (table.name, fk.ref_table)
            if key in seen:
                if named:
                    seen[key]["label"] += ", " + label
            else:
                seen[key] = {"src": table.name, "dst": fk.ref_table}
                if named:
                    seen[key]["label"] = label
                edges.append(seen[key])
    fk_edges = len(edges)
    drawn = [(a, b) for a, b in lineage if (a, b) not in seen]
    edges += [{"src": a, "dst": b, "dashed": True, "label": "ref"} for a, b in drawn]
    outside = _outside_star(tables, roles, edges)
    if warehouse is None:
        warehouse = looks_like_warehouse(tables, roles)
    issues = review_tables(tables, roles, warehouse)
    broken = {t.name: [i.rule for i in issues if i.table == t.name] for t in tables}
    nodes = [{"id": t.name, "label": _label(t, roles[t.name], columns, broken[t.name]),
              "fill": explain.role_key(roles[t.name].role)} for t in tables]
    used = {c.role for c in roles.values()}
    legend = {explain.role_key(r): col for r, col in ROLE_COLOURS.items() if r in used}
    spec = {"nodes": nodes, "edges": edges, "seed": seed, "roles": legend,
            "glossary": explain.glossary(tables, roles, issues, columns, bool(drawn),
                                         bool(outside),
                                         any(self_keys(t) for t in tables))}
    if outside:
        spec["groups"] = [{"label": explain.OUTSIDE_LABEL, "members": outside}]
    if title:
        spec["title"] = title
    fact_like = _fact_like(spec)

    def arranged():
        return spread_star(spec, fact_like[0]) if len(fact_like) == 1 else spec
    drawing = arranged()
    if named and _labels_meet(drawing):
        named = False
        for edge in edges[:fk_edges]:
            del edge["label"]
        drawing = arranged()            # the columns stood apart for the labels too
    spec = dict(drawing, subtitle=(
        explain.SUBTITLE + ("" if named or columns else explain.SUBTITLE_NO_COLUMNS)
        + (explain.SUBTITLE_LINEAGE if drawn else "")
        + (explain.SUBTITLE_REVIEW if issues else "")
        + ("" if warehouse else "\n" + explain.SKIPPED_RULES)))
    return _flipped(spec, fk_edges, best_right(fact_like, lambda far: _flipped(spec, fk_edges, far)))


def _fact_like(spec):
    """The names of the tables drawn as a fact or a bridge, in schema order."""
    fills = {explain.role_key("fact"), explain.role_key("bridge")}
    return [n["id"] for n in spec["nodes"] if n["fill"] in fills]


def _labels_meet(spec):
    """True when the key names on the arrows of this graph would land on something. A fact
    with some twenty dimensions fans its arrows so steeply that the labels at their middles
    pile up; how many it takes depends on the names, so it is measured on a throwaway
    layout."""
    # implements: REQ-DATAMODEL-918
    scene = laid_out(spec)
    return any(name.startswith('label "') for hit in scene.check_overlaps() for name in hit)


def _outside_star(tables, roles, edges):
    """The names of the tables the rules could not place and nothing joins: no foreign key
    in or out, no ref() line. Drawn as boxes with no arrow they read as forgotten; framed
    together as "outside the star" they read as set aside on purpose, which is what a
    staging model is."""
    # implements: REQ-DATAMODEL-914
    joined = {end for e in edges for end in (e["src"], e["dst"])}
    joined.update(t.name for t in tables if self_keys(t))
    return [t.name for t in tables if roles[t.name].role == "unknown" and t.name not in joined]


def _flipped(spec, fk_edges, right):
    """`spec` with the first `fk_edges` edges (the foreign keys) of every table in `right`
    marked to be laid out on the far side of the dimensions they point at. pack() draws the
    arrow from the table to the dimension all the same; two facts that share dimensions then
    sit one on each side, and their arrows need not cross."""
    # implements: REQ-DATAMODEL-913
    edges = [dict(e, flip=True) if k < fk_edges and e["src"] in right else e
             for k, e in enumerate(spec["edges"])]       # `spec` is never changed
    return dict(spec, edges=edges)


def self_keys(table):
    """The columns of every foreign key of `table` that points back at `table`."""
    return [c for fk in table.foreign_keys if fk.ref_table == table.name for c in fk.columns]


def _label(table, classification, columns, broken):
    """The node text: the name, the role badge, the keys to the table itself (pack() has no
    way to draw a loop), then one line per column when asked."""
    # implements: REQ-DATAMODEL-901
    lines = [table.name, _badge(classification)]
    if table.partitions:
        lines.append(explain.partitions_line(table.partitions))
    if self_keys(table):
        lines.append(explain.self_key_line(self_keys(table)))
    if broken:
        lines.append(explain.review_line(broken))       # before the columns, which may be many
    if columns:
        pk = set(table.primary_key)
        fk = {c for key in table.foreign_keys for c in key.columns}
        lines += [explain.column_line(c.name, c.name in pk, c.name in fk) for c in table.columns]
    return "\n".join(lines)


def _badge(classification):
    """'fact · 92%'; 'fact · set by you' when the roles file chose it; just
    'unknown' when no role earned enough evidence."""
    if classification.overridden:
        return "%s · set by you" % classification.role
    if classification.role == "unknown":
        return "unknown"
    return "%s · %d%%" % (classification.role, round(classification.confidence * 100))


def unresolved_fks(tables):
    """[(table, ForeignKey)] for every foreign key whose target table is not defined."""
    known = {t.name for t in tables}
    return [(t, fk) for t in tables for fk in t.foreign_keys if fk.ref_table not in known]


class DrawOptions(object):
    """How scene_from_ddl() draws and writes; the loose keyword arguments it takes, as one
    value in the manner of PackOptions.

    name: the output basename (default: the input's own name). offline: the viewer's renderer
    (see html_page). svg: also write the .svg. columns: list each table's columns in its node.
    roles_path: a roles file (see roles.parse_roles) that overrides the classification."""

    __slots__ = ("name", "offline", "svg", "columns", "roles_path")
    warehouse = None        # the schema decides which review rules run

    def __init__(self, name=None, offline=None, svg=False, columns=False, roles_path=None):
        self.name, self.offline, self.svg, self.columns = name, offline, svg, columns
        self.roles_path = roles_path


class DbtOptions(DrawOptions):
    """DrawOptions plus the two a dbt project adds. draw_lineage: draw each ref() as a dashed
    "ref" line. mapping_path: also write the source-to-target mapping to that path. mapped:
    one was written when the diagram was first made, for the recipe of a rebuilt one."""

    __slots__ = ("mapping_path", "draw_lineage", "mapped")
    warehouse = True        # dbt builds the tables of a warehouse, whatever they are called

    def __init__(self, mapping_path=None, draw_lineage=False, mapped=False, **drawing):
        DrawOptions.__init__(self, **drawing)
        self.mapping_path, self.draw_lineage = mapping_path, draw_lineage
        self.mapped = mapped or bool(mapping_path)


def _draw(tables, lineage, source, stem, out_dir, opts):
    """Overrides, graph and scene for already-parsed `tables`; `source` names the input in
    an error."""
    overrides = None
    if opts.roles_path:
        with open(opts.roles_path, encoding="utf-8") as fh:
            try:
                overrides = parse_roles(fh.read())
            except ValueError as exc:
                raise ValueError("%s: %s" % (opts.roles_path, exc))
    try:
        spec = graph_from_tables(tables, title=opts.name or stem, columns=opts.columns,
                                 overrides=overrides, lineage=lineage,
                                 warehouse=opts.warehouse)
    except ValueError as exc:
        raise ValueError("%s: %s" % (opts.roles_path or source, exc))
    # the star layout points facts at dimensions on both sides on purpose, so the
    # right-angle advice would only repeat what the layout chose; a schema is as wide as its
    # tables make it and is read by zooming, so its text size is not advised on either, and
    # the node budget does not apply: stars.py is how a large schema is split
    def save(graph, name, recipe):
        return scene_from_spec(graph, out_dir, name=name, offline=opts.offline, svg=opts.svg,
                               recipe=recipe,
                               gates=Gates(advisory="error", orthogonal="off", small_text="off",
                                           oversize="a schema is drawn whole; past %d tables "
                                                    "each fact also has a diagram of its own"
                                                    % SPLIT_ABOVE))
    name = opts.name or stem
    parts = stars(spec, tables, _fact_like(spec))
    recipes.refuse_changed(out_dir, [name] + ["%s-%s" % (name, suffix) for suffix, _star in parts])
    paths = tuple(save(spec, name, _recipe(source, out_dir, opts)))
    for suffix, star in parts:
        try:
            paths += tuple(save(star, "%s-%s" % (name, suffix),
                                {"kind": "part", "part_of": name}))
        except ValueError as exc:       # the whole schema is drawn; a star only adds to it
            print("WARNING [data-model]: no diagram of its own for %s: %s" % (suffix, exc),
                  file=sys.stderr)
    return paths


def _recipe(source, out_dir, opts):
    """What rebuild.py needs to draw `source` again with `opts`. The mapping is only noted:
    a rebuild writes the diagram, never a file somewhere else."""
    # implements: REQ-EXCALIDRAW-867
    dbt = isinstance(opts, DbtOptions)
    more = {"from": "dbt" if dbt else "ddl"}
    if opts.columns:
        more["columns"] = True
    if opts.roles_path:
        roles = recipes.from_source("", opts.roles_path, out_dir)
        more.update({"roles": roles["source"]} if "source" in roles
                    else {"roles_outside": roles["outside"]})
    if dbt and opts.draw_lineage:
        more["lineage"] = True
    if dbt and opts.mapped:
        more["mapping"] = True
    return recipes.from_source("data-model", source, out_dir, **more)


def scene_from_ddl(ddl_path, out_dir=None, **options):
    """Read a DDL file, draw its tables, and save the scene and viewer.

    The output name is `name`, else the file's stem; the directory defaults to the
    file's own. `options` are DrawOptions' fields (name, offline, svg, columns, roles_path);
    an unknown one, such as a dbt-only one, is a TypeError. Returns what scene_from_spec()
    returns, followed by the paths of each fact's own scene when the schema is large (see
    stars.py). Raises ValueError, naming the file at fault, when the DDL or
    the roles file cannot be read or a gate fails."""
    # implements: REQ-DATAMODEL-901
    opts = DrawOptions(**options)
    with open(ddl_path, encoding="utf-8") as fh:
        try:
            tables = parse_ddl(fh.read())
        except ValueError as exc:
            raise ValueError("%s: %s" % (ddl_path, exc))
    stem = os.path.splitext(os.path.basename(ddl_path))[0]
    return _draw(tables, (), ddl_path, stem, out_dir or os.path.dirname(ddl_path) or ".", opts)


def scene_from_dbt(project_dir, out_dir=None, **options):
    """Read a dbt project (see dbt.read_dbt), draw its models, and save the scene.

    Takes the options scene_from_ddl() does, plus `draw_lineage` and `mapping_path` (see
    DbtOptions). The
    output name is `name`, else the project folder's; the directory defaults to the current
    one, never the project itself. `draw_lineage` also draws each ref() as a dashed "ref"
    line; it is off by default because on a real project those lines outnumber the foreign
    keys and bury them. `mapping_path` also writes the source-to-target mapping (see
    mapping.py) there, as UTF-8 Markdown, and only once the scene has passed every gate; its
    path is appended to the returned paths."""
    # implements: REQ-DATAMODEL-907
    # implements: REQ-DATAMODEL-910
    # implements: REQ-DATAMODEL-912
    opts = DbtOptions(**options)
    tables, lineage = read_dbt(project_dir)
    stem = os.path.basename(os.path.abspath(project_dir))
    report = (mapping_markdown(project_dir, title=opts.name or stem)
              if opts.mapping_path else None)
    paths = _draw(tables, lineage if opts.draw_lineage else (), project_dir, stem,
                  out_dir or ".", opts)
    if report is None:
        return paths
    with open(opts.mapping_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(report)
    return tuple(paths) + (opts.mapping_path,)
