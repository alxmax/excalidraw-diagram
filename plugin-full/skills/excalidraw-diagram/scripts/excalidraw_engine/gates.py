"""What a check's hits mean at save(): which gates refuse the file, which only
warn, and the one moment the scene becomes two files on disk."""

import collections
import json
import os
import sys

from . import recipe as recipes
from .svg import scene_svg
from .viewer import html_page

_MODES = ("error", "warn", "off")

_Gate = collections.namedtuple("_Gate", "name check detail problem remedy")

# One row per gate, in the order save() runs them. `detail` renders the check's
# hits into the text both the raised error and the printed warning embed. A new
# gate is a row here, not another block in save().
_GATES = (
    _Gate("overlap", "check_overlaps",
          lambda hits: "; ".join(f"'{a}' overlaps '{b}'" for a, b in hits),
          "overlapping shape(s): ",
          ". Move the coordinates apart, wrap a grouping shape with container=True, "
          "or pass Gates(overlap='off') if intentional."),
    _Gate("short_arrows", "check_short_arrows",
          lambda hits: "; ".join(f"'{a}'->'{b}' ({ln:g}px)" for a, b, ln in hits),
          "arrow(s) too short to render as a visible line (only the label would "
          "show): ",
          ". Move the shapes farther apart (~60px+ of clear space), or pass "
          "Gates(short_arrows='off') if intentional."),
    _Gate("crossing", "check_arrow_crossings",
          lambda hits: "; ".join(sorted({f"{a}->{b} crosses '{c}'" for a, b, c in hits})),
          "arrow(s) run through an unrelated box: ",
          ". Reroute with route_under()/path(), or move the box."),
    _Gate("legend", "check_legend_coverage",
          lambda hits: ", ".join(hits),
          "fill colour(s) used but missing from the legend: ",
          ". Add a legend() entry for each, or recolour the box to a legended colour."),
    _Gate("overflow", "check_text_overflow",
          lambda hits: "; ".join(f"'{lab}' (text {tw}px in {cw}px box)"
                                 for lab, tw, cw, _th, _ch in hits),
          "bound text overflows its box: ",
          ". Widen the box, or wrap the label with fit_text()."),
    _Gate("text_overlap", "check_text_overlaps",
          lambda hits: "; ".join(f"'{a}' overlaps '{b}'" for a, b in hits),
          "free text label(s) overlap: ",
          ". Move the caption or heading apart."),
    _Gate("label_fit", "check_arrow_label_fit",
          lambda hits: "; ".join(f"'{lab}' ({stub:g}px line each side)"
                                 for lab, stub in hits),
          "arrow label(s) too wide for their connector (the label crowds the "
          "arrowheads or spills onto the boxes): ",
          ". Widen the gap between the shapes, or shorten or wrap the label."),
    # the four design gates: advice, not defects, except node_budget, which refuses
    _Gate("focus", "check_focus",
          lambda hits: "; ".join(
              f"{n} accent-coloured shapes ({', '.join(str(x) for x in names[:4])})"
              if kind == "accent" else f"{n} role fills ({', '.join(names)})"
              for kind, n, names in hits),
          "colour no longer points anywhere: ",
          ". Keep the accent for the headline path and at most 2 focal nodes, paint "
          "the rest neutral grey, and use at most 4 role colours the legend explains."),
    _Gate("node_budget", "check_node_budget",
          lambda hits: "; ".join(f"{region} holds {n} nodes" for region, n in hits),
          "region(s) past the node budget, 12 in a region and 40 in a file: ",
          ". Split it into levels: an overview with one box per part, and a diagram of "
          "its own per part, which its box opens. In graph.json put a part's graph in "
          "'details'; in a generator save one Scene per part and join them with link(). "
          "See references/levels.md. To keep this one whole, write down why: "
          "Gates.strict(oversize='...'), or 'oversize' in graph.json."),
    _Gate("orthogonal", "check_orthogonal_arrows",
          lambda hits: "; ".join(sorted({f"'{a}'->'{b}'" for a, b in hits})),
          "diagonal connector(s): ",
          ". Draw them square with arrow(..., elbow=True), or "
          "PackOptions(edge_style='orthogonal') in pack()."),
    _Gate("small_text", "check_small_text",
          lambda hits: "; ".join(f"{name}: {size:g}px text shows at {shown:g}px, "
                                 f"{need}px would read" for name, size, shown, need in hits),
          "text too small once the region fits a screen: ",
          ". Enlarge the text and its boxes but not the gaps, or shape the region "
          "like a screen, wider than tall."),
)
_NAMES = tuple(g.name for g in _GATES)
_HARD = ("overlap", "short_arrows")
_DESIGN = ("focus", "node_budget", "orthogonal", "small_text")


