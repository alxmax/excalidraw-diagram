"""A way to split a graph past the node budget: which nodes belong in one part.

The nodes that talk to each other most stay together, so few arrows cross from one part
to another. It only says where to cut. Naming the parts, and dropping what a reader does
not need, stays with the author (references/levels.md).
"""
from .checks import NODE_BUDGET


def parts(nodes, edges, groups=(), limit=NODE_BUDGET):
    """[[node id]]: every node once, at most `limit` in a part, in the order given.

    A group that fits starts as one part. Then the two parts with the most arrows between
    them for their size are joined, until no joined pair fits. Parts no arrow joins are
    put together last, so a loose node is not a part of its own."""
    # implements: REQ-EXCALIDRAW-865
    ids = [str(n["id"]) for n in nodes]
    held, home = {}, {}                         # part number -> its ids; id -> part number
    for group in groups or ():
        members = [m for m in dict.fromkeys(map(str, group.get("members") or ()))
                   if m not in home]
        if 1 < len(members) <= limit:
            held[len(held)] = members
            home.update(dict.fromkeys(members, len(held) - 1))
    for nid in ids:
        if nid not in home:
            home[nid] = len(held)
            held[home[nid]] = [nid]
    between = {}                                # (part, part) -> arrows from one to the other
    for edge in edges:
        pair = tuple(sorted((home[str(edge["src"])], home[str(edge["dst"])])))
        if pair[0] != pair[1]:
            between[pair] = between.get(pair, 0) + 1
    while True:
        fits = [(-n / (len(held[a]) * len(held[b])), a, b) for (a, b), n in between.items()
                if len(held[a]) + len(held[b]) <= limit]
        if not fits:
            break
        _score, a, b = min(fits)
        held[a] += held.pop(b)
        joined = {}
        for pair, n in between.items():
            pair = tuple(sorted(a if part == b else part for part in pair))
            if pair[0] != pair[1]:
                joined[pair] = joined.get(pair, 0) + n
        between = joined
    linked = {part for pair in between for part in pair}
    loose = None
    for part in [p for p in sorted(held) if p not in linked]:
        if loose is not None and len(held[loose]) + len(held[part]) <= limit:
            held[loose] += held.pop(part)
        else:
            loose = part
    order = {nid: k for k, nid in enumerate(ids)}
    return sorted((sorted(part, key=order.get) for part in held.values()),
                  key=lambda part: order[part[0]])


def advice(nodes, edges, groups=()):
    """The sentence a refusal ends with: the parts, and how many arrows cross between them."""
    # implements: REQ-EXCALIDRAW-865
    found = parts(nodes, edges, groups)
    home = {nid: k for k, part in enumerate(found) for nid in part}
    crossing = sum(home[str(e["src"])] != home[str(e["dst"])] for e in edges)
    text = "One way to split it, by who talks to whom: %s. Arrows between parts: %d." % (
        "; ".join("part %d (%d nodes): %s" % (k, len(part), ", ".join(part))
                  for k, part in enumerate(found, 1)), crossing)
    if len(found) > NODE_BUDGET:
        text += " The overview would hold %d boxes, so join parts under a level above." % len(found)
    return text
