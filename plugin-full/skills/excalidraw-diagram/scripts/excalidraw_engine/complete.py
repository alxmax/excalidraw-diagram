"""Is everything pack() was given in the drawing?

The gates judge how a diagram looks, so a diagram that lacks a relation passes every one of
them. left_out() compares the description with the elements that were drawn. It reads the
elements, not pack()'s own bookkeeping: a step that skips an edge cannot also vouch for it.
"""

from .annotate import numbered_text

_TOUCH = 1.0        # px: how far from a border a connector's end may be and still meet it
_FRAME_PAD = 60.0   # px: a frame further than this from its members is another group's


def _flat(text):
    """`text` without whitespace, so a wrapped label equals the one that was asked for."""
    return "".join(str(text).split())


def _box(scene, sid):
    x, y, w, h = scene._geom[sid][:4]
    return x, y, x + w, y + h


def _meets(box, point):
    """True when `point` lies on the border of `box`."""
    x0, y0, x1, y1 = box
    px, py = point
    near = x0 - _TOUCH <= px <= x1 + _TOUCH and y0 - _TOUCH <= py <= y1 + _TOUCH
    inside = x0 + _TOUCH < px < x1 - _TOUCH and y0 + _TOUCH < py < y1 - _TOUCH
    return near and not inside


def _joined(el, boxes):
    """({source ids}, {target ids}) one connector may join: what it is bound to, else every
    box its ends touch. Two boxes that overlap are both touched; the overlap gate names them."""
    if el.get("startBinding") and el.get("endBinding"):
        return {el["startBinding"]["elementId"]}, {el["endBinding"]["elementId"]}
    ends = [(el["x"] + p[0], el["y"] + p[1]) for p in (el["points"][0], el["points"][-1])]
    return tuple({sid for sid, box in boxes.items() if _meets(box, end)} for end in ends)


def _framed(rects, members):
    """True when one of `rects` is drawn closely around all the `members` boxes."""
    edges = list(zip(*members))
    want = min(edges[0]), min(edges[1]), max(edges[2]), max(edges[3])
    return any(0 <= want[0] - x0 <= _FRAME_PAD and 0 <= want[1] - y0 <= _FRAME_PAD
               and 0 <= x1 - want[2] <= _FRAME_PAD and 0 <= y1 - want[3] <= _FRAME_PAD
               for x0, y0, x1, y1 in rects)


def left_out(scene, elements, placed, nodes, edges, groups):
    """[description] of every node, edge and group asked for that `elements` does not show,
    its label included. `placed` maps a node's id to its scene id."""
    # implements: REQ-EXCALIDRAW-863
    drawn = {el["id"] for el in elements}
    texts = {_flat(el["text"]) for el in elements if el["type"] == "text"}
    boxes = {sid: _box(scene, sid) for sid in placed.values() if sid in drawn}
    # the connectors that fit one pair only are claimed first
    joins = sorted((_joined(el, boxes) for el in elements if el["type"] == "arrow"),
                   key=lambda ends: len(ends[0]) * len(ends[1]))
    rects = [(el["x"], el["y"], el["x"] + el["width"], el["y"] + el["height"])
             for el in elements if el["type"] == "rectangle" and el["id"] not in boxes]
    lost = []
    for node in nodes:
        nid = str(node["id"])
        label = str(node.get("label", nid))
        if node.get("step"):
            label = numbered_text(int(node["step"]), label)
        if placed.get(nid) not in boxes:
            lost.append("node %r" % nid)
        elif any(t and _flat(t) not in texts for t in (label, node.get("sublabel"))):
            lost.append("the text of node %r" % nid)
    for edge in edges:
        src, dst = str(edge["src"]), str(edge["dst"])
        found = next((j for j in joins if placed.get(src) in j[0] and placed.get(dst) in j[1]),
                     None)
        if found is None:
            lost.append("edge %r -> %r" % (src, dst))
            continue
        joins.remove(found)         # two edges between one pair need two connectors
        if edge.get("label") and _flat(edge["label"]) not in texts:
            lost.append("the label of edge %r -> %r" % (src, dst))
    for group in groups:
        members = [boxes[placed[str(m)]] for m in group["members"]
                   if placed.get(str(m)) in boxes]
        label = group.get("label")
        if not members or not _framed(rects, members) or (label and _flat(label) not in texts):
            lost.append("group %r" % label)
    return lost
