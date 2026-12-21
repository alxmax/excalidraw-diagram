"""Which side of its dimensions each fact is drawn on: the search that data_model.py asks.

pack() lays a flipped edge's source on the far side of its target, so every fact-like
table is either left of the dimensions it shares or right of them. Which tables go right
decides how many arrows cross, and the answer depends on the whole graph, so it is
measured rather than guessed: each candidate assignment is packed on a throwaway Scene and
its connectors counted.

Alternating sides (every second table on the right) is the baseline, which is right for two
facts. The search never returns an assignment worse than it, and the same schema always
gives the same answer.
"""

from .geometry import segments_cross
from .pack import PackOptions
from .scene import Scene

FACTS_MAX = 8       # most fact-like tables whose sides are searched: 2^7 = 128 layouts
GAP = PackOptions().gap_major    # px between two columns unless a star needs more
GAPS = (1, 2, 4, 8, 16, 32)      # the multiples of it that spread_star() tries
WORK_MAX = 40000    # most layouts x edges^2 a search may cost: 1 to 3 seconds of packing


def _lines(elements):
    """Each connector as its list of segments ((x1, y1), (x2, y2)): arrows and plain lines."""
    out = []
    for el in elements:
        pts = el.get("points") or ()
        if el.get("type") in ("arrow", "line") and len(pts) >= 2:
            xy = [(el["x"] + p[0], el["y"] + p[1]) for p in pts]
            out.append((el.get("type") == "line" or not el.get("startBinding"),
                        list(zip(xy, xy[1:]))))
    return out


def crossings(elements):
    """(routed, pairs): how many connectors are routed round the diagram instead of drawn
    straight, and how many pairs of connectors cross, in a scene's elements."""
    lines = _lines(elements)
    pairs = sum(1 for i in range(len(lines)) for j in range(i + 1, len(lines))
                if any(segments_cross(a, b) for a in lines[i][1] for b in lines[j][1]))
    return sum(1 for routed, _ in lines if routed), pairs


def laid_out(spec):
    """A throwaway Scene holding the graph of `spec` and nothing else, to be measured."""
    scene = Scene(seed=spec.get("seed"), roles=spec.get("roles") or {})
    scene.pack(spec["nodes"], spec["edges"], groups=spec.get("groups") or (),
               options=PackOptions(gap_major=spec.get("gap", GAP)))
    return scene


def _cost(spec):
    """The crossings of `spec` packed on its own: routed connectors first, because one that
    loops round the diagram is worse than a crossing, then crossing pairs."""
    return crossings(laid_out(spec).elements)


def best_right(fact_like, spec_for):
    """The set of `fact_like` names to draw on the far side.

    `spec_for(right)` is the graph description when the names in `right` are on the far
    side. Every assignment is tried when there are at most FACTS_MAX tables and the search
    stays under WORK_MAX; the first one stays on the left, because a mirrored layout costs
    the same. The alternating assignment wins any tie, and beyond either limit it is the
    answer: the layouts to try grow as 2^n and each costs about edges^2, and a search that
    never finishes is worse than a layout that is merely good. The limits count work, not
    seconds, so the same schema gives the same picture on every machine."""
    # implements: REQ-DATAMODEL-913
    alternating = set(fact_like[1::2])
    free = fact_like[1:]
    if not free or len(fact_like) > FACTS_MAX:
        return alternating
    baseline = spec_for(alternating)
    if (1 << len(free)) * len(baseline["edges"]) ** 2 > WORK_MAX:
        return alternating
    best, found = _cost(baseline), alternating
    for mask in range(1 << len(free)):
        right = {name for k, name in enumerate(free) if mask >> k & 1}
        if right == alternating:
            continue
        cost = _cost(spec_for(right))
        if cost < best:
            best, found = cost, right
    return found


def spread_star(spec, fact):
    """`spec`, a graph with the single fact-like table `fact`, with its arrows kept straight.

    One column of dimensions makes the arrows to its ends so steep that they would cut the
    boxes beside their target, and pack() sends them round the diagram. So half of the
    dimensions go on the other side of the fact, and the columns move apart until no arrow
    is routed. A star that needs neither is returned as it is."""
    # implements: REQ-DATAMODEL-919
    cost, best = _cost(spec), spec
    if not cost[0]:
        return spec
    halved = _halved(spec, fact)
    # An arrow clears its target's neighbours at a slope of about 1, so a gap far under half
    # the height of a side cannot do; such a layout, all detours, is also the slow one to try.
    least = 20 * sum(fact in (e["src"], e["dst"]) for e in spec["edges"]) / 2
    for times in [t for t in GAPS if GAP * t >= least] or GAPS[-1:]:
        wider = dict(halved, gap=GAP * times)
        found = _cost(wider)
        if found < cost:
            cost, best = found, wider
        if not found[0]:
            break
    return best


def _halved(spec, fact):
    """`spec` with about half of what `fact` points at laid out on its other side. Tables
    joined to each other, and a table and its review notes, stay on one side."""
    joined = {}
    for edge in spec["edges"]:
        if fact not in (edge["src"], edge["dst"]):
            joined.setdefault(edge["src"], []).append(edge["dst"])
            joined.setdefault(edge["dst"], []).append(edge["src"])
    placed, size = {}, [0, 0]
    for edge in spec["edges"]:
        start = edge["dst"] if edge["src"] == fact else edge["src"]
        if start in placed or fact not in (edge["src"], edge["dst"]):
            continue
        side, todo = int(size[1] < size[0]), [start]
        while todo:
            name = todo.pop()
            if name not in placed:
                placed[name] = side
                size[side] += 1
                todo += joined.get(name, ())
    return dict(spec, edges=[
        dict(e, flip=True) if placed.get(e["dst"] if e["src"] == fact else e["src"]) else e
        for e in spec["edges"]])