class Gates(object):
    """How save() treats each check's hits: "error" raises, "warn" prints to
    stderr, "off" ignores.

    The two hard gates — overlap and short_arrows — are real defects and default
    to "error". The five advisory gates default to "warn". Three design gates —
    focus, orthogonal, small_text — give advice: they default to "warn" and strict()
    leaves them there. Name any gate to set it alone:
    Gates(crossing="error"), Gates(overlap="off"), Gates(orthogonal="error").

    The fourth design gate, node_budget, is always "error": a picture past it is not
    read, and splitting it is the fix. `oversize` is the way past it, a sentence saying
    why this one stays whole. The gate then warns, and the sentence is kept in the file."""

    def __init__(self, advisory="warn", hard="error", design="warn", oversize=None,
                 **per_gate):
        # implements: REQ-EXCALIDRAW-860, REQ-EXCALIDRAW-866
        unknown = set(per_gate) - set(_NAMES)
        if unknown:
            raise ValueError("unknown gate(s) %s; the gates are %s"
                             % (sorted(unknown), ", ".join(_NAMES)))
        if oversize is not None and not (isinstance(oversize, str) and oversize.strip()):
            raise ValueError("oversize must say why the diagram stays whole, not %r" % (oversize,))
        self.oversize = oversize.strip() if oversize else None
        self.modes = {n: hard if n in _HARD else design if n in _DESIGN else advisory
                      for n in _NAMES}
        self.modes["node_budget"] = "warn" if self.oversize else "error"
        self.modes.update(per_gate)
        for name, mode in self.modes.items():
            if mode not in _MODES:
                raise ValueError("gate %s must be one of %s, not %r"
                                 % (name, ", ".join(_MODES), mode))
        budget = self.modes["node_budget"]
        if budget == "off" or (budget == "warn" and not self.oversize):
            raise ValueError("node_budget is passed with a reason, not switched off: "
                             "Gates(oversize='why this diagram stays whole')")

    @classmethod
    def strict(cls, oversize=None):
        """Every defect gate at "error" — a ship-quality diagram. Three design gates
        keep warning: they advise on hierarchy. `oversize` is the constructor's."""
        return cls(advisory="error", oversize=oversize)


class GatesMixin(object):
    """The save() contract."""

    def save(self, basename, out_dir=".", gates=None, offline=None, svg=False):
        """Run the gates, then write <basename>.excalidraw + <basename>.html into
        `out_dir` and return both paths. Refuses a second call: one scene, one
        save() — stack more views as regions of the same scene instead. The viewer
        carries its own renderer unless `offline=False` asks for the CDN one.
        `svg=True` also writes <basename>.svg and returns it as a third path."""
        # implements: REQ-EXCALIDRAW-845  # implements: REQ-EXCALIDRAW-846
        # implements: REQ-EXCALIDRAW-847
        if self._saved:
            raise RuntimeError(
                "save() already called on this Scene — one scene, one save(). "
                "Stack additional views as labelled regions in the same scene "
                "(use bounds() to start the next region below the previous one).")
        self._judge(gates or Gates())
        return self._write(basename, out_dir, offline, svg)

    def _judge(self, gates, warn=True):
        """Run every gate; raise on the first refusal and, with `warn`, print the rest.
        Writes nothing, so a set of diagrams can be judged before any of it is on disk."""
        modes = gates.modes
        for gate in _GATES:
            mode = modes[gate.name]
            hits = getattr(self, gate.check)() if mode != "off" else []
            if not hits:
                continue
            if mode == "error":
                advice = " " + self._split_advice() \
                    if gate.name == "node_budget" and self._split_advice else ""
                raise ValueError(f"{len(hits)} {gate.problem}{gate.detail(hits)}"
                                 f"{gate.remedy}{advice}")
            if gate.name == "node_budget":
                # on an element, because an editor drops the top-level keys it does not know
                el = next((e for e in self.elements if e.get("customData")), self.elements[0])
                el["customData"] = dict(el.get("customData") or {}, oversize=gates.oversize)
            if warn:
                print(f"WARNING [{gate.name}]: {gate.problem}{gate.detail(hits)}",
                      file=sys.stderr)

    def _write(self, basename, out_dir, offline=None, svg=False):
        """Write <basename>.excalidraw + .html (+ .svg when asked); return the paths.

        Everything is rendered before the first write, and the scene counts as saved only
        after the last one, so a failed write can be retried with the same scene."""
        # implements: REQ-EXCALIDRAW-867
        recipes.refuse_changed(out_dir, [basename])
        recipes.refuse_redrawn(out_dir, {basename: self})
        recipe = recipes.for_purpose(self._recipe or recipes.from_script(out_dir), self._purpose)
        scene = recipes.with_recipe(self.to_dict(), recipe and recipes.for_file(
            recipe, basename, svg, offline is False), os.path.join(out_dir, basename + ".excalidraw"))
        files = [(".excalidraw", json.dumps(scene, ensure_ascii=False, indent=2)),
                 (".html", html_page(basename, scene, offline))]
        if svg:
            files.append((".svg", scene_svg(scene, basename)))
        os.makedirs(out_dir, exist_ok=True)
        paths = []
        for ext, text in files:
            paths.append(os.path.join(out_dir, basename + ext))
            # newline="\n" on every write: the default translates "\n" to os.linesep,
            # and the same seeded scene must be the same bytes on every platform.
            with open(paths[-1], "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        self._saved = True
        return tuple(paths)
