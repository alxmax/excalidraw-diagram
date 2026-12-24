# implements: REQ-EXCALIDRAW-865
"""A system too large for one picture, as an overview and the diagrams it opens.

A node's `details` is a graph description of its own. Each becomes a scene beside the
overview, its node links to it, and it links back. A detail may carry details too, so a
part that outgrows the node budget is split the same way.
"""

import re
from urllib.parse import quote

# What a detail takes from the diagram above it unless it says otherwise, so one system
# looks like one system. Roles come too: a colour must not change its meaning on the way.
_LOOK = ("seed", "accent", "edge_style", "purpose", "date")
_SCHEME = re.compile(r"[a-z][a-z0-9+.-]*:", re.I)


def link_ok(href):
    """Whether a click may follow `href`: a file beside the page, a web or a mail address.
    Any other scheme can run code, so it is not a link. Nor is one with a control character:
    a browser drops it, and "java\\nscript:" becomes a scheme again."""
    if not isinstance(href, str) or not href.strip() or min(href) < " ":
        return False
    href = href.strip()
    return not _SCHEME.match(href) or href.lower().startswith(("http:", "https:", "mailto:"))


def suffixes(names, before="", taken=None):
    """[(name, file name part)], every `before` + part distinct and added to `taken`: file
    names that differ only by case are one file on some systems."""
    out, taken = [], set() if taken is None else taken
    for name in names:
        part = re.sub(r"[^\w.-]+", "_", name)
        while (before + part).lower() in taken:
            part += "_"
        taken.add((before + part).lower())
        out.append((name, part))
    return out


class Level(object):
    """One diagram of the set: its file name, its description, the {node id: href} its
    nodes open, and `back`, the (href, title) of the diagram above it or None."""

    __slots__ = ("name", "spec", "links", "back")

    def __init__(self, name, spec, links, back):
        self.name, self.spec, self.links, self.back = name, spec, links, back


def _page(name):
    return quote(name + ".html")


def _detail(spec, node, graph, roles):
    """`graph` with the look and the title it takes from `spec` and `node`, and with those
    of the `roles` above it that its own nodes use."""
    child = {k: spec[k] for k in _LOOK if k in spec}
    if "purpose" in graph:              # one of its own, with its own date
        child.pop("date", None)
    child.update(graph)
    fills = {str(n.get("fill")) for n in graph["nodes"]}
    used = {k: v for k, v in roles.items() if k in fills}
    used.update(graph.get("roles") or {})
    if used:
        child["roles"] = used
    label = " ".join(str(node.get("label") or node["id"]).split())
    child.setdefault("title", "%s: %s" % (spec["title"], label) if spec.get("title") else label)
    return child


def levels(spec, name, where, check, back=None, taken=None, roles=None):
    """[Level]: `spec`, then every diagram its `details` open, depth first. `check(graph,
    where)` raises ValueError on a malformed description and returns its nodes. `taken` holds
    the file names of the whole set: "a" > "b-c" and "a-b" > "c" would both be a-b-c.
    `roles` holds every colour named on the way down, also those this diagram does not use."""
    taken = {name.lower()} if taken is None else taken
    by_id = {str(n.get("id")): n for n in check(spec, where)}
    links = {}
    for nid, node in by_id.items():
        if node.get("link") is not None:
            if not link_ok(node["link"]):
                raise ValueError("%s: node %r: %r is not a file name, a web or a mail address"
                                 % (where, nid, node["link"]))
            links[nid] = node["link"].strip()
    details = spec.get("details") or {}
    if not isinstance(details, dict):
        raise ValueError("%s: 'details' must be an object of node id: graph" % where)
    roles = dict(roles or {}, **(spec.get("roles") or {}))
    out = [Level(name, spec, links, back)]
    parts = suffixes((str((g.get("name") if isinstance(g, dict) else None) or nid)
                      for nid, g in details.items()), name + "-", taken)
    for (nid, graph), (_label, part) in zip(details.items(), parts):
        here = "%s: details[%r]" % (where, nid)
        if nid not in by_id:
            raise ValueError("%s is not a node of the diagram it details" % here)
        if nid in links:
            raise ValueError("%s: its node already has a link; a node opens one thing" % here)
        check(graph, here)
        links[nid] = _page("%s-%s" % (name, part))
        out += levels(_detail(spec, by_id[nid], graph, roles), "%s-%s" % (name, part), here,
                      check, back=(_page(name), spec.get("title") or name), taken=taken,
                      roles=roles)
    return out
