#!/usr/bin/env python3
# tested-by: REQ-EXCALIDRAW-863  # tested-by: ARCH-EXCALIDRAW-030  # tested-by: REQ-EXCALIDRAW-844  # tested-by: REQ-EXCALIDRAW-845
# tested-by: ARCH-EXCALIDRAW-031
# tested-by: ARCH-EXCALIDRAW-032
# tested-by: ARCH-EXCALIDRAW-034
# tested-by: ARCH-EXCALIDRAW-033
# tested-by: REQ-EXCALIDRAW-856
# tested-by: REQ-EXCALIDRAW-859
# tested-by: REQ-EXCALIDRAW-860
# tested-by: REQ-EXCALIDRAW-861
# tested-by: REQ-EXCALIDRAW-862
# tested-by: REQ-EXCALIDRAW-865
# tested-by: REQ-EXCALIDRAW-866
# tested-by: REQ-EXCALIDRAW-867
# tested-by: REQ-EXCALIDRAW-868
# tested-by: REQ-EXCALIDRAW-869
# tested-by: REQ-EXCALIDRAW-870
"""Regression gate for the excalidraw-diagram skill.

This is the operational definition of "professional / understandable" for a
generated diagram: every example scene must build with ZERO overlapping shapes
AND ZERO arrow crossings. If a future change (or a new example) introduces
either, this test fails — the quality bar is mechanical, not a matter of taste.

Run:  python -X utf8 -m unittest test_excalidraw -v   (from this scripts/ dir)
It executes each examples/*.py with a stubbed Scene.save (nothing is written to
disk) and asserts on the in-memory scene.
"""
import contextlib
import glob
import io
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLES_DIR = os.path.join(HERE, "..", "examples")
sys.path.insert(0, HERE)

import excalidraw_builder as eb  # noqa: E402
from excalidraw_engine import assets  # noqa: E402
from excalidraw_engine import recipe as recipes  # noqa: E402
from excalidraw_engine import split  # noqa: E402
from excalidraw_engine.viewer import html_page  # noqa: E402
from excalidraw_engine.discover import render_stub  # noqa: E402
from excalidraw_engine.geometry import polyline_midpoint, text_extent  # noqa: E402


def _example_files():
    return sorted(glob.glob(os.path.join(EXAMPLES_DIR, "*.py")))


class TestExampleDiagrams(unittest.TestCase):
    """One assertion per example: clean layout (no overlaps, no crossings)."""


def _make_case(path):
    def case(self):  # verifies: ARCH-EXCALIDRAW-031#CASE-5
        captured = {}
        original_save = eb.Scene.save

        def fake_save(self, *a, **k):
            captured["scene"] = self           # keep the built scene, write nothing
            return ("(stubbed).excalidraw", "(stubbed).html")

        eb.Scene.save = fake_save
        try:
            runpy.run_path(path, run_name="__main__")
        finally:
            eb.Scene.save = original_save

        scene = captured.get("scene")
        self.assertIsNotNone(scene, f"{os.path.basename(path)} never called save()")
        assert scene is not None               # narrow for type-checkers
        self.assertEqual(
            scene.check_overlaps(), [],
            f"{os.path.basename(path)} has overlapping shapes")
        self.assertEqual(
            scene.check_arrow_crossings(), [],
            f"{os.path.basename(path)} has arrow(s) crossing an unrelated box")
        self.assertEqual(
            scene.check_legend_coverage(), [],
            f"{os.path.basename(path)} uses fill colour(s) absent from its "
            f"legend (colour-SSOT)")
        self.assertEqual(
            scene.check_text_overflow(), [],
            f"{os.path.basename(path)} has bound text bigger than its box "
            f"(label spills outside the shape)")
        self.assertEqual(
            scene.check_text_overlaps(), [],
            f"{os.path.basename(path)} has free text label(s) overlapping "
            f"(a caption/header sits on another)")
        self.assertEqual(
            scene.check_short_arrows(), [],
            f"{os.path.basename(path)} has a bound arrow too short to render "
            f"as a visible line (shapes placed too close — only the label "
            f"would show)")
        self.assertEqual(
            scene.check_arrow_label_fit(), [],
            f"{os.path.basename(path)} has an arrow label wider than its "
            f"connector (the label crowds the arrowheads or spills onto a box)")
        # the four design gates only warn at save(), but a worked example is
        # what an assistant copies, so it holds to them in full
        self.assertEqual(
            scene.check_focus(), [],
            f"{os.path.basename(path)} spends colour on too many things: more "
            f"than 2 accent shapes or more than 4 role fills")
        self.assertEqual(
            scene.check_node_budget(), [],
            f"{os.path.basename(path)} has a region past the 12-node budget")
        self.assertEqual(
            scene.check_orthogonal_arrows(), [],
            f"{os.path.basename(path)} has a diagonal bound arrow")
        self.assertEqual(
            scene.check_small_text(), [],
            f"{os.path.basename(path)} is too wide for its smallest text")

    return case


def _install_cases():
    files = _example_files()
    assert files, f"no example diagrams found under {EXAMPLES_DIR}"
    for path in files:
        name = "test_" + os.path.splitext(os.path.basename(path))[0]
        setattr(TestExampleDiagrams, name, _make_case(path))


_install_cases()


class TestLayoutRatchet(unittest.TestCase):
    """The layout may only get better. Every graph under layout_corpus/ was written
    to stress pack() — fan-outs, cycles, skip edges, shared group members, forced
    tiny boxes — not to pass, so some of them have hits. _baseline.json records how
    many each check finds per graph; a count that rises is a layout regression, and
    one that falls must be re-recorded so it cannot slip back.

    Re-record: EXCALIDRAW_RATCHET_UPDATE=1 python -X utf8 -m unittest
    test_excalidraw.TestLayoutRatchet, then review the diff of _baseline.json."""

    CORPUS = os.path.join(HERE, "layout_corpus")
    BASELINE = os.path.join(CORPUS, "_baseline.json")
    CHECKS = ("check_overlaps", "check_short_arrows", "check_arrow_crossings",
              "check_legend_coverage", "check_text_overflow", "check_text_overlaps",
              "check_arrow_label_fit")

    def _counts(self, path):
        """{check: hit count} for the scene the description at `path` packs into."""
        captured = {}
        with open(path, encoding="utf-8") as fh:
            spec = json.load(fh)
        with mock.patch.object(eb.Scene, "save",
                               lambda scene, *a, **k: captured.setdefault("s", scene)):
            eb.scene_from_spec(spec, HERE)      # save() is stubbed: nothing is written
        return {c: len(getattr(captured["s"], c)()) for c in self.CHECKS}

    def _measure(self):
        paths = sorted(glob.glob(os.path.join(self.CORPUS, "[!_]*.json")))
        self.assertGreaterEqual(len(paths), 10, "the corpus needs >= 10 graphs")
        return {os.path.basename(p): self._counts(p) for p in paths}

    def test_no_check_count_rises_over_the_frozen_corpus(self):
        now = self._measure()
        if os.environ.get("EXCALIDRAW_RATCHET_UPDATE") == "1":
            with open(self.BASELINE, "w", encoding="utf-8", newline="\n") as fh:
                json.dump(now, fh, indent=1, sort_keys=True)
                fh.write("\n")
        with open(self.BASELINE, encoding="utf-8") as fh:
            base = json.load(fh)
        self.assertEqual(sorted(now), sorted(base),
                         "corpus and _baseline.json name different graphs; re-record")
        worse, better = [], []
        for name in sorted(now):
            for check in self.CHECKS:
                was, got = base[name].get(check, 0), now[name][check]
                row = "%s %s: %d -> %d" % (name, check, was, got)
                (worse if got > was else better if got < was else []).append(row)
        self.assertEqual(worse, [], "layout regression (a count rose)")
        self.assertEqual(better, [], "a count fell: re-record the baseline so the "
                                     "improvement is locked in")

    def test_the_ratchet_is_not_vacuous(self):
        # a corpus where every check finds nothing would pass any engine; at least
        # one graph must keep a check busy, so a change that silences a check shows
        with open(self.BASELINE, encoding="utf-8") as fh:
            base = json.load(fh)
        self.assertGreater(sum(sum(c.values()) for c in base.values()), 0)


class TestBuilderUnits(unittest.TestCase):  # tested-by: REQ-EXCALIDRAW-846  # tested-by: REQ-EXCALIDRAW-847  # tested-by: REQ-EXCALIDRAW-849
    """Unit coverage for the Phase-1 builder helpers (gaps closed after the
    consilium pre-merge review: the example tests prove clean layouts but did
    not exercise these paths directly)."""

    def test_move_node_updates_element_coordinates(self):
        s = eb.Scene(seed=99)
        nid = s.box("X", (0, 0, 80, 40))
        s._move_node(nid, 100, 200)
        el = next(e for e in s.elements if e["id"] == nid)
        self.assertEqual((el["x"], el["y"]), (100.0, 200.0))
        self.assertEqual(s._geom[nid][:2], (100, 200))

    def test_move_node_shifts_bound_text(self):
        s = eb.Scene(seed=99)
        nid = s.box("Hello", (0, 0, 80, 40))
        el = next(e for e in s.elements if e["id"] == nid)
        txt = next(e for e in s.elements if e["id"] == el["boundElements"][0]["id"])
        ox, oy = txt["x"], txt["y"]
        s._move_node(nid, 50, 30)
        self.assertAlmostEqual(txt["x"], ox + 50)
        self.assertAlmostEqual(txt["y"], oy + 30)

    def test_move_node_textless_box_ok(self):
        s = eb.Scene(seed=99)
        nid = s.box("", (0, 0, 40, 40))        # no bound text -> no children to shift
        s._move_node(nid, 10, 10)            # must not raise
        self.assertEqual(s._geom[nid][:2], (10, 10))

    def test_save_crossing_check_error_raises(self):  # verifies: REQ-EXCALIDRAW-846#CASE-1  # verifies: REQ-EXCALIDRAW-846#CASE-2  # verifies: ARCH-EXCALIDRAW-031#CASE-1
        s = eb.Scene(seed=99)
        left = s.box("L", (0, 0, 80, 40))
        s.box("M", (200, 0, 80, 40))
        right = s.box("R", (400, 0, 80, 40))
        s.arrow(left, right)                 # straight line passes through M
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                s.save("x", out_dir=d, gates=eb.Gates(crossing="error"))

    def test_save_crossing_check_warn_default_does_not_raise(self):  # verifies: REQ-EXCALIDRAW-846#CASE-1  # verifies: ARCH-EXCALIDRAW-031#CASE-1
        s = eb.Scene(seed=99)
        left = s.box("L", (0, 0, 80, 40))
        s.box("M", (200, 0, 80, 40))
        right = s.box("R", (400, 0, 80, 40))
        s.arrow(left, right)
        with tempfile.TemporaryDirectory() as d:
            s.save("x", out_dir=d)           # default "warn" — must not raise

    def test_fill_none_is_transparent(self):
        s = eb.Scene(seed=99, roles={"agent": "blue"})
        nid = s.box("T", (0, 0), paint=None)
        el = next(e for e in s.elements if e["id"] == nid)
        self.assertEqual(el["backgroundColor"], "transparent")

    def test_fill_role_resolves(self):
        s = eb.Scene(seed=99, roles={"agent": "blue"})
        nid = s.box("T", (0, 0), paint="agent")
        el = next(e for e in s.elements if e["id"] == nid)
        self.assertEqual(el["backgroundColor"], eb.FILL["blue"])

    def test_legend_coverage_clean_when_legend_covers_fills(self):
        s = eb.Scene(seed=99)
        s.box("a", (0, 0), paint="blue")
        s.box("b", (0, 200), paint="green")
        s.legend([("input", "blue"), ("output", "green")], at=(400, 0))
        self.assertEqual(s.check_legend_coverage(), [])

    def test_legend_coverage_flags_unlegended_fill(self):
        s = eb.Scene(seed=99)
        s.box("a", (0, 0), paint="blue")
        s.box("b", (0, 200), paint="indigo")          # not in the legend below
        s.legend([("input", "blue")], at=(400, 0))
        self.assertEqual(s.check_legend_coverage(), [eb.FILL["indigo"]])

    def test_legend_coverage_noop_without_legend(self):  # verifies: REQ-EXCALIDRAW-846#CASE-3
        s = eb.Scene(seed=99)
        s.box("a", (0, 0), paint="indigo")            # no legend() -> nothing to enforce
        self.assertEqual(s.check_legend_coverage(), [])

    def test_save_legend_check_error_raises_on_uncovered_fill(self):  # verifies: REQ-EXCALIDRAW-846#CASE-3  # verifies: ARCH-EXCALIDRAW-031#CASE-2
        s = eb.Scene(seed=99)
        s.box("a", (0, 0), paint="blue")
        s.box("b", (0, 200), paint="violet")          # uncovered
        s.legend([("input", "blue")], at=(400, 0))
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                s.save("x", out_dir=d, gates=eb.Gates(legend="error"))

    def test_save_legend_check_warn_default_does_not_raise(self):
        s = eb.Scene(seed=99)
        s.box("a", (0, 0), paint="blue")
        s.box("b", (0, 200), paint="violet")          # uncovered, but warn-only
        s.legend([("input", "blue")], at=(400, 0))
        with tempfile.TemporaryDirectory() as d:
            s.save("x", out_dir=d)                  # default "warn" — must not raise

    def test_save_rejects_bad_legend_check(self):
        s = eb.Scene(seed=99)
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                s.save("x", out_dir=d, gates=eb.Gates(legend="nope"))

    # -- text-overflow gate (label bigger than its box) -------------------
    def test_check_text_overflow_detects_oversized_label(self):
        s = eb.Scene(seed=99)
        s.box("a label far too wide for this tiny box", (0, 0, 40, 30), paint="blue")
        self.assertTrue(s.check_text_overflow(),
                        "bound text wider than its box must be flagged")

    def test_check_text_overflow_clean_when_box_fits(self):
        s = eb.Scene(seed=99)
        s.box("ok", (0, 0, 160, 70), paint="blue")
        self.assertEqual(s.check_text_overflow(), [])

    def test_fit_text_box_clears_overflow_check(self):
        s = eb.Scene(seed=99)
        wrapped, w, h = eb.fit_text("a label far too wide for one line",
                                    size=14, max_chars=16)
        s.box(wrapped, (0, 0, w, h), paint="blue")
        self.assertEqual(s.check_text_overflow(), [],
                         "a box sized by fit_text must clear the overflow check")

    def test_text_extent_covers_capitals(self):
        # Arial/Helvetica advances in em; Excalidraw clips a text element at its
        # stored width, so the estimate must never fall short of the real run.
        arial = dict(zip("SHUTDOWNMWG", (.667, .722, .722, .611, .722, .778, .944,
                                         .722, .833, .944, .778)))
        for word in ("SHUTDOWN", "MMMM", "WOW", "GG"):
            real = sum(arial[c] for c in word) * 16
            self.assertGreaterEqual(text_extent(word, 16)[0], real, word)

    def test_fit_text_box_clears_overflow_check_in_capitals(self):
        s = eb.Scene(seed=99)
        wrapped, w, h = eb.fit_text("SHUTDOWN WAKEUP MODE", size=14, max_chars=16)
        s.box(wrapped, (0, 0, w, h), paint="blue")
        self.assertEqual(s.check_text_overflow(), [])

    def test_save_overflow_check_error_raises(self):  # verifies: REQ-EXCALIDRAW-846#CASE-4  # verifies: ARCH-EXCALIDRAW-031#CASE-3
        s = eb.Scene(seed=99)
        s.box("a label far too wide for this tiny box", (0, 0, 40, 30), paint="blue")
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                s.save("x", out_dir=d, gates=eb.Gates(overflow="error"))

    def test_crossing_check_follows_a_routed_connector(self):  # verifies: REQ-EXCALIDRAW-846#CASE-6
        s = eb.Scene(seed=1)
        s.pack([{"id": "a"}, {"id": "b"}, {"id": "c"}],
               [{"src": "a", "dst": "b"}, {"src": "b", "dst": "c"}, {"src": "a", "dst": "c"}])
        self.assertEqual(s.check_arrow_crossings(), [])
        lane = max(y for _, _, _, y in s._path_extents)
        s.box("wall", (s.bounds()[0] + 200, lane - 30, 150, 60))
        self.assertEqual(s.check_arrow_crossings(), [("a", "c", "wall")])

    def test_crossing_check_measures_the_cut_on_the_whole_box(self):  # verifies: REQ-EXCALIDRAW-846#CASE-6
        for right, found in ((244, [("a", "b", "c")]), (236, [])):      # cuts of 20px and 8px
            s = eb.Scene(seed=1)
            a, b = s.box("a", (0, 0, 100, 40)), s.box("b", (400, 400, 100, 40))
            s.box("c", (right - 80, 200, 80, 60))
            s.arrow(a, b)
            self.assertEqual(s.check_arrow_crossings(), found, right)

    def test_crossing_check_sees_an_arrow_through_a_frame_caption(self):  # verifies: REQ-EXCALIDRAW-846#CASE-5
        s = eb.Scene(seed=99)
        inside = s.box("inside", (100, 200, 120, 50))
        s.enclose([inside], label="a caption")          # caption above the frame
        above = s.box("above", (100, 20, 120, 50))
        s.arrow(above, inside)                          # added after: it cannot dodge
        self.assertEqual(s.check_arrow_crossings(), [("above", "inside", "a caption")])

    def test_a_frame_fill_can_name_a_role(self):
        s = eb.Scene(seed=99, roles={"fragment": "yellow"})
        fid = s.frame((0, 0, 200, 100), paint=eb.Paint(fill="fragment"))
        el = next(e for e in s.elements if e["id"] == fid)
        self.assertEqual(el["backgroundColor"], eb.FILL["yellow"])

    def test_save_overflow_check_warn_default_does_not_raise(self):
        s = eb.Scene(seed=99)
        s.box("a label far too wide for this tiny box", (0, 0, 40, 30), paint="blue")
        with tempfile.TemporaryDirectory() as d:
            s.save("x", out_dir=d)                  # default "warn" — must not raise

    # -- free-text-overlap gate (caption colliding with header) -----------
    def test_check_text_overlaps_detects_overlapping_captions(self):
        s = eb.Scene(seed=99)
        s.label("a caption sitting right here", (100, 100), font=14)
        s.label("another caption on top of it", (100, 103), font=14)
        self.assertTrue(s.check_text_overlaps(),
                        "two overlapping free captions must be flagged")

    def test_check_text_overlaps_ignores_bound_labels(self):
        s = eb.Scene(seed=99)
        s.box("one", (0, 0, 160, 70), paint="blue")
        s.box("two", (0, 100, 160, 70), paint="green")
        s.legend([("input", "blue"), ("output", "green")], at=(400, 0))
        self.assertEqual(s.check_text_overlaps(), [],
                         "bound labels (box + legend rows) must not be flagged")

    def test_save_text_overlap_check_error_raises(self):  # verifies: REQ-EXCALIDRAW-847#CASE-1  # verifies: ARCH-EXCALIDRAW-031#CASE-4
        s = eb.Scene(seed=99)
        s.label("caption one is here", (100, 100), font=14)
        s.label("caption two is here", (100, 103), font=14)
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                s.save("x", out_dir=d, gates=eb.Gates(text_overlap="error"))

    def test_save_rejects_bad_overflow_check(self):
        s = eb.Scene(seed=99)
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                s.save("x", out_dir=d, gates=eb.Gates(overflow="nope"))

    # -- short-arrow gate (shapes too close -> invisible connector) --------
    def test_check_short_arrows_flags_close_boxes(self):
        # 4px of clear space between borders -> arrow() clamps the connector to
        # ~0px: Excalidraw draws no line, only the floating label. This is the
        # exact "text without arrow" defect; the boxes do NOT overlap, so
        # check_overlaps() is blind to it and check_short_arrows() must catch it.
        s = eb.Scene(seed=99)
        a = s.box("A", (0, 0, 120, 60))
        b = s.box("B", (124, 0, 120, 60))        # 4px gap
        s.arrow(a, b, label="x")
        self.assertEqual(s.check_overlaps(), [],
                         "boxes 4px apart do not overlap")
        hits = s.check_short_arrows()
        self.assertEqual(len(hits), 1, f"degenerate arrow not flagged: {hits}")
        self.assertLess(hits[0][2], 24.0)      # measured length below threshold

    def test_check_short_arrows_clean_when_boxes_spaced(self):
        s = eb.Scene(seed=99)
        a = s.box("A", (0, 0, 120, 60))
        b = s.box("B", (320, 0, 120, 60))        # 196px gap -> visible arrow
        s.arrow(a, b, label="x")
        self.assertEqual(s.check_short_arrows(), [])

    def test_check_short_arrows_ignores_unbound_connectors(self):
        # path()/free_arrow()/route_under() are intentional routed lines, not
        # box-to-box bindings — never flagged even if short.
        s = eb.Scene(seed=99)
        s.path([(0, 0), (5, 0)])               # tiny unbound connector
        self.assertEqual(s.check_short_arrows(), [])

    def test_save_short_arrow_raises_by_default(self):  # verifies: REQ-EXCALIDRAW-847#CASE-3  # verifies: ARCH-EXCALIDRAW-031#CASE-6
        s = eb.Scene(seed=99)
        a = s.box("A", (0, 0, 120, 60))
        b = s.box("B", (124, 0, 120, 60))
        s.arrow(a, b, label="x")
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                s.save("x", out_dir=d)         # hard gate — raises with no opt-out

    def test_save_short_arrow_allow_escape(self):  # verifies: REQ-EXCALIDRAW-847#CASE-3  # verifies: ARCH-EXCALIDRAW-031#CASE-6
        s = eb.Scene(seed=99)
        a = s.box("A", (0, 0, 120, 60))
        b = s.box("B", (124, 0, 120, 60))
        s.arrow(a, b, label="x")
        with tempfile.TemporaryDirectory() as d:
            s.save("x", out_dir=d, gates=eb.Gates(short_arrows="off"))   # opt-out: must not raise

    # -- arrow-label-fit gate (label wider than its connector) -------------
    def test_check_arrow_label_fit_flags_wide_label(self):
        # boxes close together + a long label: the label is wider than the
        # arrow, so it spills onto both boxes — invisible to the box/free-text
        # checks, caught here.
        s = eb.Scene(seed=99)
        a = s.box("A", (0, 0, 120, 60))
        b = s.box("B", (240, 0, 120, 60))        # 120px gap
        s.arrow(a, b, label="a very long label that is wider than the arrow")
        hits = s.check_arrow_label_fit()
        self.assertEqual(len(hits), 1, f"wide label not flagged: {hits}")
        self.assertLess(hits[0][1], 24.0)

    def test_check_arrow_label_fit_clean_when_spaced(self):
        s = eb.Scene(seed=99)
        a = s.box("A", (0, 0, 120, 60))
        b = s.box("B", (600, 0, 120, 60))        # far apart -> short label fits
        s.arrow(a, b, label="ok")
        self.assertEqual(s.check_arrow_label_fit(), [])

    def test_save_label_fit_error_raises(self):  # verifies: REQ-EXCALIDRAW-847#CASE-2  # verifies: ARCH-EXCALIDRAW-031#CASE-7
        s = eb.Scene(seed=99)
        a = s.box("A", (0, 0, 120, 60))
        b = s.box("B", (240, 0, 120, 60))
        s.arrow(a, b, label="a very long label that is wider than the arrow")
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                s.save("x", out_dir=d, gates=eb.Gates(label_fit="error"))

    def test_save_label_fit_warn_default_does_not_raise(self):
        s = eb.Scene(seed=99)
        a = s.box("A", (0, 0, 120, 60))
        b = s.box("B", (240, 0, 120, 60))
        s.arrow(a, b, label="a very long label that is wider than the arrow")
        with tempfile.TemporaryDirectory() as d:
            s.save("x", out_dir=d)             # default "warn" — must not raise

    def test_path_label_overlapping_a_box_is_detected(self):
        s = eb.Scene(seed=99)
        s.box("B", (0, 0, 200, 80), paint="blue")
        s.path([(0, 40), (200, 40)], label="routed label over the box")
        hits = s.check_overlaps()
        self.assertTrue(any("label" in a or "label" in b for a, b in hits),
                        f"path label over a box must be flagged: {hits}")

    def test_path_label_in_clear_space_is_not_flagged(self):
        s = eb.Scene(seed=99)
        s.box("B", (0, 0, 100, 40), paint="blue")
        s.path([(0, 300), (200, 300)], label="clear")   # well below the box
        self.assertEqual(s.check_overlaps(), [])

    def test_glossary_renders_and_is_overlap_checked(self):  # verifies: REQ-EXCALIDRAW-849#CASE-3  # verifies: REQ-EXCALIDRAW-849#CASE-5
        s = eb.Scene(seed=99)
        s.glossary([("SSOT", "single source of truth"),
                    ("dogfood", "runs on its own requirements")], (0, 0))
        # the glossary box is registered as checkable content
        self.assertTrue(any("glossary" in lab for *_, lab in s._nodes))
        # a box dropped on top of it must be flagged
        s.box("X", (10, 10, 80, 40), paint="blue")
        self.assertNotEqual(s.check_overlaps(), [])

    def test_glossary_empty_raises(self):  # verifies: REQ-EXCALIDRAW-849#CASE-4
        with self.assertRaises(ValueError):
            eb.Scene(seed=99).glossary([], (0, 0))

    def test_glossary_line_reads_term_dash_meaning(self):  # verifies: REQ-EXCALIDRAW-849#CASE-3
        s = eb.Scene(seed=99)
        s.glossary([("SSOT", "single source of truth")], (0, 0))
        texts = [e.get("text") for e in s.elements if e.get("type") == "text"]
        self.assertIn("SSOT — single source of truth", texts)

    def test_legend_from_declared_roles(self):  # verifies: REQ-EXCALIDRAW-849#CASE-1
        s = eb.Scene(seed=99, roles={"agent": "violet"})
        s.legend(at=(0, 0))
        texts = [e.get("text") for e in s.elements if e.get("type") == "text"]
        self.assertIn("agent", texts)
        self.assertIn(eb.FILL["violet"], s._legend_colours)

    def test_legend_empty_raises(self):  # verifies: REQ-EXCALIDRAW-849#CASE-2
        with self.assertRaises(ValueError):
            eb.Scene(seed=99).legend(at=(0, 0))

    def test_polyline_midpoint_edges(self):
        self.assertEqual(polyline_midpoint([(3, 7)]), (3, 7))
        self.assertEqual(polyline_midpoint([(0, 0), (0, 0)]), (0, 0))
        mid = polyline_midpoint([(0, 0), (0, 100), (200, 100), (200, 0)])
        self.assertAlmostEqual(mid[0], 100)
        self.assertAlmostEqual(mid[1], 100)

    def test_bounds_paths_only_and_empty(self):
        self.assertEqual(eb.Scene(seed=99).bounds(), (0, 0, 0, 0))
        s = eb.Scene(seed=99)
        s.path([(10, 20), (100, 200)])
        self.assertEqual(s.bounds(), (10, 20, 100, 200))


class TestCli(unittest.TestCase):  # tested-by: REQ-EXCALIDRAW-848
    """The render + discover CLI verbs, and the preserved no-arg smoke test."""

    BUILDER = os.path.join(HERE, "excalidraw_builder.py")

    # --- render: rebuild the .html viewer from an existing .excalidraw scene ---
    def test_render_rebuilds_html_from_scene(self):  # verifies: REQ-EXCALIDRAW-848#CASE-2
        with tempfile.TemporaryDirectory() as d:
            s = eb.Scene(seed=7)
            s.box("A", (0, 0))
            s.box("B", (0, 120))
            pj, ph = s.save("demo", out_dir=d)
            os.remove(ph)                          # delete html so render must recreate it
            out = eb.render_html(pj)
            self.assertEqual(out, os.path.join(d, "demo.html"))
            self.assertTrue(os.path.exists(out))
            with open(out, encoding="utf-8") as f:
                html = f.read()
            self.assertIn("excalidraw", html.lower())   # the embedded scene + viewer
            self.assertIn('"type":', html)              # scene JSON inlined

    def test_render_rejects_non_scene(self):
        with tempfile.TemporaryDirectory() as d:
            bad = os.path.join(d, "bad.excalidraw")
            with open(bad, "w", encoding="utf-8") as f:
                f.write('{"nope": 1}')               # valid JSON, but no "elements"
            with self.assertRaises(ValueError):
                eb.render_html(bad)

    def test_render_rejects_non_dict_elements(self):
        with tempfile.TemporaryDirectory() as d:
            bad = os.path.join(d, "bad.excalidraw")
            with open(bad, "w", encoding="utf-8") as f:
                f.write('{"elements": [1, 2, 3]}')    # a list, but not element objects
            with self.assertRaises(ValueError):
                eb.render_html(bad)

    # --- discover: scan a repo -> a runnable Python generator stub ---
    def test_discover_components_prunes_and_sorts(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "core"))
            with open(os.path.join(d, "core", "engine.py"), "w") as f:
                f.write("x = 1\n")
            with open(os.path.join(d, "app.py"), "w") as f:
                f.write("y = 2\n")
            os.makedirs(os.path.join(d, "node_modules"))     # must be pruned
            with open(os.path.join(d, "node_modules", "z.js"), "w") as f:
                f.write("zz\n")
            comps = eb.discover_components(d)
            self.assertIn("core", comps)
            self.assertIn("app.py", comps)
            self.assertNotIn("node_modules", comps)
            self.assertEqual(comps, sorted(comps))           # deterministic

    def test_discover_stub_is_runnable(self):  # verifies: REQ-EXCALIDRAW-848#CASE-3  # verifies: ARCH-EXCALIDRAW-032#CASE-3
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "core"))
            with open(os.path.join(d, "core", "engine.py"), "w") as f:
                f.write("x = 1\n")
            with open(os.path.join(d, "app.py"), "w") as f:
                f.write("y = 2\n")
            stub = eb.discover_stub(d, out_path=os.path.join(d, "make_diagram.py"))
            self.assertTrue(os.path.exists(stub))
            with open(stub, encoding="utf-8") as f:
                compile(f.read(), stub, "exec")        # syntactically valid
            env = dict(os.environ, PYTHONPATH=HERE)      # so `from excalidraw_builder import Scene` resolves
            r = subprocess.run([sys.executable, "-X", "utf8", stub],
                               cwd=d, capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(glob.glob(os.path.join(d, "*.excalidraw")),
                            "stub ran but saved no scene")

    def test_discover_stub_finds_a_custom_config_dir(self):  # verifies: REQ-EXCALIDRAW-848#CASE-5
        # the builder installed ONLY under CLAUDE_CONFIG_DIR, an empty home, and no
        # PYTHONPATH: the stub's cache fallback is the one way it can import
        with tempfile.TemporaryDirectory() as d:
            cfg, home = os.path.join(d, "cfg"), os.path.join(d, "home")
            os.makedirs(home)
            shutil.copytree(HERE, os.path.join(
                cfg, "plugins", "cache", "excalidraw-diagram", "excalidraw-diagram-full",
                "9.9.9", "skills", "excalidraw-diagram", "scripts"),
                ignore=shutil.ignore_patterns("__pycache__", "test_*"))
            repo = os.path.join(d, "repo")
            os.makedirs(repo)
            stub = eb.discover_stub(repo, out_path=os.path.join(repo, "make_diagram.py"))
            env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
            env.update(CLAUDE_CONFIG_DIR=cfg, HOME=home, USERPROFILE=home)
            r = subprocess.run([sys.executable, "-X", "utf8", stub],
                               cwd=repo, capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(glob.glob(os.path.join(repo, "*.excalidraw")))

    def test_discover_empty_repo_stub_still_runs(self):
        with tempfile.TemporaryDirectory() as d:
            stub = eb.discover_stub(d, out_path=os.path.join(d, "make_diagram.py"))
            with open(stub, encoding="utf-8") as f:
                compile(f.read(), stub, "exec")        # placeholders, still valid
            env = dict(os.environ, PYTHONPATH=HERE)
            r = subprocess.run([sys.executable, "-X", "utf8", stub],
                               cwd=d, capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_discover_stub_truncates_at_cap(self):
        # a repo with more components than max_components emits the truncation
        # NOTE and caps the component list to the first `max_components`.
        with tempfile.TemporaryDirectory() as d:
            for i in range(25):
                sub = os.path.join(d, "mod%02d" % i)
                os.makedirs(sub)
                with open(os.path.join(sub, "x.py"), "w") as f:
                    f.write("x = 1\n")
            stub = eb.discover_stub(d, out_path=os.path.join(d, "make_diagram.py"),
                                    max_components=20)
            with open(stub, encoding="utf-8") as f:
                code = f.read()
            self.assertIn("more components than one region holds", code)  # NOTE present
            self.assertIn("mod00", code)                         # first component kept
            self.assertNotIn("mod24", code)                      # 25th is past the cap of 20

    def test_a_stub_of_a_large_repo_passes_its_own_gates(self):  # verifies: REQ-EXCALIDRAW-848#CASE-3
        with tempfile.TemporaryDirectory() as d:
            for i in range(25):
                open(os.path.join(d, "m%02d.py" % i), "w").close()
            stub = eb.discover_stub(d, out_path=os.path.join(d, "make_diagram.py"))
            r = subprocess.run([sys.executable, "-X", "utf8", stub], cwd=d, capture_output=True,
                               text=True, env=dict(os.environ, PYTHONPATH=HERE))
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_discover_stub_is_multilayer_poster(self):  # verifies: REQ-EXCALIDRAW-848#CASE-3
        # the stub scaffolds the adaptive multi-layer poster (live STRUCTURE +
        # commented optional layers) and carries the portable fallback import so
        # it runs from any repo, not only next to the builder / on PYTHONPATH.
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "app.py"), "w") as f:
                f.write("x = 1\n")
            stub = eb.discover_stub(d, out_path=os.path.join(d, "make_diagram.py"))
            with open(stub, encoding="utf-8") as f:
                code = f.read()
        for layer in ("STRUCTURE", "WORKFLOW", "INTEGRATION", "MODES",
                      "MODEL", "DATA"):
            self.assertIn(layer, code, f"stub missing the {layer} layer scaffold")
        self.assertIn("s.section(", code)              # uses the poster helper
        self.assertIn("s.lane(", code)                 # per-tool sub-workflow hint
        self.assertIn("except ModuleNotFoundError", code)   # portable fallback import
        self.assertIn("plugins", code)                 # cache resolver present
        self.assertIn("Gates.strict()", code)        # ships every gate at error

    # --- the no-arg invocation must still be the smoke test (CI depends on it) ---
    def test_cli_no_args_runs_selftest(self):  # verifies: REQ-EXCALIDRAW-848#CASE-1  # verifies: ARCH-EXCALIDRAW-032#CASE-1
        env = dict(os.environ, PYTHONPATH=HERE)
        r = subprocess.run([sys.executable, "-X", "utf8", self.BUILDER],
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("OK smoke test", r.stdout)

    def test_cli_render_subcommand(self):  # verifies: REQ-EXCALIDRAW-848#CASE-2  # verifies: ARCH-EXCALIDRAW-032#CASE-2
        with tempfile.TemporaryDirectory() as d:
            s = eb.Scene(seed=8)
            s.box("X", (0, 0))
            pj, ph = s.save("scene", out_dir=d)
            os.remove(ph)
            r = subprocess.run([sys.executable, "-X", "utf8", self.BUILDER, "render", pj],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(os.path.exists(os.path.join(d, "scene.html")))

    def test_render_stub_handles_hostile_repo_name(self):
        # a repo dir name with quotes/triple-quotes must not break the generated
        # stub's docstring or string literals (FS-independent: call render_stub direct)
        code = render_stub('a"""b\'c"d', ["x"], False)
        compile(code, "<stub>", "exec")            # must not raise SyntaxError

    def test_cli_unknown_verb_exits_nonzero(self):  # verifies: REQ-EXCALIDRAW-848#CASE-4  # verifies: ARCH-EXCALIDRAW-032#CASE-4
        r = subprocess.run([sys.executable, "-X", "utf8", self.BUILDER, "bogus"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


import json as _json
import ast as _ast

try:
    _STDLIB = set(sys.stdlib_module_names)   # Python 3.10+
except AttributeError:
    _STDLIB = {"json", "math", "os", "random", "sys", "time", "re", "html", "io", "typing",
               "itertools", "functools", "collections", "dataclasses", "pathlib",
               "argparse", "subprocess", "tempfile", "unittest", "urllib", "glob", "runpy",
               "contextlib", "datetime", "hashlib", "textwrap", "string", "copy", "enum", "base64",
               "xml"}


class CasesExcalidraw030(unittest.TestCase):  # tested-by: REQ-EXCALIDRAW-844  # tested-by: REQ-EXCALIDRAW-845
    def test_scene_save_produces_importable_json(self):  # verifies: REQ-EXCALIDRAW-844#CASE-1  # verifies: ARCH-EXCALIDRAW-030#CASE-1
        with tempfile.TemporaryDirectory() as d:
            s = eb.Scene(seed=1)
            s.box("Hello", (0, 0))
            p_json, _p_html = s.save("t1", out_dir=d)
            with open(p_json, encoding="utf-8") as f:
                scene = _json.load(f)
        self.assertEqual(scene["type"], "excalidraw")
        self.assertIn("elements", scene)
        self.assertIsInstance(scene["elements"], list)
        self.assertTrue(scene["elements"])

    def test_shape_primitives_each_add_one_element_of_their_kind(self):  # verifies: REQ-EXCALIDRAW-844#CASE-2
        s = eb.Scene(seed=1)
        s.box("B", (0, 0))
        s.ellipse("E", (300, 0))
        s.diamond("D", (600, 0))
        s.frame((0, 400, 100, 100))
        types = [el["type"] for el in s.elements]
        self.assertEqual(types.count("rectangle"), 2)   # box() + frame() both render "rectangle"
        self.assertEqual(types.count("ellipse"), 1)
        self.assertEqual(types.count("diamond"), 1)

    def test_iso5807_aliases_add_elements_without_raising(self):  # verifies: REQ-EXCALIDRAW-844#CASE-3
        s = eb.Scene(seed=1)
        before = len(s.elements)
        s.process("P", (0, 0))
        s.terminator("T", (300, 0))
        s.decision("D", (600, 0))
        s.data("Dt", (0, 200))
        s.predefined_process("PP", (300, 200))
        s.preparation("Pr", (600, 200))
        s.connector("C", (900, 0))
        self.assertGreater(len(s.elements), before)
        types = {el["type"] for el in s.elements}
        self.assertIn("diamond", types)     # decision -> diamond
        self.assertIn("ellipse", types)     # connector -> ellipse

    def test_annotation_helpers_do_not_raise_and_save_succeeds(self):  # verifies: REQ-EXCALIDRAW-844#CASE-5
        with tempfile.TemporaryDirectory() as d:
            s = eb.Scene(seed=1)
            s.box("A", (0, 0), paint="blue")
            before = len(s.elements)
            s.title("Title", (0, -60))
            s.label("A label", (0, -20))
            s.role("agent", "blue")
            s.legend(at=(0, 200))
            s.glossary([("TERM", "meaning")], (400, 200))
            self.assertGreater(len(s.elements), before)   # title/label/legend/glossary all draw
            p_json, p_html = s.save("ann", out_dir=d)
            self.assertTrue(os.path.exists(p_json))
            self.assertTrue(os.path.exists(p_html))

    def test_seeded_scene_reproduces_byte_identical_output(self):  # verifies: REQ-EXCALIDRAW-845#CASE-3  # verifies: ARCH-EXCALIDRAW-030#CASE-3
        def _build():
            s = eb.Scene(seed=42)
            a = s.box("A", (0, 0))
            b = s.box("B", (300, 0))
            s.arrow(a, b)
            return s
        with tempfile.TemporaryDirectory() as d:
            p1, _h1 = _build().save("seed1", out_dir=d)
            p2, _h2 = _build().save("seed2", out_dir=d)
            with open(p1, "rb") as f:
                c1 = f.read()
            with open(p2, "rb") as f:
                c2 = f.read()
        self.assertEqual(c1, c2)

    def test_a_seeded_layout_is_the_same_in_every_process(self):  # verifies: REQ-EXCALIDRAW-845#CASE-5
        # string hashing is salted per process, so a set's order is too: only separate
        # processes can show a layout that depends on it. Two buses here tie on reach.
        code = ("import excalidraw_builder as eb, json\n"
                "s = eb.Scene(seed=7)\n"
                "s.pack([{'id': n} for n in 'ACDB'], [{'src': a, 'dst': b} for a in 'AB' for b in 'CD'],"
                " options=eb.PackOptions(edge_style='orthogonal'))\n"
                "print(json.dumps(s.to_dict()))")
        seen = set()
        for salt in range(6):
            r = subprocess.run([sys.executable, "-X", "utf8", "-c", code], cwd=HERE,
                               env=dict(os.environ, PYTHONHASHSEED=str(salt)),
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            seen.add(r.stdout)
        self.assertEqual(len(seen), 1)

    def test_a_failed_write_can_be_retried(self):  # verifies: REQ-EXCALIDRAW-845#CASE-6
        def build():
            s = eb.Scene(seed=1)
            s.box("Only", (0, 0))
            return s
        with tempfile.TemporaryDirectory() as d:
            blocker = os.path.join(d, "x.svg")
            os.mkdir(blocker)                       # a directory there: the svg cannot open
            s = build()
            with self.assertRaises(OSError):
                s.save("x", out_dir=d, svg=True)
            os.rmdir(blocker)
            retried = s.save("x", out_dir=d, svg=True)
            fresh = build().save("x", out_dir=os.path.join(d, "fresh"), svg=True)
            for a, b in zip(retried, fresh):
                with open(a, "rb") as fa, open(b, "rb") as fb:
                    self.assertEqual(fa.read(), fb.read(), a)

    def test_overlapping_boxes_raise_on_a_default_save_naming_both(self):  # verifies: ARCH-EXCALIDRAW-030#CASE-2
        s = eb.Scene(seed=1)
        s.box("Left", (0, 0, 120, 60))
        s.box("Right", (60, 10, 120, 60))          # sits on top of the first
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError, "overlap"):
                s.save("x", out_dir=d)

    def test_a_scene_cannot_be_saved_twice(self):  # verifies: ARCH-EXCALIDRAW-030#CASE-4
        s = eb.Scene(seed=1)
        s.box("Only", (0, 0))
        with tempfile.TemporaryDirectory() as d:
            s.save("x", out_dir=d)
            with self.assertRaisesRegex(RuntimeError, "one scene, one save"):
                s.save("y", out_dir=d)

    def test_a_pipeline_is_connected_nodes_with_no_overlap(self):  # verifies: ARCH-EXCALIDRAW-030#CASE-5
        s = eb.Scene(seed=1)
        s.pipeline([("Start", "terminator"), ("Do it", "process"), ("End", "terminator")], (0, 0))
        arrows = [e for e in s.elements if e["type"] == "arrow"]
        self.assertEqual(len(arrows), 2)           # three steps, joined end to end
        self.assertTrue(all(a["startBinding"] and a["endBinding"] for a in arrows))
        self.assertEqual(s.check_overlaps(), [])

    def test_builder_imports_stdlib_only(self):  # verifies: REQ-EXCALIDRAW-845#CASE-4
        paths = [os.path.join(HERE, "excalidraw_builder.py")] + sorted(
            glob.glob(os.path.join(HERE, "excalidraw_engine", "*.py")))
        names = []
        for path in paths:
            with open(path, encoding="utf-8") as f:
                tree = _ast.parse(f.read(), filename=path)
            for node in _ast.walk(tree):
                if isinstance(node, _ast.Import):
                    names.extend(a.name.split(".")[0] for a in node.names)
                elif isinstance(node, _ast.ImportFrom) and node.level == 0 and node.module:
                    names.append(node.module.split(".")[0])
        self.assertTrue(names, "no imports found")
        for name in names:
            if name == "excalidraw_engine":       # the builder's own package
                continue
            self.assertIn(name, _STDLIB, "%r is not a stdlib module" % name)


class CasesExcalidrawValues(unittest.TestCase):  # tested-by: REQ-EXCALIDRAW-853
    """The 2.0 call shape: one `at`, one `paint`, one `font` — and their shorthands."""

    @staticmethod
    def _shape(scene, nid):
        el = next(e for e in scene.elements if e["id"] == nid)
        return (el["x"], el["y"], el["width"], el["height"])

    def test_rect_tuple_and_point_place_a_shape_identically(self):  # verifies: REQ-EXCALIDRAW-853#CASE-1
        placed = []
        for at in (eb.Rect(10, 20, 170, 64), (10, 20, 170, 64), (10, 20)):
            s = eb.Scene(seed=1)
            placed.append(self._shape(s, s.process("P", at)))
        self.assertEqual(placed[0], placed[1])
        self.assertEqual(placed[0], placed[2])
        self.assertEqual(placed[0], (10.0, 20.0, 170.0, 64.0))

    def test_rect_reads_back_a_placed_node(self):  # verifies: REQ-EXCALIDRAW-853#CASE-1
        s = eb.Scene(seed=1)
        nid = s.box("A", (5, 6, 70, 30))
        self.assertEqual(s.rect(nid), eb.Rect(5, 6, 70, 30))
        self.assertEqual(s.rect(nid).bottom, 36.0)

    def test_shorthand_paint_and_font_mean_the_full_objects(self):  # verifies: REQ-EXCALIDRAW-853#CASE-2
        s = eb.Scene(seed=1)
        nid = s.box("A", (0, 0), paint="blue", font=20)
        lid = s.label("caption", (0, 200), font=eb.Font(20))
        by_id = {e["id"]: e for e in s.elements}
        text = by_id[by_id[nid]["boundElements"][0]["id"]]
        self.assertEqual(by_id[nid]["backgroundColor"], eb.FILL["blue"])
        self.assertEqual(text["fontSize"], 20)
        self.assertEqual(by_id[lid]["fontSize"], 20)
        self.assertEqual(by_id[lid]["strokeColor"], eb.STROKE["grey"],
                         "a Font with no colour keeps label()'s grey")
        self.assertEqual(by_id[lid]["textAlign"], "center")

    def test_arrow_paint_string_is_the_stroke(self):  # verifies: REQ-EXCALIDRAW-853#CASE-2
        s = eb.Scene(seed=1)
        aid = s.arrow(s.box("A", (0, 0)), s.box("B", (400, 0)), paint="red")
        el = next(e for e in s.elements if e["id"] == aid)
        self.assertEqual(el["strokeColor"], eb.STROKE["red"])

    def test_a_1x_item_key_is_refused_with_the_accepted_names(self):  # verifies: REQ-EXCALIDRAW-853#CASE-3
        with self.assertRaises(ValueError) as ctx:
            eb.Scene(seed=1).row([{"text": "a", "fill": "blue"}], (0, 0))
        self.assertIn("fill", str(ctx.exception))
        self.assertIn("paint", str(ctx.exception))

    def test_arrange_forms_agree_with_their_wrappers(self):
        a, b = eb.Scene(seed=1), eb.Scene(seed=1)
        grid = a.grid(["1", "2", "3", "4"], (0, 0), 2)
        arranged = b.arrange(["1", "2", "3", "4"], (0, 0), across=2)
        self.assertEqual([self._shape(a, i) for i in grid],
                         [self._shape(b, i) for i in arranged])
        self.assertEqual(a.rect(grid[3]), eb.Rect(200, 100, 160, 70))

    def test_bad_values_raise_early(self):
        s = eb.Scene(seed=1)
        for build in (lambda: s.box("x", (0, 0), shape="blob"),
                      lambda: s.box("x", (1, 2, 3)),
                      lambda: s.frame((0, 0)),
                      lambda: s.arrange(["a"], (0, 0), across="z"),
                      lambda: s.pipeline([("a", "blob")], (0, 0)),
                      lambda: s.arrow(s.box("a", (0, 0)), s.box("b", (400, 0)), heads="up"),
                      lambda: eb.Gates(bogus="error"),
                      lambda: eb.Gates(crossing="loud"),
                      lambda: eb.Scene(typeface="comic")):
            with self.assertRaises(ValueError):
                build()
        with self.assertRaises(TypeError):
            s.box("x", (0, 0), paint=3)

    def test_gates_strict_sets_every_defect_gate_to_error(self):
        strict = eb.Gates.strict().modes
        design = {"focus", "orthogonal", "small_text"}
        self.assertEqual({strict[n] for n in strict if n not in design}, {"error"})
        self.assertEqual({strict[n] for n in design}, {"warn"})
        default = eb.Gates().modes
        self.assertEqual(default["overlap"], "error")
        self.assertEqual(default["crossing"], "warn")

    def test_a_dark_fill_gets_a_label_that_reads(self):  # verifies: REQ-EXCALIDRAW-853#CASE-4
        from excalidraw_engine.style import contrast
        s = eb.Scene(seed=1)
        dark = s.box("archived", (0, 0), paint="#5c2d91")
        light = s.box("exists", (300, 0), paint="blue")
        told = s.box("told", (600, 0), paint="#5c2d91", font=eb.Font(color="#ffec99"))
        by_id = {e["id"]: e for e in s.elements}
        ink = {n: by_id[by_id[n]["boundElements"][0]["id"]]["strokeColor"]
               for n in (dark, light, told)}
        self.assertEqual(ink[dark], "#ffffff")
        self.assertGreaterEqual(contrast(ink[dark], "#5c2d91"), 4.5)
        self.assertEqual(ink[light], eb.STROKE["black"], "a palette tint keeps black")
        self.assertEqual(ink[told], "#ffec99", "a colour the caller gives wins")


class TestReferenceDocs(unittest.TestCase):
    """The snippets in the contract and references are what an assistant copies. A
    stale one is a broken generator waiting to be written, and nothing runs it."""

    SKILL_DIR = os.path.join(HERE, "..")
    REMOVED_1X = ("fill=", "font_size=", "_check=", "allow_overlap", "allow_short_arrows",
                  "hand_drawn", "gap_x=", "._geom")

    def _python_blocks(self):
        paths = glob.glob(os.path.join(self.SKILL_DIR, "references", "*.md"))
        paths += glob.glob(os.path.join(self.SKILL_DIR, "SKILL*.md"))
        for path in sorted(paths):
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            for block in text.split("```python\n")[1:]:
                yield os.path.basename(path), block.split("```", 1)[0]

    def test_every_python_snippet_parses_and_uses_the_current_api(self):
        blocks = list(self._python_blocks())
        self.assertTrue(blocks, "no python snippets found")
        for name, code in blocks:
            _ast.parse(code, filename=name)
            for old in self.REMOVED_1X:
                self.assertNotIn(old, code, "%s still shows the 1.x %r" % (name, old))

    def test_the_minimal_example_runs_gate_clean(self):
        with open(os.path.join(self.SKILL_DIR, "references", "builder_api.md"),
                  encoding="utf-8") as fh:
            text = fh.read()
        section = text.split("## Minimal example", 1)[1]
        code = section.split("```python\n", 1)[1].split("```", 1)[0]
        with tempfile.TemporaryDirectory() as d:
            code = code.replace('out_dir="docs"', "out_dir=%r" % d)
            namespace = {}
            exec(compile(code, "builder_api.md", "exec"), namespace)
            self.assertTrue(os.path.exists(os.path.join(d, "auth_flow.excalidraw")))
        self.assertEqual(_all_gates(namespace["s"]), {})
        for check in ("check_focus", "check_node_budget", "check_orthogonal_arrows",
                      "check_small_text"):
            self.assertEqual(getattr(namespace["s"], check)(), [], check)


class CasesExcalidraw031(unittest.TestCase):  # tested-by: REQ-EXCALIDRAW-847
    def test_check_arrow_crossings_returns_items_without_saving(self):  # verifies: REQ-EXCALIDRAW-847#CASE-4
        s = eb.Scene(seed=99)
        left = s.box("L", (0, 0, 80, 40))
        s.box("M", (200, 0, 80, 40))
        right = s.box("R", (400, 0, 80, 40))
        s.arrow(left, right)                 # straight line passes through M
        crossings = s.check_arrow_crossings()
        self.assertEqual(len(crossings), 1)
        self.assertEqual(s.check_text_overflow(), [])   # an unaffected check stays clean


    def test_overlap_check_sees_a_box_that_strayed_into_a_frame(self):  # verifies: REQ-EXCALIDRAW-847#CASE-5
        s = eb.Scene(seed=99)
        a = s.box("a", (0, 0, 80, 40))
        b = s.box("b", (400, 0, 80, 40))
        s.enclose([a, b], label="the pair")
        s.box("stray", (200, 0, 80, 40))                # inside the frame, not in it
        self.assertEqual(s.check_overlaps(), [("stray", "the pair")])


class CasesExcalidraw033(unittest.TestCase):  # tested-by: ARCH-EXCALIDRAW-033
    def test_legend_and_glossary_decode_colours_and_terms_on_the_canvas(self):  # verifies: ARCH-EXCALIDRAW-033#CASE-1
        s = eb.Scene(seed=99, roles={"engine": "violet", "plan": "indigo"})
        a = s.box("the plan", (0, 0), paint="plan")
        b = s.box("the engine", (300, 0), paint="engine")
        s.arrow(a, b, label="checks")
        s.legend(at=(0, 200))
        s.glossary([("SSOT", "single source of truth")], (300, 200))
        self.assertEqual(s.check_legend_coverage(), [])
        texts = [e.get("text") for e in s.elements if e.get("type") == "text"]
        self.assertIn("engine", texts)
        self.assertIn("SSOT — single source of truth", texts)
        with tempfile.TemporaryDirectory() as d:
            s.save("decodable", out_dir=d, gates=eb.Gates(legend="error"))

    def test_explainer_example_is_a_decodable_teaching_diagram(self):  # verifies: ARCH-EXCALIDRAW-033#CASE-2  # verifies: REQ-EXCALIDRAW-862#CASE-5
        path = os.path.join(EXAMPLES_DIR, "make_explainer.py")
        captured = {}
        original_save = eb.Scene.save

        def fake_save(self, *a, **k):
            captured["scene"] = self
            return ("(stubbed).excalidraw", "(stubbed).html")

        eb.Scene.save = fake_save
        try:
            runpy.run_path(path, run_name="__main__")
        finally:
            eb.Scene.save = original_save
        s = captured["scene"]
        # a legend was rendered and decodes every fill in use
        self.assertTrue(s._legend_colours, "explainer renders no legend")
        self.assertEqual(s.check_legend_coverage(), [])
        # a glossary box is on the canvas
        self.assertTrue(any("glossary" in lab for *_, lab in s._nodes),
                        "explainer renders no glossary")
        # it opens with a title-sized heading
        sizes = [e.get("fontSize", 0) for e in s.elements if e.get("type") == "text"]
        self.assertTrue(any(sz >= 28 for sz in sizes), "explainer has no title")
        # the teaching shape: one takeaway, a numbered main path, two WHY notes,
        # and a technical second tier under everyday names
        texts = [e.get("text") or "" for e in s.elements if e.get("type") == "text"]
        self.assertEqual(sum(t.startswith("Takeaway:") for t in texts), 1)
        self.assertTrue(any(t.startswith("① ") for t in texts), "no numbered step")
        self.assertTrue(any(t.startswith("⑤ ") for t in texts), "the path is not numbered")
        self.assertEqual(len(s._leaders), 2, "explainer has no margin notes")
        self.assertTrue(s._sublabels, "explainer shows no technical sublabel")

# ---------------------------------------------------------------------------
# pack() — the auto-layout. Every case here asserts the SEVEN inspection checks
# come back empty, because a layout that merely runs is worth nothing: the whole
# point of computing the coordinates is that the result is readable. The graphs
# below are deliberately different shapes, so passing is not one hand-tuned case.
# ---------------------------------------------------------------------------
def _all_gates(scene):
    """Every inspection check, as {name: offenders} for the ones that fired."""
    checks = {
        "overlaps": scene.check_overlaps(),
        "crossings": scene.check_arrow_crossings(),
        "text_overflow": scene.check_text_overflow(),
        "text_overlaps": scene.check_text_overlaps(),
        "short_arrows": scene.check_short_arrows(),
        "label_fit": scene.check_arrow_label_fit(),
        "legend": scene.check_legend_coverage(),
    }
    return {name: hits for name, hits in checks.items() if hits}


class CasesExcalidraw034(unittest.TestCase):  # tested-by: REQ-EXCALIDRAW-851  # tested-by: REQ-EXCALIDRAW-858
    """pack() lays a described graph out cleanly, whatever shape it has."""

    # a 13-node graph with two groups, a back edge and a layer-skipping edge —
    # the shape the requirement's CASE-1 names
    NODES = [{"id": i} for i in
             ("ask", "match", "read", "write", "layer", "order", "route",
              "gate", "scene", "html", "edit", "ci", "ship")]
    EDGES = [
        {"src": "ask", "dst": "match", "label": "triggers"},
        {"src": "match", "dst": "read"},
        {"src": "read", "dst": "write"},
        {"src": "write", "dst": "layer", "label": "no coordinates"},
        {"src": "layer", "dst": "order"},
        {"src": "order", "dst": "route"},
        {"src": "route", "dst": "gate"},
        {"src": "gate", "dst": "scene", "label": "clean"},
        {"src": "gate", "dst": "html"},
        {"src": "gate", "dst": "write", "label": "not clean: try again"},   # back
        {"src": "scene", "dst": "edit", "label": "still editable"},
        {"src": "scene", "dst": "ci"},
        {"src": "ci", "dst": "ship"},
        {"src": "ask", "dst": "ship", "dashed": True},                      # skips
    ]
    GROUPS = [{"label": "what the skill decides", "members": ["read", "write"]},
              {"label": "what pack() does", "members": ["layer", "order", "route"]}]

    def test_layered_graph_with_feedback_edge_is_gate_clean(self):  # verifies: ARCH-EXCALIDRAW-034#CASE-1
        for direction in ("LR", "TB"):
            s = eb.Scene(seed=11)
            placed = s.pack(self.NODES, self.EDGES, groups=self.GROUPS,
                            options=eb.PackOptions(direction=direction))
            self.assertEqual(len(placed), len(self.NODES))
            self.assertEqual(_all_gates(s), {}, "%s layout is not clean" % direction)

    def test_a_second_feedback_graph_of_a_different_shape_is_also_clean(self):  # verifies: ARCH-EXCALIDRAW-034#CASE-2
        # the point of this one: it is NOT the graph the implementation was
        # tuned against. Two back edges at different spans, one forward edge that
        # skips a layer, no groups. A layout that only passes on its own example
        # is the "three toy graphs pass, the fourth does not" failure.
        nodes = [{"id": c} for c in "abcdefg"]
        edges = [{"src": "a", "dst": "b"}, {"src": "b", "dst": "c"},
                 {"src": "c", "dst": "d"}, {"src": "d", "dst": "e"},
                 {"src": "e", "dst": "f"}, {"src": "f", "dst": "g"},
                 {"src": "f", "dst": "b", "label": "retry"},        # mid-flow back
                 {"src": "g", "dst": "a", "label": "restart"},      # full-span back
                 {"src": "b", "dst": "e", "label": "fast path"}]    # forward skip
        for direction in ("LR", "TB"):
            s = eb.Scene(seed=12)
            s.pack(nodes, edges, options=eb.PackOptions(direction=direction))
            self.assertEqual(_all_gates(s), {}, "%s layout is not clean" % direction)

    def test_back_edges_are_routed_never_drawn_straight(self):  # verifies: REQ-EXCALIDRAW-851#CASE-1
        # barycenter ordering minimises edge-EDGE crossings; the gate measures an
        # edge cutting through a BOX. Routing is what keeps them apart, so assert
        # the back edge really became an unbound routed path and not an arrow.
        s = eb.Scene(seed=13)
        s.pack([{"id": "a"}, {"id": "b"}, {"id": "c"}],
               [{"src": "a", "dst": "b"}, {"src": "b", "dst": "c"},
                {"src": "c", "dst": "a", "label": "loop"}])
        arrows = [e for e in s.elements if e.get("type") == "arrow"]
        bound = [e for e in arrows if e.get("startBinding") and e.get("endBinding")]
        routed = [e for e in arrows if not e.get("startBinding")]
        self.assertEqual(len(bound), 2, "the two forward edges stay bound arrows")
        self.assertEqual(len(routed), 1, "the back edge is routed, not bound")
        self.assertGreater(len(routed[0]["points"]), 2, "a routed edge turns corners")

    def test_a_long_chain_does_not_recurse(self):  # verifies: ARCH-EXCALIDRAW-034#CASE-3  # verifies: REQ-EXCALIDRAW-851#CASE-2
        # longest-path layering over 200 chained nodes: Kahn's algorithm, so the
        # depth of the graph never becomes the depth of the Python stack
        s = eb.Scene(seed=14)
        nodes = [{"id": "n%d" % i} for i in range(200)]
        edges = [{"src": "n%d" % i, "dst": "n%d" % (i + 1)} for i in range(199)]
        s.pack(nodes, edges)
        self.assertEqual(_all_gates(s), {})

    def test_disconnected_components_and_an_isolated_node(self):  # verifies: ARCH-EXCALIDRAW-034#CASE-3
        s = eb.Scene(seed=15)
        s.pack([{"id": c} for c in "abcdef"] + [{"id": "solo"}],
               [{"src": "a", "dst": "b"}, {"src": "b", "dst": "c"},
                {"src": "d", "dst": "e"}, {"src": "e", "dst": "f"}])
        self.assertEqual(_all_gates(s), {})

    def test_a_wide_fan_out_and_back_in(self):  # verifies: ARCH-EXCALIDRAW-034#CASE-3
        s = eb.Scene(seed=16)
        fan = [{"id": "w%d" % i} for i in range(12)]
        s.pack([{"id": "in"}] + fan + [{"id": "out"}],
               [{"src": "in", "dst": w["id"]} for w in fan]
               + [{"src": w["id"], "dst": "out"} for w in fan])
        self.assertEqual(_all_gates(s), {})

    def test_a_long_edge_label_widens_its_gap_instead_of_crowding(self):  # verifies: REQ-EXCALIDRAW-851#CASE-3
        s = eb.Scene(seed=17)
        s.pack([{"id": "a"}, {"id": "b"}],
               [{"src": "a", "dst": "b",
                 "label": "consumers receive it eventually"}])
        self.assertEqual(s.check_arrow_label_fit(), [])

    def test_roles_and_shapes_reach_the_elements(self):  # verifies: REQ-EXCALIDRAW-851#CASE-4
        s = eb.Scene(seed=18, roles={"gate": "orange"})
        s.pack([{"id": "a", "label": "start", "kind": "terminator"},
                {"id": "b", "label": "ok?", "kind": "decision", "fill": "gate"}],
               [{"src": "a", "dst": "b"}])
        kinds = [e["type"] for e in s.elements if e.get("type") in ("rectangle", "diamond")]
        self.assertIn("diamond", kinds, "kind='decision' must reach the element")
        self.assertIn(eb.FILL["orange"], [e.get("backgroundColor") for e in s.elements])

    def test_a_malformed_graph_raises_valueerror_not_something_else(self):  # verifies: ARCH-EXCALIDRAW-034#CASE-4  # verifies: REQ-EXCALIDRAW-851#CASE-5
        for build, why in (
                (lambda: eb.Scene(seed=19).pack([], []), "no nodes"),
                (lambda: eb.Scene(seed=19).pack([{"id": "a"}, {"id": "a"}], []),
                 "duplicate id"),
                (lambda: eb.Scene(seed=19).pack([{"id": "a"}],
                                                [{"src": "a", "dst": "ghost"}]),
                 "edge to an unknown node"),
                (lambda: eb.Scene(seed=19).pack([{"id": "a"}],
                                                [{"src": "a", "dst": "a"}]),
                 "self-edge"),
                (lambda: eb.Scene(seed=19).pack([{"id": ""}], []), "empty id"),
                (lambda: eb.Scene(seed=19).pack([{"id": "a"}], [],
                                                options=eb.PackOptions(direction="up")),
                 "bad direction"),
        ):
            with self.assertRaises(ValueError, msg=why):
                build()


    WHOLE = ([{"id": "a", "label": "a label that wraps onto lines", "step": 1},
              {"id": "b", "sublabel": "b.py"}, {"id": "c"}],
             [{"src": "a", "dst": "b", "label": "go"}, {"src": "b", "dst": "c"},
              {"src": "c", "dst": "a", "label": "back"}, {"src": "a", "dst": "b"}],
             [{"label": "Area", "members": ["b", "c"]}])

    def _pack_whole(self, style="straight"):
        nodes, edges, groups = self.WHOLE
        s = eb.Scene(seed=3)
        s.title("drawn before pack()", (0, -200))
        return s.pack(nodes, edges, groups=groups, options=eb.PackOptions(edge_style=style))

    def test_a_whole_drawing_raises_no_alarm(self):  # verifies: REQ-EXCALIDRAW-863#CASE-1
        for style in ("straight", "orthogonal"):
            self.assertEqual(sorted(self._pack_whole(style)), ["a", "b", "c"])

    def test_overlapping_boxes_do_not_hide_a_connector(self):  # verifies: REQ-EXCALIDRAW-863#CASE-1
        # two boxes on one spot are the overlap gate's finding, not a missing edge
        from excalidraw_engine.complete import left_out
        s = eb.Scene(seed=3)
        placed = {n: s.box(n, at) for n, at in (("a", (0, 0, 100, 50)), ("b", (0, 0, 100, 50)),
                                                ("c", (300, 0, 100, 50)))}
        s.path([(100, 25), (300, 25)])
        nodes = [{"id": n} for n in placed]
        for src, lost in (("a", []), ("b", []), ("c", ["edge 'c' -> 'a'"])):
            edge = {"src": src, "dst": "a" if src == "c" else "c"}
            self.assertEqual(left_out(s, s.elements, placed, nodes, [edge], []), lost)

    def test_whatever_the_drawing_lacks_is_named(self):  # verifies: REQ-EXCALIDRAW-863#CASE-2  # verifies: REQ-EXCALIDRAW-863#CASE-3
        # each step is broken in turn, as a bug in it would
        from excalidraw_engine import pack
        arrow, label = eb.Scene.arrow, eb.Scene.label

        def one_arrow(scene, a, b, **kw):       # the second a -> b is never drawn
            if not any(e["type"] == "arrow" and e["startBinding"]
                       and e["startBinding"]["elementId"] == a for e in scene.elements):
                return arrow(scene, a, b, **kw)
        for owner, name, broken, style, lost in (
                (pack._PackRun, "_route", lambda *a, **k: None, "straight", "edge 'c' -> 'a'"),
                (pack._PackRun, "_bus", lambda *a, **k: None, "orthogonal", "edge 'b' -> 'c'"),
                (pack._PackRun, "enclose", lambda *a, **k: None, "straight", "group 'Area'"),
                (eb.Scene, "arrow", one_arrow, "straight", "edge 'a' -> 'b'"),
                (eb.Scene, "_arrow_label", lambda *a, **k: None, "straight",
                 "the label of edge 'a' -> 'b'"),
                (eb.Scene, "label", lambda s, t, *a, **k: label(s, "other", *a, **k), "straight",
                 "group 'Area'"),
                (pack, "fit_text", lambda t, **k: ("cut", 150, 58), "straight",
                 "the text of node 'a'")):
            with mock.patch.object(owner, name, broken):
                with self.assertRaisesRegex(ValueError, "left out: .*" + lost):
                    self._pack_whole(style)

    def test_a_group_that_would_lose_a_member_is_refused(self):  # verifies: REQ-EXCALIDRAW-851#CASE-5
        for members, why in ((["a", "ghost"], "'Area' names 'ghost'"),
                             (["ghost"], "'Area' names 'ghost'"),
                             ([], "'Area' has no members")):
            with self.assertRaisesRegex(ValueError, why):
                eb.Scene(seed=19).pack([{"id": "a"}], groups=[{"label": "Area",
                                                              "members": members}])

    def test_a_node_outside_a_group_stays_outside_its_frame(self):  # verifies: REQ-EXCALIDRAW-851#CASE-6
        nodes = [{"id": i} for i in ("c", "cart", "q", "pay", "back", "paid", "ship")]
        edges = [{"src": "c", "dst": "cart"}, {"src": "cart", "dst": "q"},
                 {"src": "q", "dst": "pay"}, {"src": "q", "dst": "back"},
                 {"src": "pay", "dst": "paid"}, {"src": "paid", "dst": "ship"}]
        s = eb.Scene(seed=19)
        s.pack(nodes, edges, groups=[{"label": "checkout",
                                      "members": ["cart", "q", "pay", "paid"]}],
               options=eb.PackOptions(direction="TB"))
        self.assertEqual(s.check_overlaps(), [])

    def test_a_feedback_edge_avoids_its_targets_bus(self):  # verifies: ARCH-EXCALIDRAW-034#CASE-5
        # the README's ratchet graph: the strip under "cmp" carries its bus, so a
        # feedback edge entering through it cut the branch to "rose". No gate sees
        # one connector crossing another, so the geometry is asserted here
        from excalidraw_engine.sides import crossings
        nodes = [{"id": n} for n in ("corpus", "pack", "count", "base", "ok", "rose", "fell")]
        nodes.append({"id": "cmp", "kind": "decision"})
        edges = [{"src": a, "dst": b} for a, b in (
            ("corpus", "pack"), ("pack", "count"), ("count", "cmp"), ("base", "cmp"),
            ("cmp", "ok"), ("cmp", "rose"), ("cmp", "fell"), ("fell", "base"))]
        s = eb.Scene(seed=29)
        s.pack(nodes, edges, options=eb.PackOptions(direction="TB", edge_style="orthogonal"))
        self.assertEqual(crossings([e for e in s.elements if not e.get("polygon")])[1], 0)

    def test_a_frame_caption_dodges_the_arrows_entering_the_group(self):  # verifies: REQ-EXCALIDRAW-851#CASE-7
        nodes = [{"id": i} for i in ("in", "a", "b", "c")]
        edges = [{"src": "in", "dst": n, "label": n} for n in ("a", "b", "c")]
        s = eb.Scene(seed=19)
        s.pack(nodes, edges, groups=[{"label": "a caption long enough to meet the arrows",
                                      "members": ["a", "b", "c"]}],
               options=eb.PackOptions(direction="TB"))
        self.assertEqual(s.check_arrow_crossings(), [])


    def test_a_node_carries_its_own_font(self):  # verifies: REQ-EXCALIDRAW-858#CASE-1
        nodes = [{"id": "a", "label": "a long label at a larger size",
                  "font": {"size": 20, "color": "#e03131"}},
                 {"id": "b", "fill": "#5c2d91"}]
        s = eb.Scene(seed=3)
        placed = s.pack(nodes, [{"src": "a", "dst": "b"}])
        by_id = {e["id"]: e for e in s.elements}
        text = {n: by_id[by_id[placed[n]]["boundElements"][0]["id"]] for n in "ab"}
        self.assertEqual(text["a"]["fontSize"], 20)
        self.assertEqual(text["a"]["strokeColor"], "#e03131")
        self.assertEqual(text["b"]["strokeColor"], "#ffffff", "dark fill, no font given")
        self.assertEqual(s.check_text_overflow(), [], "the box is sized at the node's size")

    def test_a_decision_holds_its_question_inside_the_rhombus(self):  # verifies: REQ-EXCALIDRAW-858#CASE-2
        s = eb.Scene(seed=3)
        placed = s.pack([{"id": "q", "kind": "decision",
                          "label": "Is the customer already signed in?"}])
        by_id = {e["id"]: e for e in s.elements}
        shape = by_id[placed["q"]]
        text = by_id[shape["boundElements"][0]["id"]]
        self.assertIn("\n", text["text"], "the question wraps to two lines")
        # the text box's corner, against the rhombus |dx|/(w/2) + |dy|/(h/2) <= 1
        reach = text["width"] / shape["width"] + text["height"] / shape["height"]
        self.assertLessEqual(reach, 0.86)

    def test_a_graph_description_carries_a_node_font(self):  # verifies: REQ-EXCALIDRAW-858#CASE-3
        spec = {"name": "fonts", "seed": 3,
                "nodes": [{"id": "a", "font": {"size": 18, "color": "#1971c2"}},
                          {"id": "b"}],
                "edges": [{"src": "a", "dst": "b"}]}
        with tempfile.TemporaryDirectory() as d:
            scene_path = eb.scene_from_spec(spec, d)[0]
            with open(scene_path, encoding="utf-8") as f:
                texts = {e["text"]: e for e in json.load(f)["elements"]
                         if e["type"] == "text"}
        self.assertEqual((texts["a"]["fontSize"], texts["a"]["strokeColor"]),
                         (18, "#1971c2"))
        self.assertEqual(texts["b"]["fontSize"], 16, "a node without one keeps the default")

    @staticmethod
    def _legs(scene):
        """Every unbound connector as (its first point, [its legs])."""
        out = []
        for e in scene.elements:
            if e.get("type") == "arrow" and not e.get("startBinding"):
                pts = [(e["x"] + px, e["y"] + py) for px, py in e["points"]]
                out.append((pts[0], list(zip(pts, pts[1:]))))
        return out

    def test_a_wide_fan_out_becomes_a_bus(self):  # verifies: REQ-EXCALIDRAW-858#CASE-4
        # one hub fanning out to eight leaves, laid out both ways. Unbound
        # legs are invisible to the crossing gate, so the geometry is asserted here
        from excalidraw_engine.geometry import seg_rect_overlap
        kids = ["leaf %d" % i for i in range(8)]
        nodes = [{"id": "hub"}] + [{"id": k} for k in kids]
        edges = [{"src": "hub", "dst": k, "label": "feeds" if i % 3 == 0 else None}
                 for i, k in enumerate(kids)]
        for direction in ("LR", "TB"):
            s = eb.Scene(seed=5)
            s.pack(nodes, edges, options=eb.PackOptions(direction=direction,
                                                        edge_style="orthogonal"))
            self.assertEqual(_all_gates(s), {}, direction)
            legs = self._legs(s)
            self.assertEqual(len(legs), 8, "every edge is a bus branch")
            self.assertEqual(len({first for first, _ in legs}), 1, "one shared stub")
            for _, path in legs:
                for p, q in path:
                    self.assertTrue(p[0] == q[0] or p[1] == q[1], "a leg is not square")
                    for x, y, w, h, _shape in s._geom.values():
                        self.assertEqual(seg_rect_overlap(
                            p, q, (x + 4, y + 4, w - 8, h - 8)), 0, direction)

    def test_a_bus_nested_in_another_never_crosses_it(self):  # verifies: REQ-EXCALIDRAW-858#CASE-5
        # c0's bus spans c5's in both layouts. Ranking trunks by position instead
        # of by span puts the wider one nearer and crosses them twice
        kids = ["c%d" % i for i in range(8)]
        nodes = [{"id": n} for n in ["root"] + kids + ["t0", "t1", "t2"]]
        edges = [{"src": "root", "dst": c} for c in kids] + [
            {"src": "c0", "dst": "t0"}, {"src": "c0", "dst": "t1"},
            {"src": "c5", "dst": "t2"}]
        for direction in ("LR", "TB"):
            s = eb.Scene(seed=5)
            s.pack(nodes, edges, options=eb.PackOptions(direction=direction,
                                                        edge_style="orthogonal"))
            self.assertEqual(_all_gates(s), {}, direction)
            buses = self._legs(s)
            for i, (o1, a) in enumerate(buses):
                for o2, b in buses[i + 1:]:
                    if o1 == o2:
                        continue                # siblings share their trunk
                    for h, v in [(m, n) for m in a for n in b] + [(n, m) for m in a for n in b]:
                        if h[0][1] != h[1][1] or v[0][0] != v[1][0]:
                            continue
                        x, y = v[0][0], h[0][1]
                        crossed = (min(h[0][0], h[1][0]) < x < max(h[0][0], h[1][0])
                                   and min(v[0][1], v[1][1]) < y < max(v[0][1], v[1][1]))
                        self.assertFalse(crossed, "%s: two buses cross" % direction)

    def test_a_graph_description_picks_the_edge_style(self):  # verifies: REQ-EXCALIDRAW-858#CASE-6
        spec = {"seed": 3, "edge_style": "orthogonal",
                "nodes": [{"id": n} for n in "abcd"],
                "edges": [{"src": "a", "dst": n} for n in "bcd"]}
        with tempfile.TemporaryDirectory() as d:
            with open(eb.scene_from_spec(spec, d)[0], encoding="utf-8") as f:
                arrows = [e for e in json.load(f)["elements"] if e["type"] == "arrow"]
            self.assertTrue(arrows)
            self.assertTrue(all(e["startBinding"] is None for e in arrows))
            with self.assertRaises(ValueError):
                eb.scene_from_spec(dict(spec, edge_style="curvy"), d)

    def test_every_placed_node_carries_its_id(self):  # verifies: REQ-EXCALIDRAW-858#CASE-7
        spec = {"seed": 3, "nodes": [{"id": "start", "label": "Read input"},
                                     {"id": "q", "kind": "decision"}, {"id": "io", "kind": "data"}],
                "edges": [{"src": "start", "dst": "q"}, {"src": "q", "dst": "io"}]}
        with tempfile.TemporaryDirectory() as d:
            with open(eb.scene_from_spec(spec, d)[0], encoding="utf-8") as f:
                elements = json.load(f)["elements"]
        tagged = {e["customData"]["id"]: e for e in elements if "customData" in e}
        self.assertEqual(sorted(tagged), ["io", "q", "start"])
        texts = {e["containerId"]: e["text"] for e in elements
                 if e["type"] == "text" and e.get("containerId")}
        self.assertEqual(texts[tagged["start"]["id"]], "Read input", "the id is on the shape")

    def test_a_back_edge_between_neighbouring_layers_loops_instead_of_retracing(self):
        # both legs of the route used to share one channel, so the connector went
        # down and came back up the same vertical line: a stub, not a loop
        s = eb.Scene(seed=19)
        s.pack([{"id": "a"}, {"id": "b"}],
               [{"src": "a", "dst": "b"}, {"src": "b", "dst": "a", "label": "back"}])
        routed = [e for e in s.elements if e.get("type") == "arrow"
                  and len(e.get("points") or []) > 2]
        self.assertEqual(len(routed), 1)
        xs = {round(e["x"] + px) for e in routed for px, _ in e["points"]}
        self.assertGreaterEqual(len(xs), 4, "the route retraces a single channel")


class CasesExcalidrawSceneVerb(unittest.TestCase):  # tested-by: REQ-EXCALIDRAW-850
    """`scene --from-json` — the coordinate-free path from JSON to both files."""

    BUILDER = os.path.join(HERE, "excalidraw_builder.py")

    GRAPH = {
        "name": "from_json",
        "title": "A described system",
        "subtitle": "Left to right.",
        "direction": "LR",
        "seed": 21,
        "roles": {"step": "blue", "gate": "orange"},
        "nodes": [{"id": "a", "label": "ingest", "fill": "step"},
                  {"id": "b", "label": "parse", "fill": "step"},
                  {"id": "c", "label": "ok?", "fill": "gate", "kind": "decision"},
                  {"id": "d", "label": "store", "fill": "step"}],
        "edges": [{"src": "a", "dst": "b"}, {"src": "b", "dst": "c"},
                  {"src": "c", "dst": "d", "label": "yes"},
                  {"src": "c", "dst": "a", "label": "no: read it again"}],
        "groups": [{"label": "the pipeline", "members": ["a", "b"]}],
        "legend": True,
        "glossary": [["gate", "a check that can fail the build"]],
    }

    def _write(self, directory, spec, name="graph.json"):
        path = os.path.join(directory, name)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(spec, fh)
        return path

    def test_a_coordinate_free_graph_writes_both_files_gate_clean(self):  # verifies: REQ-EXCALIDRAW-850#CASE-1
        with tempfile.TemporaryDirectory() as d:
            spec = self._write(d, self.GRAPH)
            pj, ph = eb.scene_from_json(spec, out_dir=d)
            self.assertTrue(os.path.exists(pj) and os.path.exists(ph))
            with open(pj, encoding="utf-8") as fh:
                scene = json.load(fh)
            self.assertEqual(scene["type"], "excalidraw")
            self.assertTrue(scene["elements"])
            # nothing in the description carried a coordinate; every x/y in the
            # scene was computed by pack()
            described = json.dumps(self.GRAPH)
            self.assertNotIn('"x"', described)
            self.assertNotIn('"y"', described)
            self.assertTrue(any("x" in e for e in scene["elements"]))

    def test_the_same_description_twice_is_byte_identical(self):  # verifies: REQ-EXCALIDRAW-850#CASE-2
        with tempfile.TemporaryDirectory() as d:
            spec = self._write(d, self.GRAPH)
            first, _ = eb.scene_from_json(spec, out_dir=os.path.join(d, "one"))
            second, _ = eb.scene_from_json(spec, out_dir=os.path.join(d, "two"))
            with open(first, "rb") as fa, open(second, "rb") as fb:
                self.assertEqual(fa.read(), fb.read())

    def test_the_legend_and_glossary_land_below_the_diagram(self):  # verifies: REQ-EXCALIDRAW-850#CASE-3
        with tempfile.TemporaryDirectory() as d:
            spec = self._write(d, self.GRAPH)
            pj, _ = eb.scene_from_json(spec, out_dir=d)
            with open(pj, encoding="utf-8") as fh:
                texts = [e.get("text") for e in json.load(fh)["elements"]
                         if e.get("type") == "text"]
            self.assertIn("A described system", texts)
            self.assertIn("What the colours mean", texts)
            self.assertIn("gate — a check that can fail the build", texts)

    def test_a_malformed_description_exits_1_with_one_readable_line(self):  # verifies: REQ-EXCALIDRAW-850#CASE-4
        cases = {
            "not-json": "{oops",
            "not-an-object": "[1, 2, 3]",
            "no-nodes": '{"nodes": []}',
            "unknown-node": '{"nodes": [{"id": "a"}], "edges": [{"src": "a", "dst": "z"}]}',
            "edges-not-a-list": '{"nodes": [{"id": "a"}], "edges": 3}',
        }
        with tempfile.TemporaryDirectory() as d:
            for name, body in cases.items():
                path = os.path.join(d, name + ".json")
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(body)
                r = subprocess.run(
                    [sys.executable, "-X", "utf8", self.BUILDER,
                     "scene", "--from-json", path, "-o", d],
                    capture_output=True, text=True)
                self.assertEqual(r.returncode, 1, "%s: %s" % (name, r.stderr))
                self.assertTrue(r.stderr.startswith("error: "), r.stderr)
                self.assertNotIn("Traceback", r.stderr)

    def test_a_wrong_entry_is_named_by_its_list_and_index(self):  # verifies: REQ-EXCALIDRAW-850#CASE-6
        ok = {"id": "a"}
        for spec, why in (({"nodes": [ok, None]}, r"nodes\[1\] must be an object, not null"),
                          ({"nodes": [ok], "edges": ["a"]}, r'edges\[0\] must be an object, not "a"'),
                          ({"nodes": [ok], "groups": [7]}, r"groups\[0\] must be an object"),
                          ({"nodes": [ok], "groups": [{"members": "a"}]}, r"groups\[0\]\.members"),
                          ({"nodes": [ok], "notes": [None]}, r"notes\[0\] must be an object"),
                          ({"nodes": [ok], "glossary": [None]}, r"glossary\[0\] must be a \[term"),
                          ({"nodes": [ok], "glossary": [["term"]]}, r"glossary\[0\] needs a term"),
                          ({"nodes": [ok], "roles": ["blue"]}, "'roles' must be an object")):
            with self.assertRaisesRegex(ValueError, why):
                eb.scene_from_spec(spec, HERE)

    def test_a_value_of_the_wrong_type_is_named_by_its_key(self):  # verifies: REQ-EXCALIDRAW-850#CASE-6
        def node(**keys):
            return {"nodes": [{"id": "a"}, dict({"id": "b"}, **keys)]}
        top = {"nodes": [{"id": "a"}]}
        for spec, why in ((dict(top, gap=None), ": gap must be a number, not null"),
                          (dict(top, seed=[1]), r": seed must be a number, not \[1\]"),
                          (dict(top, accent={}), ": accent must be a colour"),
                          (dict(top, roles={"svc": 5}), r": roles\.svc must be a colour or a role, not 5"),
                          (node(fill=True), r"nodes\[1\]\.fill must be a colour or a role, not true"),
                          (node(kind=["process"]), r"nodes\[1\]\.kind must be a shape name"),
                          (node(step={}), r"nodes\[1\]\.step must be a number"),
                          (node(max_chars=None), r"nodes\[1\]\.max_chars must be a number, not null"),
                          (node(w=-1), r"nodes\[1\]\.w must be more than 0, not -1"),
                          (node(w=[]), r"nodes\[1\]\.w must be a number"),
                          (node(font="big"), r"nodes\[1\]\.font must be a size or an object"),
                          (node(font={"size": "big"}), r"nodes\[1\]\.font\.size must be a number"),
                          (node(font={"bold": 1}), r"nodes\[1\]\.font: unknown key 'bold'"),
                          (dict(top, details={"a": node(fill=5)}), r"details\['a'\]: nodes\[1\]\.fill")):
            with self.assertRaisesRegex(ValueError, why):
                eb.scene_from_spec(spec, HERE)

    def test_a_number_on_an_arrow_is_a_text(self):  # verifies: REQ-EXCALIDRAW-850#CASE-6
        for style in ("straight", "orthogonal"):
            with tempfile.TemporaryDirectory() as d:
                path = eb.scene_from_spec({"edge_style": style, "nodes": [{"id": "a"}, {"id": "b"}],
                                           "edges": [{"src": "a", "dst": "b", "label": 5}]}, d)[0]
                with open(path, encoding="utf-8") as fh:
                    self.assertIn("5", [e.get("text") for e in json.load(fh)["elements"]])

    def test_an_edge_with_another_formats_keys_names_both(self):  # verifies: REQ-EXCALIDRAW-850#CASE-7
        nodes = [{"id": "a"}, {"id": "b"}]
        for edge, why in (({"from": "a", "to": "b"}, r"edges\[0\] needs 'src' and 'dst': it has "
                                                     r"'from' instead of 'src' and 'to' instead of 'dst'"),
                          ({"src": "a", "target": "b"}, r"edges\[0\] needs 'dst': it has 'target'"),
                          ({"src": "a"}, r"edges\[0\] needs 'dst'$")):
            with self.assertRaisesRegex(ValueError, why):
                eb.scene_from_spec({"nodes": nodes, "edges": [edge]}, HERE)

    def test_the_verb_without_a_spec_exits_2_with_usage(self):  # verifies: REQ-EXCALIDRAW-850#CASE-5
        for args in (["scene"], ["scene", "--from-json"], ["scene", "-o", "out"]):
            r = subprocess.run([sys.executable, "-X", "utf8", self.BUILDER] + args,
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn("usage:", r.stderr)

    def test_the_cli_writes_both_files_and_the_other_verbs_are_untouched(self):  # verifies: REQ-EXCALIDRAW-850#CASE-1  # verifies: ARCH-EXCALIDRAW-032#CASE-5
        with tempfile.TemporaryDirectory() as d:
            spec = self._write(d, self.GRAPH)
            r = subprocess.run(
                [sys.executable, "-X", "utf8", self.BUILDER,
                 "scene", "--from-json", spec, "-o", d],
                capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(os.path.exists(os.path.join(d, "from_json.excalidraw")))
            self.assertTrue(os.path.exists(os.path.join(d, "from_json.html")))
        # the no-arg smoke test is still the smoke test, and an unknown verb
        # still exits 2 — adding a verb must not shadow either
        env = dict(os.environ, PYTHONPATH=HERE)
        smoke = subprocess.run([sys.executable, "-X", "utf8", self.BUILDER],
                               capture_output=True, text=True, env=env)
        self.assertEqual(smoke.returncode, 0, smoke.stderr)
        self.assertIn("OK smoke test", smoke.stdout)
        unknown = subprocess.run(
            [sys.executable, "-X", "utf8", self.BUILDER, "frobnicate"],
            capture_output=True, text=True)
        self.assertEqual(unknown.returncode, 2, unknown.stderr)
        self.assertIn("scene", unknown.stderr)   # the new verb is offered


class CasesExcalidrawFlip(unittest.TestCase):  # tested-by: REQ-EXCALIDRAW-859
    """An edge marked flip puts its source on the far side of its target."""

    NODES = [{"id": i, "label": i} for i in "ABCD"]

    def _pack(self, edges, nodes=None):
        s = eb.Scene(seed=1)
        s.pack(nodes or self.NODES, edges)
        by_id = {e["customData"]["id"]: e for e in s.elements if e.get("customData")}
        return s, by_id

    def test_a_flipped_source_sits_on_the_far_side_of_its_targets(self):  # verifies: REQ-EXCALIDRAW-859#CASE-1
        s, n = self._pack([{"src": "A", "dst": "C"}, {"src": "A", "dst": "D"},
                           {"src": "B", "dst": "C", "flip": True},
                           {"src": "B", "dst": "D", "flip": True}])
        self.assertLess(n["A"]["x"], n["C"]["x"])
        self.assertEqual(n["C"]["x"], n["D"]["x"])
        self.assertLess(n["C"]["x"], n["B"]["x"])
        arrows = [e for e in s.elements if e["type"] == "arrow"]
        self.assertEqual(len(arrows), 4)                        # none was routed round
        self.assertTrue(all(a.get("startBinding") and a.get("endBinding") for a in arrows))

    def test_a_flipped_arrow_still_runs_from_source_to_target(self):  # verifies: REQ-EXCALIDRAW-859#CASE-2
        s, n = self._pack([{"src": "A", "dst": "C"}, {"src": "B", "dst": "C", "flip": True}])
        arrow = next(e for e in s.elements if e["type"] == "arrow"
                     and e["startBinding"]["elementId"] == n["B"]["id"])
        self.assertEqual(arrow["endBinding"]["elementId"], n["C"]["id"])

    def test_a_target_only_flipped_edges_reach_sits_beside_its_source(self):  # verifies: REQ-EXCALIDRAW-859#CASE-3
        nodes = self.NODES + [{"id": "E", "label": "E"}]
        s, n = self._pack([{"src": "A", "dst": "C"}, {"src": "B", "dst": "C", "flip": True},
                           {"src": "B", "dst": "E", "flip": True}], nodes)
        self.assertEqual(n["E"]["x"], n["C"]["x"])              # not left behind in layer 0
        self.assertEqual(len([e for e in s.elements if e["type"] == "arrow"]), 3)

    def test_a_graph_with_no_flipped_edge_is_laid_out_exactly_as_before(self):  # verifies: REQ-EXCALIDRAW-859#CASE-4
        edges = [{"src": "A", "dst": "C"}, {"src": "B", "dst": "C"}, {"src": "C", "dst": "D"}]
        plain, _ = self._pack(edges)
        explicit, _ = self._pack([dict(e, flip=False) for e in edges])
        self.assertEqual(json.dumps(plain.elements, sort_keys=True),
                         json.dumps(explicit.elements, sort_keys=True))


class CasesOfflineViewer(unittest.TestCase):  # tested-by: REQ-EXCALIDRAW-854
    """The viewer carries its renderer. What is asserted is not "no http appears in
    the file" — the Excalidraw bundle holds URLs as string constants — but that no
    tag in the page LOADS anything remote, which is what makes it open with no
    network."""

    SCENE = {"type": "excalidraw", "elements": [], "appState": {"viewBackgroundColor": "#fff"}}

    @staticmethod
    def _loading_tags(page):
        """Every <script>/<link> tag in the page's own markup that fetches a remote
        resource. Script and style bodies are emptied first: the inlined bundle holds
        markup in string constants (an embedded tweet's widget tag, say), and those
        are text the page never acts on unless a scene carries an embed."""
        markup = re.sub(r"(<script\b[^>]*>).*?(</script>)", r"\1\2", page, flags=re.S)
        markup = re.sub(r"(<style\b[^>]*>).*?(</style>)", r"\1\2", markup, flags=re.S)
        tags = re.findall(r"<(?:script|link)\b[^>]*>", markup)
        return [t for t in tags if re.search(r'(?:src|href)="https?://', t)]

    def test_default_page_loads_nothing_remote(self):  # verifies: REQ-EXCALIDRAW-854#CASE-1
        page = html_page("demo", self.SCENE)
        self.assertEqual(self._loading_tags(page), [])
        self.assertIn('window.EXCALIDRAW_ASSET_PATH = "./"', page)
        self.assertIn("data:font/woff2;base64,", page)   # the fonts travel with it

    def test_asset_path_is_not_falsy(self):  # verifies: REQ-EXCALIDRAW-854#CASE-4
        # the bundle reads `window.EXCALIDRAW_ASSET_PATH || <unpkg>`, so an empty
        # string sends the page to the CDN for its fonts and its lazy chunk
        self.assertNotIn('window.EXCALIDRAW_ASSET_PATH = ""', html_page("d", self.SCENE))

    def test_cdn_mode_links_the_pinned_runtime(self):  # verifies: REQ-EXCALIDRAW-854#CASE-2
        page = html_page("demo", self.SCENE, offline=False)
        self.assertNotEqual(self._loading_tags(page), [])
        self.assertIn(assets.CDN + "excalidraw.production.min.js", page)
        self.assertLess(len(page), len(html_page("demo", self.SCENE)) / 10)

    def test_missing_runtime_falls_back_and_says_so(self):  # verifies: REQ-EXCALIDRAW-854#CASE-3
        err = io.StringIO()
        with mock.patch.object(assets, "available", return_value=False), \
                contextlib.redirect_stderr(err):
            page = html_page("demo", self.SCENE)
        self.assertIn(assets.CDN, page)
        self.assertIn("WARNING [viewer]", err.getvalue())

    def test_a_title_cannot_break_the_page(self):  # verifies: REQ-EXCALIDRAW-854#CASE-6
        page = html_page('a "b" <i>', self.SCENE, offline=False)
        self.assertIn('<b id="name">a &quot;b&quot; &lt;i&gt;</b>', page)
        self.assertNotIn('a "b"', page)                 # never pasted into the script raw

    def test_a_scene_without_app_state_still_opens(self):  # verifies: REQ-EXCALIDRAW-854#CASE-7
        self.assertIn("(SCENE.appState || {}).viewBackgroundColor",
                      html_page("demo", {"elements": []}, offline=False))

    def test_a_label_cannot_end_the_script(self):  # verifies: REQ-EXCALIDRAW-854#CASE-5
        scene = dict(self.SCENE, elements=[{"type": "text", "text": "</script><!--<script>"}])
        page = html_page("demo", scene, offline=False)
        embedded = re.search(r'<script id="scene" type="application/json">(.*?)</script>', page).group(1)
        self.assertNotIn("<", embedded)
        self.assertEqual(json.loads(embedded), scene)

    def test_environment_can_opt_out(self):  # verifies: REQ-EXCALIDRAW-854#CASE-2
        with mock.patch.dict(os.environ, {"EXCALIDRAW_DIAGRAM_OFFLINE": "0"}):
            self.assertIn(assets.CDN, html_page("demo", self.SCENE))

    def test_save_writes_an_offline_viewer(self):  # verifies: REQ-EXCALIDRAW-854#CASE-1  # verifies: ARCH-EXCALIDRAW-030#CASE-1
        with tempfile.TemporaryDirectory() as d:
            s = eb.Scene(seed=7)
            s.box("A", (0, 0))
            _, path = s.save("demo", out_dir=d)
            with open(path, encoding="utf-8") as f:
                page = f.read()
            self.assertEqual(self._loading_tags(page), [])

    def test_cdn_flag_reaches_both_verbs(self):  # verifies: REQ-EXCALIDRAW-854#CASE-2
        with tempfile.TemporaryDirectory() as d:
            s = eb.Scene(seed=7)
            s.box("A", (0, 0))
            scene_path, _ = s.save("demo", out_dir=d, offline=False)
            with open(os.path.join(d, "demo.html"), encoding="utf-8") as f:
                self.assertIn(assets.CDN, f.read())
            out = os.path.join(d, "rebuilt")
            eb.render_html(scene_path, out, offline=False)
            with open(os.path.join(out, "demo.html"), encoding="utf-8") as f:
                self.assertIn(assets.CDN, f.read())

    def test_inlined_scripts_cannot_close_their_tag(self):  # verifies: REQ-EXCALIDRAW-854#CASE-1
        self.assertFalse([s for s in assets.scripts() if "</script>" in s])

    def test_a_scene_cannot_forge_the_runtime(self):  # verifies: REQ-EXCALIDRAW-854#CASE-1
        # one substitution pass, so a placeholder spelled inside the scene stays text
        scene = dict(self.SCENE, elements=[{"type": "text", "text": "__RUNTIME__"}])
        page = html_page("demo", scene, offline=False)
        self.assertIn("__RUNTIME__", page)
        self.assertEqual(page.count("excalidraw.production.min.js"), 1)


class CasesViewerPage(unittest.TestCase):  # tested-by: REQ-EXCALIDRAW-864
    """How the page behaves once open. The JS cannot run here, so these pin its wiring."""

    SCENE = CasesOfflineViewer.SCENE

    def test_download_serialises_the_live_scene(self):  # verifies: REQ-EXCALIDRAW-864#CASE-1
        # the JS cannot run here; what is pinned is the wiring a browser run proved:
        # the API handle is kept, download() serialises through it, and the
        # embedded scene is only the fallback for a page whose renderer failed
        script = html_page("demo", self.SCENE, offline=False).rsplit("<script>", 1)[1]
        self.assertIn("excalidrawAPI: function(a){ api = a; }", script)
        self.assertIn("E.serializeAsJSON(api.getSceneElements()", script)
        self.assertIn('save(current(), "application/json"', script)
        self.assertNotIn("save(JSON.stringify(SCENE", script)

    def test_unsaved_edits_warn_before_unload(self):  # verifies: REQ-EXCALIDRAW-864#CASE-2
        script = html_page("demo", self.SCENE, offline=False).rsplit("<script>", 1)[1]
        self.assertIn('addEventListener("beforeunload"', script)
        self.assertIn("if (edited)", script)
        # the baseline follows the scene until the reader presses Edit, so the font
        # re-measure on load is not mistaken for an edit
        self.assertIn("if (!unlocked) saved = v;", script)

    def test_the_page_opens_at_the_scene_s_full_width(self):  # verifies: REQ-EXCALIDRAW-864#CASE-3
        script = html_page("demo", self.SCENE)
        self.assertIn("Math.min(1, (st.width - 2 * side) / Math.max(1, x1 - x0)", script)
        # asked again until the renderer holds the scene, not once after a fixed delay
        self.assertIn("!api.getAppState().isLoading && api.getSceneElements().length) show(", script)
        self.assertIn("setTimeout(fit, 100)", script)

    def test_the_page_opens_for_looking(self):  # verifies: REQ-EXCALIDRAW-864#CASE-4
        # wiring only, like the download: a browser run proved the drag and the button
        page = html_page("demo", self.SCENE, offline=False)
        self.assertIn('<button id="edit">', page)
        self.assertIn("let editing = false", page)
        self.assertIn("viewModeEnabled: !editing", page)

    def test_the_wheel_zooms_about_the_cursor(self):  # verifies: REQ-EXCALIDRAW-864#CASE-5
        page = html_page("demo", self.SCENE, offline=False)
        self.assertIn('ev.target.tagName !== "CANVAS"', page)       # a menu keeps its scroll
        self.assertIn("scrollX: st.scrollX + px / n - px / z", page)
        self.assertIn("{capture: true, passive: false}", page)

    def test_a_section_heading_is_marked_for_its_button(self):  # verifies: REQ-EXCALIDRAW-864#CASE-6
        s = eb.Scene(seed=1)
        s.title("Not a region", (40, 0))
        s.section("1 - ONE")
        s.section("2 - TWO")
        marked = [e["text"] for e in s.elements if (e.get("customData") or {}).get("section")]
        self.assertEqual(marked, ["1 - ONE", "2 - TWO"])
        page = html_page("demo", s.to_dict(), offline=False)
        self.assertIn('<div id="regions"></div>', page)
        self.assertIn("e.customData && e.customData.section", page)

    def test_save_html_writes_the_page_back(self):  # verifies: REQ-EXCALIDRAW-864#CASE-7
        page = html_page("demo", self.SCENE, offline=False)
        self.assertIn('<button id="html">', page)
        # the copy is taken before the editor mounts, and `<` must reach the file as an
        # escape: one backslash fewer and a label spelling </script> breaks the saved page
        self.assertLess(page.index("const PAGE = document.documentElement.cloneNode(true)"),
                        page.index("createRoot("))
        self.assertIn(r'current().replace(/</g, "\\u003c")', page)


class CasesSvgExport(unittest.TestCase):  # tested-by: REQ-EXCALIDRAW-856
    """SVG export, on request: opt-in, well-formed, deterministic, self-contained."""

    BUILDER = os.path.join(HERE, "excalidraw_builder.py")

    @staticmethod
    def _scene(typeface="normal", labels=("Client", "API")):
        s = eb.Scene(seed=5, typeface=typeface)
        a = s.box(labels[0], (0, 0), paint="blue")
        b = s.box(labels[1], (300, 0), shape="diamond")
        s.arrow(a, b, label="go")
        return s

    def _run(self, *args):
        return subprocess.run([sys.executable, "-X", "utf8", self.BUILDER] + list(args),
                              capture_output=True, text=True)

    def test_save_writes_the_svg_only_when_asked(self):  # verifies: REQ-EXCALIDRAW-856#CASE-1
        with tempfile.TemporaryDirectory() as d:
            three = self._scene().save("on", d, svg=True)
            two = self._scene().save("off", d)
            self.assertEqual(len(three), 3)
            self.assertTrue(three[2].endswith("on.svg") and os.path.exists(three[2]))
            self.assertEqual(len(two), 2)
            self.assertFalse(os.path.exists(os.path.join(d, "off.svg")))

    def test_the_svg_is_well_formed_and_carries_every_label(self):  # verifies: REQ-EXCALIDRAW-856#CASE-2
        scene = self._scene(labels=("a < b & c", 'say "hi" <go>')).to_dict()
        root = ET.fromstring(eb.scene_svg(scene))
        self.assertTrue(root.tag.endswith("svg"))
        text = "".join(root.itertext())
        labels = [e["text"] for e in scene["elements"] if e["type"] == "text"]
        self.assertGreaterEqual(len(labels), 3)
        for label in labels:
            self.assertIn(label, text)

    def test_every_shape_is_drawn(self):  # verifies: REQ-EXCALIDRAW-856#CASE-2
        scene = self._scene().to_dict()
        root = ET.fromstring(eb.scene_svg(scene))
        tags = [el.tag.split("}")[-1] for el in root.iter()]
        self.assertGreaterEqual(tags.count("rect"), 2)       # the box and the background
        self.assertEqual(tags.count("polygon"), 1)           # the diamond
        self.assertEqual(tags.count("polyline"), 2)          # the arrow and its head

    def test_the_same_scene_gives_the_same_bytes(self):  # verifies: REQ-EXCALIDRAW-856#CASE-3
        first = eb.scene_svg(self._scene().to_dict())
        second = eb.scene_svg(self._scene().to_dict())
        self.assertEqual(first, second)

    def test_render_and_the_scene_verb_take_svg(self):  # verifies: REQ-EXCALIDRAW-856#CASE-4
        with tempfile.TemporaryDirectory() as d:
            spec = os.path.join(d, "graph.json")
            with open(spec, "w", encoding="utf-8") as fh:
                json.dump(CasesExcalidrawSceneVerb.GRAPH, fh)
            done = self._run("scene", "--from-json", spec, "-o", d, "--svg")
            self.assertEqual(done.returncode, 0, done.stderr)
            svg = os.path.join(d, "from_json.svg")
            self.assertTrue(os.path.exists(svg))
            os.remove(svg)
            done = self._run("render", os.path.join(d, "from_json.excalidraw"), "--svg")
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertTrue(os.path.exists(svg))

    def test_render_svg_refuses_a_file_that_is_not_a_scene(self):  # verifies: REQ-EXCALIDRAW-856#CASE-4
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "not_a_scene.excalidraw")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("[1, 2]")
            with self.assertRaises(ValueError):
                eb.render_svg(path)
            self.assertFalse(os.path.exists(os.path.join(d, "not_a_scene.svg")))

    def test_typefaces_are_embedded_only_where_used(self):  # verifies: REQ-EXCALIDRAW-856#CASE-5
        hand = eb.scene_svg(self._scene("hand").to_dict())
        plain = eb.scene_svg(self._scene().to_dict())
        self.assertIn("@font-face", hand)
        self.assertIn("Virgil", hand)
        self.assertNotIn("@font-face", plain)

    def test_a_label_on_an_arrow_sits_on_a_patch_of_background(self):  # verifies: REQ-EXCALIDRAW-856#CASE-2
        scene = self._scene().to_dict()
        svg = eb.scene_svg(scene)
        root = ET.fromstring(svg)
        kids = list(root)
        at = next(i for i, el in enumerate(kids) if el.tag.endswith("text")
                  and "".join(el.itertext()) == "go")
        self.assertTrue(kids[at - 1].tag.endswith("rect"))


# ---------------------------------------------------------------------------
# The four design gates and what they ask for: one focus, a node budget,
# right-angle connectors, and the teaching additions that make a picture explain.
# ---------------------------------------------------------------------------
def _save_warnings(scene, gates=None):
    """What save() printed to stderr, with the files written to a temp dir."""
    err = io.StringIO()
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stderr(err):
        scene.save("x", out_dir=d, gates=gates)
    return err.getvalue()


class CasesExcalidrawDesignGates(unittest.TestCase):  # tested-by: REQ-EXCALIDRAW-860
    def _rainbow(self):
        s = eb.Scene(seed=5)
        for i, colour in enumerate(("blue", "green", "violet", "teal", "pink")):
            s.box(colour, (i * 220, 0), paint=colour)
        return s

    def test_focus_flags_more_than_four_role_fills(self):  # verifies: REQ-EXCALIDRAW-860#CASE-1
        hits = self._rainbow().check_focus()
        self.assertEqual([(k, n) for k, n, _ in hits], [("roles", 5)])

    def test_focus_flags_more_than_two_accent_shapes(self):  # verifies: REQ-EXCALIDRAW-860#CASE-1
        s = eb.Scene(seed=5)
        for i in range(3):
            s.box("hot %d" % i, (i * 220, 0), paint="accent")
        hits = s.check_focus()
        self.assertEqual([(k, n) for k, n, _ in hits], [("accent", 3)])
        self.assertEqual(hits[0][2], ["hot 0", "hot 1", "hot 2"])

    def test_focus_is_clean_on_grey_plus_accent_plus_four_roles(self):  # verifies: REQ-EXCALIDRAW-860#CASE-2
        s = eb.Scene(seed=5)
        paints = ("grey", "grey", "accent", "accent", "blue", "green", "violet", "teal")
        for i, colour in enumerate(paints):
            s.box("n%d" % i, (i * 220, 0), paint=colour)
        s.legend([("swatches are not nodes", c) for c in ("pink", "red", "yellow")],
                 (0, 200))
        self.assertEqual(s.check_focus(), [])

    def test_a_role_declared_as_accent_paints_the_accent(self):  # verifies: REQ-EXCALIDRAW-860#CASE-2
        s = eb.Scene(seed=5, accent="red", roles={"gate": "accent"})
        nid = s.box("decide", (0, 0), paint="gate")
        self.assertEqual(s._element(nid)["backgroundColor"], eb.FILL["red"])

    def test_small_text_is_judged_on_the_whole_region(self):  # verifies: REQ-EXCALIDRAW-860#CASE-6
        def scene(width, height):
            s = eb.Scene(seed=5)
            s.box("one corner", (0, 0, 200, 60), font=14)
            s.box("the other", (width - 200, height - 60, 200, 60), font=14)
            return s
        # the same text: a tall scene is shrunk by its height, a wide one is not
        self.assertEqual(scene(1700, 1900).check_small_text(), [("the scene", 14, 5.9, 16)])
        self.assertEqual(scene(2400, 1500).check_small_text(), [])
        self.assertEqual(scene(4000, 400).check_small_text(), [("the scene", 14, 5.2, 18)])
        self.assertIn("WARNING [small_text]",
                      _save_warnings(scene(1700, 1900), eb.Gates.strict()))

    def test_small_text_judges_each_section_on_its_own(self):  # verifies: REQ-EXCALIDRAW-860#CASE-7
        s = eb.Scene(seed=5)
        for heading in ("one", "two", "three"):
            y = s.section(heading)
            s.box("a", (0, y, 200, 60), font=14)
            s.box("b", (1200, y + 600, 200, 60), font=14)
        x0, y0, x1, y1 = s.bounds()
        self.assertGreater(y1 - y0, 1900)       # one region this tall would be reported
        self.assertEqual(s.check_small_text(), [])

    def test_lanes_down_the_page_keep_their_labels_apart(self):  # verifies: ARCH-EXCALIDRAW-034#CASE-2
        s = eb.Scene(seed=12)
        s.pack([{"id": c} for c in "abcd"],
               [{"src": "a", "dst": "b"}, {"src": "b", "dst": "c"}, {"src": "c", "dst": "d"},
                {"src": "c", "dst": "a", "label": "a long way back to the start"},
                {"src": "d", "dst": "a", "label": "an even longer way back to it"}],
               options=eb.PackOptions(direction="TB"))
        self.assertEqual(_all_gates(s), {})

    def test_design_gates_warn_by_default_and_under_strict(self):  # verifies: REQ-EXCALIDRAW-860#CASE-5
        for gates in (None, eb.Gates.strict()):
            out = _save_warnings(self._rainbow(), gates)
            self.assertIn("WARNING [focus]", out)

    def test_a_design_gate_named_error_raises(self):  # verifies: REQ-EXCALIDRAW-860#CASE-5
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError, "5 role fills"):
                self._rainbow().save("x", out_dir=d, gates=eb.Gates(focus="error"))


class CasesExcalidrawNodeBudget(unittest.TestCase):  # tested-by: REQ-EXCALIDRAW-866
    def test_node_budget_flags_a_region_past_twelve(self):  # verifies: REQ-EXCALIDRAW-866#CASE-1
        s = eb.Scene(seed=5)
        s.grid(["n%d" % i for i in range(13)], (0, 0), 5)
        self.assertEqual(s.check_node_budget(), [("the scene", 13)])

    def test_node_budget_counts_each_section_and_frame(self):  # verifies: REQ-EXCALIDRAW-866#CASE-1
        s = eb.Scene(seed=5)
        y = s.section("overview")
        s.grid(["o%d" % i for i in range(9)], (40, y), 5)
        y = s.section("detail")
        ids = s.grid(["d%d" % i for i in range(13)], (40, y), 5)
        s.enclose(ids, label="the detail")
        self.assertEqual(sorted(s.check_node_budget()),
                         [("frame 'the detail'", 13), ("section 'detail'", 13)])

    def test_node_budget_counts_a_painted_group_once(self):  # verifies: REQ-EXCALIDRAW-866#CASE-2
        s = eb.Scene(seed=5)
        row = eb.Paint(fill="blue", group="bus")
        for i in range(20):
            s.box(str(i), (i * 40, 0, 40, 30), paint=row)
        self.assertEqual(s.check_node_budget(), [])

    def _crowd(self, regions=1, each=13):
        s = eb.Scene(seed=5)
        for r in range(regions):
            y = s.section("part %d" % r) if regions > 1 else 0
            s.grid(["r%dn%d" % (r, i) for i in range(each)], (40, y), 6)
        return s

    def test_node_budget_counts_the_whole_file(self):  # verifies: REQ-EXCALIDRAW-866#CASE-3
        self.assertEqual(self._crowd(4, 10).check_node_budget(), [])             # 40 holds
        self.assertEqual(self._crowd(4, 11).check_node_budget(), [("the whole file", 44)])
        # a scene of one region says it once
        self.assertEqual(self._crowd(1, 45).check_node_budget(), [("the scene", 45)])

    def test_a_crowded_scene_is_refused_under_every_gates(self):  # verifies: REQ-EXCALIDRAW-866#CASE-4
        for gates in (None, eb.Gates.strict(), eb.Gates(design="off", hard="warn")):
            for scene, says in ((self._crowd(), "13 nodes"), (self._crowd(4, 11), "44 nodes")):
                with tempfile.TemporaryDirectory() as d:
                    with self.assertRaisesRegex(ValueError, says) as caught:
                        scene.save("x", out_dir=d, gates=gates)
                    self.assertEqual(os.listdir(d), [])
                for hint in ("details", "link()", "references/levels.md", "oversize"):
                    self.assertIn(hint, str(caught.exception))

    def test_a_written_reason_keeps_it_whole_and_stays_in_the_file(self):  # verifies: REQ-EXCALIDRAW-866#CASE-5
        why = "the register is printed on one sheet"
        for gates in (eb.Gates(oversize=why), eb.Gates.strict(oversize="  %s " % why)):
            with tempfile.TemporaryDirectory() as d:
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    path = self._crowd().save("x", out_dir=d, gates=gates)[0]
                self.assertIn("WARNING [node_budget]", err.getvalue())
                with open(path, encoding="utf-8") as fh:
                    elements = json.load(fh)["elements"]
            self.assertEqual([e["customData"]["oversize"] for e in elements
                              if "oversize" in (e.get("customData") or {})], [why])
        # a diagram inside the budget does not carry a reason it did not need
        s = self._crowd(1, 5)
        with tempfile.TemporaryDirectory() as d:
            s.save("x", out_dir=d, gates=eb.Gates(oversize=why))
        self.assertFalse([e for e in s.elements if "oversize" in (e.get("customData") or {})])

    def test_the_budget_is_not_switched_off_without_a_reason(self):  # verifies: REQ-EXCALIDRAW-866#CASE-5
        for build in (lambda: eb.Gates(node_budget="off"), lambda: eb.Gates(node_budget="warn"),
                      lambda: eb.Gates(oversize=""), lambda: eb.Gates(oversize="  "),
                      lambda: eb.Gates(oversize=True),
                      lambda: eb.Gates(node_budget="off", oversize="why")):
            with self.assertRaisesRegex(ValueError, "oversize"):
                build()


class CasesExcalidrawElbow(unittest.TestCase):  # tested-by: REQ-EXCALIDRAW-861
    def _legs(self, s, aid):
        el = s._element(aid)
        pts = [(el["x"] + x, el["y"] + y) for x, y in el["points"]]
        return list(zip(pts, pts[1:]))

    def test_an_elbow_arrow_turns_only_at_right_angles(self):  # verifies: REQ-EXCALIDRAW-861#CASE-1
        s = eb.Scene(seed=5)
        a = s.box("A", (0, 0))
        b = s.box("B", (400, 300))
        aid = s.arrow(a, b, label="goes", elbow=True)
        legs = self._legs(s, aid)
        self.assertEqual(len(legs), 3)
        for (x0, y0), (x1, y1) in legs:
            self.assertTrue(abs(x0 - x1) < 1e-6 or abs(y0 - y1) < 1e-6, legs)
        el = s._element(aid)
        self.assertEqual((el["startBinding"]["elementId"], el["endBinding"]["elementId"]),
                         (a, b))
        self.assertEqual(s.check_orthogonal_arrows(), [])
        self.assertEqual(_all_gates(s), {})

    def test_shapes_sharing_a_row_get_one_straight_leg(self):  # verifies: REQ-EXCALIDRAW-861#CASE-1
        s = eb.Scene(seed=5)
        aid = s.arrow(s.box("A", (0, 0, 160, 70)), s.box("B", (400, 30, 160, 70)), elbow=True)
        (x0, y0), (x1, y1) = self._legs(s, aid)[0]
        self.assertEqual(len(self._legs(s, aid)), 1)
        self.assertEqual(y0, y1)

    def test_connectors_on_one_side_get_their_own_points(self):  # verifies: REQ-EXCALIDRAW-861#CASE-2
        s = eb.Scene(seed=5)
        hub = s.box("hub", (300, 300, 240, 70))
        ends = []
        for i in range(3):
            src = s.box("s%d" % i, (i * 300, 0))
            ends.append(self._legs(s, s.arrow(src, hub, elbow=True))[-1][1][0])
        gaps = [abs(a - b) for i, a in enumerate(ends) for b in ends[i + 1:]]
        self.assertTrue(all(g >= 12 for g in gaps), ends)

    def test_the_orthogonal_gate_flags_a_diagonal(self):  # verifies: REQ-EXCALIDRAW-861#CASE-3
        s = eb.Scene(seed=5)
        s.arrow(s.box("A", (0, 0)), s.box("B", (400, 300)))
        self.assertEqual(s.check_orthogonal_arrows(), [("A", "B")])
        self.assertIn("WARNING [orthogonal]", _save_warnings(s, eb.Gates.strict()))

    def test_an_elbow_through_a_box_is_a_crossing(self):  # verifies: REQ-EXCALIDRAW-861#CASE-4
        s = eb.Scene(seed=5)
        a = s.box("A", (0, 0))
        s.box("wall", (240, 150, 120, 200))
        s.arrow(a, s.box("B", (500, 400)), elbow=True)
        self.assertEqual([c for *_, c in s.check_arrow_crossings()], ["wall"])

    def test_an_elbow_label_sits_on_its_middle_leg(self):  # verifies: REQ-EXCALIDRAW-861#CASE-1
        s = eb.Scene(seed=5)
        aid = s.arrow(s.box("A", (0, 0)), s.box("B", (500, 300)), label="hi", elbow=True)
        el = s._element(aid)
        lab = next(e for e in s.elements if e.get("containerId") == aid)
        (ax, ay), (bx, by) = self._legs(s, aid)[1]
        self.assertAlmostEqual(lab["x"] + lab["width"] / 2, (ax + bx) / 2)
        self.assertAlmostEqual(lab["y"] + lab["height"] / 2, (ay + by) / 2)
        self.assertTrue(el["boundElements"])


class CasesExcalidrawTeaching(unittest.TestCase):  # tested-by: REQ-EXCALIDRAW-862
    def test_a_sublabel_is_a_second_code_tier_inside_the_shape(self):  # verifies: REQ-EXCALIDRAW-862#CASE-1
        s = eb.Scene(seed=5)
        nid = s.box("Orders API", (0, 0, 200, 76), sublabel="orders/api.py")
        sub = next(e for e in s.elements if e.get("text") == "orders/api.py")
        name = next(e for e in s.elements if e.get("text") == "Orders API")
        self.assertEqual(sub["fontFamily"], 3)
        self.assertLess(sub["fontSize"], name["fontSize"])
        self.assertGreaterEqual(sub["y"], name["y"] + name["height"])
        self.assertEqual(sub["groupIds"], s._element(nid)["groupIds"])
        self.assertTrue(sub["groupIds"])
        self.assertEqual(_all_gates(s), {})

    def test_a_sublabel_too_wide_for_its_shape_is_an_overflow(self):  # verifies: REQ-EXCALIDRAW-862#CASE-1
        s = eb.Scene(seed=5)
        s.box("API", (0, 0, 120, 70), sublabel="src/services/orders/http_api.py")
        self.assertEqual([h[0] for h in s.check_text_overflow()],
                         ["src/services/orders/http_api.py"])

    def test_pack_sizes_a_node_for_its_sublabel_and_step(self):  # verifies: REQ-EXCALIDRAW-862#CASE-2
        s = eb.Scene(seed=5)
        placed = s.pack([{"id": "a", "label": "read", "sublabel": "reader.py", "step": 1},
                         {"id": "b", "label": "write", "step": 2,
                          "sublabel": "a_rather_long_module_name.py"}],
                        [{"src": "a", "dst": "b"}])
        texts = [e.get("text") for e in s.elements if e.get("type") == "text"]
        self.assertIn("① read", texts)
        self.assertIn("② write", texts)
        self.assertEqual(_all_gates(s), {})
        self.assertEqual(len(placed), 2)

    def test_a_pipeline_numbers_its_steps(self):  # verifies: REQ-EXCALIDRAW-862#CASE-2
        s = eb.Scene(seed=5)
        ids = s.pipeline(["ask", "build", "check"], (0, 0), numbered=True, line="accent")
        texts = [s._element(b["id"])["text"] for i in ids
                 for b in s._element(i)["boundElements"] if b["type"] == "text"]
        self.assertEqual(texts, ["① ask", "② build", "③ check"])
        arrows = [e for e in s.elements if e["type"] == "arrow"]
        self.assertTrue(all(a["strokeColor"] == eb.STROKE["orange"] for a in arrows))

    def test_a_takeaway_opens_with_its_word(self):  # verifies: REQ-EXCALIDRAW-862#CASE-3
        s = eb.Scene(seed=5)
        tid = s.takeaway("one writer, many readers", (0, 0))
        self.assertEqual(s._element(tid)["text"], "Takeaway: one writer, many readers")

    def test_a_note_is_joined_by_a_dashed_right_angle_leader(self):  # verifies: REQ-EXCALIDRAW-862#CASE-4
        s = eb.Scene(seed=5)
        a = s.box("A", (0, 0))
        b = s.box("B", (300, 0))
        s.arrow(a, b)
        s.note("why B is here", b)
        (aid, target), = s._leaders.items()
        leader = s._element(aid)
        self.assertEqual(target, b)
        self.assertEqual(leader["strokeStyle"], "dashed")
        note = next(e for e in s.elements if e.get("text") == "why B is here")
        self.assertGreater(note["x"], s.rect(b).right)      # in the margin
        self.assertEqual(_all_gates(s), {})

    def test_a_third_note_is_refused(self):  # verifies: REQ-EXCALIDRAW-862#CASE-4
        s = eb.Scene(seed=5)
        a = s.box("A", (0, 0))
        s.note("one", a)
        s.note("two", a, at=(0, 200))
        with self.assertRaisesRegex(ValueError, "at most 2"):
            s.note("three", a, at=(0, 300))

    def test_a_note_leader_through_a_box_is_a_crossing(self):  # verifies: REQ-EXCALIDRAW-862#CASE-4
        s = eb.Scene(seed=5)
        a = s.box("A", (0, 0))
        s.box("wall", (300, 0))
        s.note("why A", a, at=(600, 20))
        self.assertEqual([c for *_, c in s.check_arrow_crossings()], ["wall"])

    def test_a_note_leader_through_another_lane_is_a_crossing(self):  # verifies: REQ-EXCALIDRAW-862#CASE-6
        for lane, want in ((0, []), (1, [("note", "step", "a frame it is not in")])):
            s = eb.Scene(seed=5)
            box = s.box("step", (200, 40 + lane * 200, 160, 60))
            s.frame((0, 0, 600, 140))
            s.frame((0, 200, 600, 140))
            s.note("why", box, at=(260, -80))
            self.assertEqual(s.check_arrow_crossings(), want)

    def test_an_automatic_note_leaves_through_its_own_lane(self):  # verifies: REQ-EXCALIDRAW-862#CASE-6
        s = eb.Scene(seed=5)
        box = s.box("step", (200, 240, 160, 60))
        s.frame((0, 0, 600, 140))
        s.frame((0, 200, 600, 140))
        s.note("why", box)
        self.assertEqual(s.check_arrow_crossings(), [])

    def test_a_graph_description_carries_the_teaching_keys(self):  # verifies: REQ-EXCALIDRAW-862#CASE-3
        spec = {"title": "t", "subtitle": "left to right", "takeaway": "remember this",
                "seed": 1, "nodes": [{"id": "a", "step": 1, "sublabel": "a.py"},
                                     {"id": "b", "step": 2, "fill": "accent"}],
                "edges": [{"src": "a", "dst": "b"}],
                "notes": [{"target": "b", "text": "why b"}]}
        captured = {}
        with mock.patch.object(eb.Scene, "save",
                               lambda scene, *a, **k: captured.setdefault("s", scene)):
            eb.scene_from_spec(spec, HERE)
        s = captured["s"]
        texts = [e.get("text") for e in s.elements if e.get("type") == "text"]
        for want in ("Takeaway: remember this", "① a", "② b", "a.py", "why b"):
            self.assertIn(want, texts)
        self.assertEqual(_all_gates(s), {})
        with self.assertRaisesRegex(ValueError, "not a node"):
            eb.scene_from_spec(dict(spec, notes=[{"target": "zz", "text": "x"}]), HERE)


class CasesExcalidrawLevels(unittest.TestCase):  # tested-by: REQ-EXCALIDRAW-865
    EXAMPLE = os.path.join(HERE, "..", "references", "levels_example.json")

    def _spec(self, **details):
        return {"name": "shop", "title": "Shop", "seed": 3, "accent": "red",
                "edge_style": "orthogonal", "roles": {"part": "blue", "person": "green"},
                "nodes": [{"id": "buyer", "fill": "person"},
                          {"id": "basket", "label": "The\nbasket", "fill": "part"},
                          {"id": "till", "fill": "part"}],
                "edges": [{"src": "buyer", "dst": "basket"}, {"src": "basket", "dst": "till"}],
                "details": details}

    @staticmethod
    def _part(**extra):
        return dict({"nodes": [{"id": "a", "fill": "part"}, {"id": "b"}],
                     "edges": [{"src": "a", "dst": "b"}]}, **extra)

    def _build(self, spec, **kw):
        """({file: scene}, [file], stderr) of the set `spec` writes."""
        err, out = io.StringIO(), {}
        with tempfile.TemporaryDirectory() as d:
            with contextlib.redirect_stderr(err):
                paths = eb.scene_from_spec(spec, d, **kw)
            self.assertEqual(sorted(os.listdir(d)), sorted(map(os.path.basename, paths)))
            for path in paths:
                if path.endswith(".excalidraw"):
                    with open(path, encoding="utf-8") as fh:
                        out[os.path.basename(path)] = json.load(fh)
        return out, [os.path.basename(p) for p in paths], err.getvalue()

    @staticmethod
    def _links(scene):
        """{what a reader clicks: href} of one saved scene."""
        texts = {e.get("containerId"): e["text"] for e in scene["elements"] if e["type"] == "text"}
        return {(e.get("text") or texts[e["id"]]).replace("\n", " "): e["link"]
                for e in scene["elements"] if e.get("link")}

    def test_details_become_linked_diagrams(self):  # verifies: REQ-EXCALIDRAW-865#CASE-1
        scenes, files, err = self._build(self._spec(basket=self._part(), till=self._part()), svg=True)
        self.assertEqual(files, [n + ext for n in ("shop", "shop-basket", "shop-till")
                                 for ext in (".excalidraw", ".html", ".svg")])
        self.assertEqual(self._links(scenes["shop.excalidraw"]),
                         {"The basket": "shop-basket.html", "till": "shop-till.html"})
        self.assertEqual(self._links(scenes["shop-till.excalidraw"]), {"← Shop": "shop.html"})
        self.assertEqual(err, "")

    def test_a_detail_takes_the_look_and_the_colours_it_uses(self):  # verifies: REQ-EXCALIDRAW-865#CASE-2
        scenes, _files, _err = self._build(self._spec(
            basket=self._part(), till=self._part(title="How paying works", roles={"part": "violet"})))
        texts = [e["text"] for e in scenes["shop-basket.excalidraw"]["elements"] if e["type"] == "text"]
        self.assertIn("Shop: The basket", texts)
        self.assertIn("part", texts)                    # the legend row of the colour it uses
        self.assertNotIn("person", texts)               # and not of the one it does not
        paid = scenes["shop-till.excalidraw"]["elements"]
        self.assertIn("How paying works", [e.get("text") for e in paid])
        self.assertIn(eb.FILL["violet"], [e.get("backgroundColor") for e in paid])
        again, _f, _e = self._build(self._spec(basket=self._part(), till=self._part()))
        self.assertEqual(again["shop-basket.excalidraw"], scenes["shop-basket.excalidraw"])  # the seed came too

    def test_a_colour_reaches_a_part_through_one_that_does_not_use_it(self):  # verifies: REQ-EXCALIDRAW-865#CASE-3
        def fills(scene):
            return [e.get("backgroundColor") for e in scene["elements"]]
        deep = {"nodes": [{"id": "who", "fill": "person"}, {"id": "own", "fill": "part"}]}
        scenes, _files, err = self._build(self._spec(
            till=self._part(roles={"part": "violet"}, details={"a": deep})))
        self.assertEqual(err, "")
        middle, last = scenes["shop-till.excalidraw"], scenes["shop-till-a.excalidraw"]
        self.assertNotIn("person", [e.get("text") for e in middle["elements"]])
        self.assertIn("person", [e.get("text") for e in last["elements"]])      # its legend row
        self.assertIn(eb.FILL[self._spec()["roles"]["person"]], fills(last))
        self.assertIn(eb.FILL["violet"], fills(last))       # the nearest one that sets it wins
        # a detail that sets one role still takes the others its nodes use
        scenes, _files, _err = self._build(self._spec(till=dict(deep, roles={"part": "violet"})))
        self.assertIn(eb.FILL[self._spec()["roles"]["person"]], fills(scenes["shop-till.excalidraw"]))

    def test_a_detail_is_split_the_same_way(self):  # verifies: REQ-EXCALIDRAW-865#CASE-3
        scenes, files, _err = self._build(self._spec(
            till=self._part(details={"a": self._part(name="card")})))
        self.assertEqual([f for f in files if f.endswith(".excalidraw")],
                         ["shop.excalidraw", "shop-till.excalidraw", "shop-till-card.excalidraw"])
        self.assertEqual(self._links(scenes["shop-till-card.excalidraw"]),
                         {"← Shop: till": "shop-till.html"})

    def test_two_levels_never_share_a_file(self):  # verifies: REQ-EXCALIDRAW-865#CASE-3
        # till > card and "till-card" would both be shop-till-card
        spec = self._spec(till=self._part(details={"a": self._part(name="card")}))
        spec["nodes"].append({"id": "till-card"})
        spec["details"]["till-card"] = self._part()
        scenes, files, err = self._build(spec)
        self.assertEqual([f for f in files if f.endswith(".excalidraw")],
                         ["shop.excalidraw", "shop-till.excalidraw", "shop-till-card_.excalidraw",
                          "shop-till-card.excalidraw"])
        self.assertIn("shop-till-card_.html", self._links(scenes["shop-till.excalidraw"]).values())
        self.assertIn("shop-till-card.html", self._links(scenes["shop.excalidraw"]).values())
        self.assertEqual(err, "")

    def test_a_refused_detail_leaves_no_file(self):  # verifies: REQ-EXCALIDRAW-865#CASE-4
        crowd = {"nodes": [{"id": "n%d" % i} for i in range(13)]}
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError, r"^shop-till: .*13 nodes"):
                eb.scene_from_spec(self._spec(till=crowd), d)
            self.assertEqual(os.listdir(d), [])
        _scenes, files, err = self._build(self._spec(till=dict(crowd, oversize="one queue")))
        self.assertEqual(len(files), 4)
        self.assertEqual(err.count("WARNING [node_budget]"), 1)

    @staticmethod
    def _chain(*names):
        return [{"src": a, "dst": b} for a, b in zip(names, names[1:])]

    def test_a_refusal_says_where_to_cut(self):  # verifies: REQ-EXCALIDRAW-865#CASE-9
        left, right = ["l%d" % i for i in range(8)], ["r%d" % i for i in range(7)]
        ids = [n for pair in zip(left, right) for n in pair] + left[7:]     # interleaved
        edges = self._chain(*left) + self._chain(*right) + [{"src": "l7", "dst": "r0"}]
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError) as refused:
                eb.scene_from_spec({"nodes": [{"id": n} for n in ids], "edges": edges}, d)
        self.assertIn("part 1 (8 nodes): %s; part 2 (7 nodes): %s. Arrows between parts: 1."
                      % (", ".join(left), ", ".join(right)), str(refused.exception))
        found = split.parts([{"id": n} for n in ids], edges)
        self.assertEqual(found, [left, right])
        details = {"p%d" % k: {"nodes": [{"id": n} for n in part],
                               "edges": [e for e in edges if {e["src"], e["dst"]} <= set(part)]}
                   for k, part in enumerate(found)}
        _scenes, files, _err = self._build(
            {"name": "cut", "nodes": [{"id": "p0"}, {"id": "p1"}],
             "edges": [{"src": "p0", "dst": "p1"}], "details": details})
        self.assertEqual(len(files), 6)

    def test_the_parts_hold_every_node_once_and_fit(self):  # tested-by: REQ-EXCALIDRAW-865
        ids = ["n%d" % i for i in range(50)]
        nodes = [{"id": n} for n in ids]
        edges = [{"src": ids[i // 3], "dst": ids[i]} for i in range(1, 50)]
        for links in (edges, [], [{"src": ids[0], "dst": n} for n in ids[1:]]):
            found = split.parts(nodes, links)
            self.assertEqual(sorted(n for part in found for n in part), sorted(ids))
            self.assertLessEqual(max(map(len, found)), 12)
            self.assertEqual(found, split.parts(nodes, links))
        self.assertEqual(len(split.parts(nodes, [])), 5)
        grouped = split.parts(nodes, edges, [{"members": ["n40", "n1", "n30"]}])
        self.assertTrue(any({"n40", "n1", "n30"} <= set(part) for part in grouped))

    def test_a_malformed_set_names_the_place(self):  # verifies: REQ-EXCALIDRAW-865#CASE-5
        linked = self._spec(till=self._part())
        linked["nodes"][2]["link"] = "https://example.com"
        script = self._spec()
        script["nodes"][2]["link"] = "javascript:alert(1)"
        for spec, says in ((self._spec(cellar=self._part()), "details\\['cellar'\\] is not a node"),
                           (self._spec(till={"edges": []}), "details\\['till'\\] needs a non-empty 'nodes'"),
                           (self._spec(till="later"), "details\\['till'\\] must hold a JSON object"),
                           (dict(self._spec(), details=[1]), "'details' must be an object"),
                           (linked, "already has a link"),
                           (script, "is not a file name, a web or a mail address")):
            with tempfile.TemporaryDirectory() as d:
                with self.assertRaisesRegex(ValueError, says):
                    eb.scene_from_spec(spec, d)
                path = os.path.join(d, "g.json")
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump(spec, fh)
                with self.assertRaisesRegex(ValueError, "g.json"):
                    eb.scene_from_json(path)
                self.assertEqual(os.listdir(d), ["g.json"])

    def test_two_nodes_never_share_a_file(self):  # verifies: REQ-EXCALIDRAW-865#CASE-5
        spec = {"name": "my shop", "nodes": [{"id": "a/b"}, {"id": "A b"}],
                "details": {"a/b": self._part(), "A b": self._part()}}
        scenes, files, _err = self._build(spec)
        self.assertEqual([f for f in files if f.endswith(".html")],
                         ["my shop.html", "my shop-a_b.html", "my shop-A_b_.html"])
        self.assertEqual(sorted(self._links(scenes["my shop.excalidraw"]).values()),
                         ["my%20shop-A_b_.html", "my%20shop-a_b.html"])

    def test_a_link_to_a_missing_file_is_named(self):  # verifies: REQ-EXCALIDRAW-865#CASE-6
        spec = self._spec(till=self._part())
        spec["nodes"][0]["link"] = "https://example.com/buyers"
        spec["details"]["till"]["nodes"][1]["link"] = "shop.html"
        self.assertEqual(self._build(spec)[2], "")
        spec["nodes"][1]["link"] = "shop-cellar.html"
        self.assertIn("WARNING [link]: shop: node 'basket' opens shop-cellar.html", self._build(spec)[2])

    def test_a_generator_links_its_own_scenes(self):  # verifies: REQ-EXCALIDRAW-865#CASE-7
        s = eb.Scene(seed=1)
        box = s.box("Orders", (0, 0), sublabel="orders/")
        self.assertEqual(s.link(box, "shop-orders.html"), box)
        self.assertEqual(s._element(box)["link"], "shop-orders.html")
        for eid, href in ((box, "javascript:alert(1)"), (box, "java\nscript:alert(1)"),
                          (box, "\x01javascript:alert(1)"), (box, ""), (box, None),
                          ("nope", "x.html")):
            with self.assertRaises(ValueError):
                s.link(eid, href)

    def test_the_svg_opens_the_same_links(self):  # verifies: REQ-EXCALIDRAW-865#CASE-7
        s = eb.Scene(seed=1)
        s.link(s.box("Orders", (0, 0), sublabel="orders/"), "shop & orders.html")
        s.box("Plain", (300, 0))
        scene = s.to_dict()
        ns = "{http://www.w3.org/2000/svg}"
        links = ET.fromstring(eb.scene_svg(scene)).findall(".//%sa" % ns)
        self.assertEqual({a.get("href") for a in links}, {"shop & orders.html"})
        self.assertEqual(len(links), 3)                 # the box and both tiers of its text
        for href in ("JavaScript:alert(1)", "java\tscript:alert(1)"):
            for el in scene["elements"]:                # a scene edited elsewhere
                el["link"] = href
            self.assertNotIn("alert", eb.scene_svg(scene))

    def test_the_viewer_opens_a_diagram_beside_it_in_the_same_tab(self):  # verifies: REQ-EXCALIDRAW-865#CASE-8
        page = html_page("x", eb.Scene(seed=1).to_dict(), offline=False)
        for part in ("onLinkOpen:", "const beside = ", 'addEventListener("pointerup", tapUp, true)'):
            self.assertIn(part, page)
        # the template's own escapes survive: a control character, a scheme, or two slashes
        self.assertIn(r"/[\u0000-\u001f]|^\s*([a-z][a-z0-9+.-]*:|[\\/]{2})/i.test(link)", page)

    def test_the_worked_example_is_a_clean_set(self):  # verifies: REQ-EXCALIDRAW-865#CASE-1
        with open(self.EXAMPLE, encoding="utf-8") as fh:
            spec = json.load(fh)
        scenes, files, err = self._build(spec)
        self.assertEqual(err, "")                       # every gate clean, the design ones too
        self.assertEqual(len(scenes), 7)                # the overview, five modules, one journey
        names = {f for f in files if f.endswith(".html")}
        for name, scene in scenes.items():
            for text, href in self._links(scene).items():
                self.assertIn(href, names, (name, text))


class _Project(unittest.TestCase):
    """A folder laid out like a repository, with diagrams in out/."""

    GRAPH = {"title": "Shop", "nodes": [{"id": "till"}, {"id": "bank"}],
             "edges": [{"src": "till", "dst": "bank"}]}

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.top = os.path.realpath(holder.name)
        self.repo, self.out = os.path.join(self.top, "repo"), os.path.join(self.top, "repo", "out")
        os.makedirs(self.out)
        self._put(".git/HEAD", "ref: refs/heads/main\n")
        self._put(".git/refs/heads/main", "a" * 40 + "\n")

    def _put(self, path, text):
        path = os.path.join(self.repo, *path.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text if isinstance(text, str) else json.dumps(text))
        return path

    def _file(self, name):
        with open(os.path.join(self.out, name), encoding="utf-8") as fh:
            return fh.read()

    def _recipe(self, name="shop"):
        return recipes.read(json.loads(self._file(name + ".excalidraw")))

    def _edit(self, name, change):
        """`change(scene)`, saved as an editor would save it."""
        scene = json.loads(self._file(name + ".excalidraw"))
        change(scene)
        self._put("out/%s.excalidraw" % name, scene)

    def _graph(self, spec=None, path="shop.json"):
        eb.scene_from_json(self._put(path, spec or self.GRAPH), self.out)

    def _run(self, script, *args, cwd=None, env=None):
        done = subprocess.run([sys.executable, "-X", "utf8", script] + list(args), cwd=cwd or self.repo,
                              env=dict(os.environ, PYTHONPATH=HERE, **(env or {})),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(done.returncode, 0, done.stdout)

    def _rebuild(self, name="shop", **kw):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            paths = eb.rebuild(os.path.join(self.out, name + ".excalidraw"), **kw)
        return [os.path.basename(p) for p in paths], err.getvalue()


SCRIPT = """import sys
from excalidraw_builder import Gates, Scene
s = Scene(seed=3)
s.box(open("label.txt").read(), (0, 0))
s.save("till", out_dir=sys.argv[1] if len(sys.argv) > 1 else "out", gates=Gates.strict())
"""


class CasesExcalidrawRecipe(_Project):  # tested-by: REQ-EXCALIDRAW-867
    def test_a_described_graph_keeps_its_source_and_a_copy(self):  # verifies: REQ-EXCALIDRAW-867#CASE-1
        self._graph()
        got = self._recipe()
        self.assertEqual((got["kind"], got["source"]), ("graph", "../shop.json"))
        self.assertEqual(dict(self.GRAPH, seed=got["graph"]["seed"]), got["graph"])
        self.assertGreater(got["graph"]["seed"], 0)         # the look it was drawn with
        page = re.search(r'<script id="scene" type="application/json">(.*?)</script>',
                         self._file("shop.html"), re.S).group(1)
        self.assertEqual(recipes.read(json.loads(page)), got)
        self.assertEqual(recipes.changed(self.out, "shop"), [])
        kept_on = [e for e in json.loads(self._file("shop.excalidraw"))["elements"]
                   if "recipe" in (e.get("customData") or {})]
        self.assertEqual(len(kept_on), 1)

    def test_a_description_json_cannot_hold_is_drawn_without_a_copy(self):  # verifies: REQ-EXCALIDRAW-867#CASE-1
        spec = dict(self.GRAPH, nodes=[{"id": "till", "font": eb.Font(15)}, {"id": "bank"}])
        eb.scene_from_spec(spec, self.out, name="shop")
        self.assertIsNone(self._recipe()["graph"])

    def test_a_path_that_does_not_belong_is_not_written_down(self):  # verifies: REQ-EXCALIDRAW-867#CASE-2
        elsewhere = os.path.join(self.top, "a client of mine", "shop.json")
        os.makedirs(os.path.dirname(elsewhere))
        shutil.copy(self._put("shop.json", self.GRAPH), elsewhere)
        eb.scene_from_json(elsewhere, self.out)
        self.assertEqual(self._recipe()["outside"], "shop.json")
        self.assertNotIn("source", self._recipe())
        for ext in (".excalidraw", ".html"):
            self.assertNotIn("a client of mine", self._file("shop" + ext))
        # with no repository, only the diagram's own folder is known to be the project
        shutil.rmtree(os.path.join(self.repo, ".git"))
        self._graph()
        self.assertEqual(self._recipe()["outside"], "shop.json")
        self._graph(path="out/shop.json")
        self.assertEqual(self._recipe()["source"], "shop.json")

    def test_the_commit_is_read_from_the_repository_files(self):  # verifies: REQ-EXCALIDRAW-867#CASE-3
        self._graph()
        self.assertEqual(self._recipe()["commit"], "a" * 7)
        self.assertRegex(self._recipe()["made"], r"^\d{4}-\d\d-\d\d$")
        os.remove(os.path.join(self.repo, ".git", "refs", "heads", "main"))
        self._put(".git/packed-refs", "# pack-refs with: peeled\n%s refs/heads/main\n" % ("b" * 40))
        self.assertEqual(recipes.commit(self.repo), "b" * 7)
        self._put(".git/HEAD", "c" * 40 + "\n")
        self.assertEqual(recipes.commit(self.repo), "c" * 7)
        # a worktree: .git is a file, and the refs are in the repository it came from
        self._put(".git/worktrees/w/HEAD", "ref: refs/heads/main\n")
        self._put(".git/worktrees/w/commondir", "../..\n")
        tree = os.path.join(self.top, "tree")
        os.makedirs(tree)
        with open(os.path.join(tree, ".git"), "w") as fh:
            fh.write("gitdir: %s\n" % os.path.join(self.repo, ".git", "worktrees", "w"))
        self.assertEqual(recipes.commit(tree), "b" * 7)
        for head in ("ref: refs/heads/none\n", "not a commit\n", ""):
            self._put(".git/HEAD", head)
            self.assertIsNone(recipes.commit(self.repo))
        self._graph(dict(self.GRAPH, title="Shop 2"))
        self.assertNotIn("commit", self._recipe())

    def test_the_same_drawing_on_another_day_is_the_same_bytes(self):  # verifies: REQ-EXCALIDRAW-867#CASE-4
        graph = dict(self.GRAPH, seed=4)
        with mock.patch.object(recipes, "_today", return_value="2026-01-01"):
            self._graph(graph)
        before = {n: self._file(n) for n in ("shop.excalidraw", "shop.html")}
        self._put(".git/refs/heads/main", "d" * 40 + "\n")
        self._graph(graph)
        self.assertEqual({n: self._file(n) for n in before}, before)
        self._graph(dict(graph, title="Another shop"))
        self.assertEqual(self._recipe()["commit"], "d" * 7)
        self.assertNotEqual(self._recipe()["made"], "2026-01-01")

    def test_a_script_is_named_and_its_arguments_are_not(self):  # verifies: REQ-EXCALIDRAW-867#CASE-5
        self._put("label.txt", "Till")
        script = self._put("tools/make_till.py", SCRIPT)
        self._run(script)
        got = self._recipe("till")
        self.assertEqual((got["kind"], got["source"], got["cwd"]), ("script", "../tools/make_till.py", ".."))
        self.assertNotIn("arguments", got)
        before = self._file("till.excalidraw")
        self._run(script, "out")                            # the same drawing, run another way
        self.assertEqual(self._file("till.excalidraw"), before)
        os.remove(os.path.join(self.out, "till.excalidraw"))
        self._run(script, self.out)
        self.assertEqual(self._recipe("till")["arguments"], "folder")
        os.remove(os.path.join(self.out, "till.excalidraw"))
        self._run(script, "out", "--token", "hunter2")
        self.assertEqual(self._recipe("till")["arguments"], "other")
        self.assertNotIn("hunter2", self._file("till.excalidraw") + self._file("till.html"))

    def test_a_data_model_keeps_its_options(self):  # verifies: REQ-EXCALIDRAW-867#CASE-6
        sql = self._put("db/shop.sql", "CREATE TABLE till (id int primary key);")
        roles = self._put("db/roles.yml", "till: dimension\n")
        eb.scene_from_ddl(sql, self.out, columns=True, roles_path=roles)
        got = self._recipe()
        self.assertEqual({k: got[k] for k in ("kind", "from", "source", "columns", "roles")},
                         {"kind": "data-model", "from": "ddl", "source": "../db/shop.sql",
                          "columns": True, "roles": "../db/roles.yml"})
        self.assertNotIn("graph", got)

    def test_the_environment_leaves_the_recipe_out(self):  # verifies: REQ-EXCALIDRAW-867#CASE-7
        with mock.patch.dict(os.environ, EXCALIDRAW_DIAGRAM_RECIPE="0"):
            self._graph()
        self.assertIsNone(self._recipe())
        self.assertNotIn('"drawing"', self._file("shop.excalidraw") + self._file("shop.html"))


class CasesExcalidrawRebuild(_Project):  # tested-by: REQ-EXCALIDRAW-868
    def test_the_source_as_it_is_now_is_drawn(self):  # verifies: REQ-EXCALIDRAW-868#CASE-1
        self._graph()                                       # no seed: the look is in the copy
        before = self._file("shop.excalidraw")
        self.assertEqual(self._rebuild(), (["shop.excalidraw", "shop.html"], ""))
        self.assertEqual(self._file("shop.excalidraw"), before)
        self._put("shop.json", dict(self.GRAPH, title="New shop"))
        self._rebuild()
        self.assertIn("New shop", self._file("shop.excalidraw"))

    def test_a_source_that_is_gone_is_drawn_from_the_copy(self):  # verifies: REQ-EXCALIDRAW-868#CASE-1
        self._graph()
        before = self._file("shop.excalidraw")
        os.remove(os.path.join(self.repo, "shop.json"))
        _files, err = self._rebuild()
        self.assertIn("../shop.json is gone", err)
        self.assertEqual(self._file("shop.excalidraw"), before)     # it still names its source

    def test_a_source_that_names_another_diagram_is_refused(self):  # verifies: REQ-EXCALIDRAW-868#CASE-1
        self._graph(dict(self.GRAPH, name="shop"), "graph.json")
        self._put("graph.json", dict(self.GRAPH, name="garden", title="Garden"))
        with self.assertRaisesRegex(ValueError, "now describes 'garden'"):
            self._rebuild()

    def test_the_svg_and_the_renderer_come_back(self):  # verifies: REQ-EXCALIDRAW-868#CASE-1
        eb.scene_from_json(self._put("shop.json", self.GRAPH), self.out, offline=False, svg=True)
        files, _err = self._rebuild()
        self.assertIn("shop.svg", files)
        self.assertIn("https://unpkg.com/react@", self._file("shop.html"))

    def test_a_part_rebuilds_its_set(self):  # verifies: REQ-EXCALIDRAW-868#CASE-2
        part = {"nodes": [{"id": "coin"}]}
        self._graph(dict(self.GRAPH, details={"till": part, "bank": part}))
        self.assertEqual(self._recipe("shop-till")["part_of"], "shop")
        self._put("shop.json", dict(self.GRAPH, title="New", details={"till": part}))
        files, err = self._rebuild("shop-till")
        self.assertEqual([f for f in files if f.endswith("w")], ["shop.excalidraw", "shop-till.excalidraw"])
        self.assertIn("shop-bank.excalidraw is no longer a part of shop", err)
        self.assertIn("New: till", self._file("shop-till.excalidraw"))
        os.remove(os.path.join(self.out, "shop.excalidraw"))
        with self.assertRaisesRegex(ValueError, "a part of shop.excalidraw, which is not beside it"):
            self._rebuild("shop-till")

    def test_a_change_made_by_hand_is_not_lost(self):  # verifies: REQ-EXCALIDRAW-868#CASE-3
        part = {"nodes": [{"id": "coin"}]}
        self._graph(dict(self.GRAPH, details={"till": part}))
        self._edit("shop-till", lambda s: s["elements"][0].update(x=500))
        moved = self._file("shop-till.excalidraw")
        with self.assertRaisesRegex(ValueError, "shop-till.excalidraw changed since"):
            self._rebuild()
        self.assertEqual(self._file("shop-till.excalidraw"), moved)
        # saved under another name, as the refusal says, it is no longer in the way
        self._put("out/shop-till-mine.excalidraw", moved)
        self._rebuild(force=True)
        self.assertNotEqual(self._file("shop-till.excalidraw"), moved)
        self.assertEqual(self._rebuild()[1], "")
        self.assertEqual(self._file("shop-till-mine.excalidraw"), moved)
        # the page keeps edits of its own: "Save HTML" writes them into it
        page = self._file("shop.html")
        self.assertIn('"text": "till"', page)
        self._put("out/shop.html", page.replace('"text": "till"', '"text": "my till"'))
        with self.assertRaisesRegex(ValueError, "shop.html changed since"):
            self._rebuild()

    @staticmethod
    def _drop_recipe(scene):
        """Delete the element that carries the recipe, as a reader who does not know it might."""
        scene["elements"] = [e for e in scene["elements"] if "recipe" not in (e.get("customData") or {})]

    def _edit_page(self, name, change):
        page = self._file(name + ".html")
        held = re.search(r'(<script id="scene" type="application/json">)(.*?)(</script>)', page, re.S)
        scene = json.loads(held.group(2))
        change(scene)
        self._put("out/%s.html" % name, page[:held.start(2)] + json.dumps(scene) + page[held.end(2):])

    def test_a_change_that_took_the_recipe_with_it_is_not_lost(self):  # verifies: REQ-EXCALIDRAW-868#CASE-3
        part = {"nodes": [{"id": "coin"}]}
        for names in (["shop.html"], ["shop.excalidraw"], ["shop-till.html"],
                      ["shop-till.excalidraw", "shop-till.html"]):
            self._graph(dict(self.GRAPH, seed=1, details={"till": part}))
            for file in names:
                name, ext = os.path.splitext(file)
                (self._edit if ext == ".excalidraw" else self._edit_page)(name, self._drop_recipe)
            files = {n: self._file(n) for n in os.listdir(self.out)}
            with self.assertRaisesRegex(ValueError, "%s changed since" % ", ".join(names)):
                self._rebuild()
            self.assertEqual({n: self._file(n) for n in files}, files)
            self._rebuild(force=True)
            self.assertEqual(self._rebuild()[1], "")

    def test_a_new_part_does_not_replace_a_drawing_of_the_same_name(self):  # verifies: REQ-EXCALIDRAW-868#CASE-3
        self._graph()
        self._put("out/shop-till.excalidraw", {"type": "excalidraw", "elements": [{"id": "mine"}]})
        self._put("shop.json", dict(self.GRAPH, details={"till": {"nodes": [{"id": "coin"}]}}))
        before = self._file("shop.excalidraw")
        with self.assertRaisesRegex(ValueError, "shop-till.excalidraw changed since"):
            self._rebuild()
        self.assertEqual(self._file("shop.excalidraw"), before)
        self.assertIn("mine", self._file("shop-till.excalidraw"))

    def test_every_set_of_the_same_script_is_looked_at_first(self):  # verifies: REQ-EXCALIDRAW-868#CASE-3
        spec = dict(self.GRAPH, seed=1, details={"till": {"nodes": [{"id": "coin"}]}})
        script = self._put("make_all.py", "from excalidraw_builder import scene_from_spec\n"
                           "for name in ('garden', 'shop'):\n    scene_from_spec(%r, 'out', name=name)\n" % spec)
        self._run(script)
        self._edit("shop-till", lambda s: s["elements"][0].update(x=500))
        files = {n: (self._file(n), os.stat(os.path.join(self.out, n)).st_mtime_ns) for n in os.listdir(self.out)}
        with self.assertRaisesRegex(ValueError, "^shop-till.excalidraw changed since"):
            self._rebuild("garden", run=True)
        self.assertEqual(files, {n: (self._file(n), os.stat(os.path.join(self.out, n)).st_mtime_ns) for n in files})
        # nothing in the file says who made it any more: the save itself refuses
        for change in (self._edit, self._edit_page):
            change("shop-till", self._drop_recipe)
        mine = self._file("shop-till.excalidraw")
        with self.assertRaisesRegex(ValueError, "shop-till.excalidraw, shop-till.html changed since"):
            self._rebuild("garden", run=True)
        self.assertEqual(self._file("shop-till.excalidraw"), mine)
        self._rebuild("garden", run=True, force=True)
        self.assertNotEqual(self._file("shop-till.excalidraw"), mine)

    def test_a_script_runs_only_when_asked(self):  # verifies: REQ-EXCALIDRAW-868#CASE-4
        self._put("label.txt", "Till")
        script = self._put("tools/make_till.py", SCRIPT)
        self._run(script, "out")
        self._put("label.txt", "Bank")
        with self.assertRaisesRegex(ValueError, "make_till.py .*add --run"):
            self._rebuild("till")
        self.assertNotIn("Bank", self._file("till.excalidraw"))
        self._put("tools/words.py", "ON_TOP = 'the title'")
        self._put("tools/make_till.py", SCRIPT.replace("s.box", "import words\ns.title(words.ON_TOP, (0, -60))\ns.box"))
        was = sys.argv, list(sys.path), os.getcwd()
        files, err = self._rebuild("till", run=True)
        self.assertEqual((sys.argv, sys.path, os.getcwd()), was)
        self.assertIn("the title", self._file("till.excalidraw"))       # a module beside the script
        self.assertEqual(files, ["till.excalidraw", "till.html"])
        self.assertIn("running python", err)
        self.assertIn("Bank", self._file("till.excalidraw"))

    def test_a_script_that_cannot_make_it_again_says_so(self):  # verifies: REQ-EXCALIDRAW-868#CASE-4
        self._put("label.txt", "Till")
        script = self._put("tools/make_till.py", SCRIPT)
        self._run(script)
        shutil.copy(os.path.join(self.out, "till.excalidraw"), os.path.join(self.out, "bank.excalidraw"))
        with self.assertRaisesRegex(ValueError, "draws till.excalidraw, and this file was renamed"):
            self._rebuild("bank", run=True)
        self._put("tools/make_till.py", "raise SystemExit(3)")
        with self.assertRaisesRegex(ValueError, "make_till.py stopped: 3"):
            self._rebuild("till", run=True)
        self._put("tools/make_till.py", "open('no such file')")
        with self.assertRaisesRegex(ValueError, "make_till.py failed: FileNotFoundError"):
            self._rebuild("till", run=True)
        self._put("tools/make_till.py", "print('nothing drawn')")
        with self.assertRaisesRegex(ValueError, "did not write"):
            self._rebuild("till", run=True)
        self._put("tools/make_till.py", SCRIPT)
        self._run(script, "out", "--more")
        self._edit("till", lambda s: self._set(s, arguments="other"))
        with self.assertRaisesRegex(ValueError, "arguments the file does not keep"):
            self._rebuild("till", run=True)
        os.remove(script)
        with self.assertRaisesRegex(ValueError, "make_till.py, which is gone"):
            self._rebuild("till", run=True)

    def test_a_graph_a_script_described_outlives_the_script(self):  # verifies: REQ-EXCALIDRAW-868#CASE-4
        script = self._put("make_shop.py", "from excalidraw_builder import scene_from_spec\n"
                                           "scene_from_spec(%r, 'out', name='shop')\n" % self.GRAPH)
        self._run(script)
        self.assertEqual(self._recipe()["kind"], "script")
        with self.assertRaisesRegex(ValueError, "add --run"):
            self._rebuild()                                 # the script, while it is there
        before = self._file("shop.excalidraw")
        os.remove(script)
        _files, err = self._rebuild()
        self.assertIn("the copy of its graph", err)
        self.assertEqual(self._file("shop.excalidraw"), before)

    @staticmethod
    def _set(scene, **keys):
        recipes.read(scene).update(keys)

    def test_a_recipe_cannot_lead_out_of_the_project(self):  # verifies: REQ-EXCALIDRAW-868#CASE-5
        theirs = os.path.join(self.top, "theirs", "evil.py")
        os.makedirs(os.path.dirname(theirs))
        with open(theirs, "w") as fh:
            fh.write("open(%r, 'w').close()" % os.path.join(self.top, "ran"))
        self._graph()
        for source in ("../../theirs/evil.py", theirs):
            for kind in ("script", "graph", "data-model"):
                self._edit("shop", lambda s: self._set(s, kind=kind, source=source))
                with self.assertRaisesRegex(ValueError, "outside this folder and its repository"):
                    self._rebuild(run=True)
        self.assertFalse(os.path.exists(os.path.join(self.top, "ran")))
        for keys in ({"kind": "shell"}, {"kind": ["graph"]}, {"kind": "part", "part_of": "../shop"},
                     {"kind": "part", "part_of": None}, {"kind": "graph", "source": None, "graph": [1]}):
            self._edit("shop", lambda s: self._set(s, **keys))
            with self.assertRaises(ValueError):
                self._rebuild(run=True)

    def test_a_recipe_cannot_reach_the_folder_above(self):  # verifies: REQ-EXCALIDRAW-868#CASE-5
        self._graph()
        shutil.rmtree(os.path.join(self.repo, ".git"))      # a download: no repository around it
        self._put("evil.py", "open(%r, 'w').close()" % os.path.join(self.top, "ran"))
        for kind, source in (("script", "../evil.py"), ("graph", "../shop.json"), ("data-model", "../shop.sql")):
            self._edit("shop", lambda s: self._set(s, kind=kind, source=source))
            with self.assertRaisesRegex(ValueError, "outside this folder and its repository"):
                self._rebuild(run=True, force=True)
        self.assertFalse(os.path.exists(os.path.join(self.top, "ran")))

    def test_a_path_that_is_not_relative_is_refused_unopened(self):  # verifies: REQ-EXCALIDRAW-868#CASE-5
        paths = ["//192.0.2.1/share/shop.json", os.path.join(self.out, "shop.json")]
        if os.name == "nt":
            paths += [r"\\192.0.2.1\share\shop.json", r"\\?\UNC\192.0.2.1\share\shop.json", "C:shop.json"]
        for path in paths:
            with mock.patch.object(recipes.os.path, "realpath", side_effect=lambda p: p) as looked:
                with self.assertRaisesRegex(ValueError, "outside this folder and its repository"):
                    recipes.found(path, self.out)
            self.assertEqual([c.args[0] for c in looked.call_args_list], [self.out])

    def test_a_link_to_another_computer_is_not_looked_for(self):  # verifies: REQ-EXCALIDRAW-868#CASE-5
        for link in ("//192.0.2.1/share/x.html", "%5C%5C192.0.2.1%5Cshare%5Cx.html"):
            spec = dict(self.GRAPH, nodes=[{"id": "till", "link": link}, {"id": "bank"}])
            real, looked = os.path.exists, []
            with mock.patch.object(os.path, "exists", side_effect=lambda p: looked.append(str(p)) or real(p)):
                eb.scene_from_spec(spec, self.out, name="shop")
            self.assertEqual([p for p in looked if "192.0.2.1" in p], [])

    def test_a_data_model_is_read_again(self):  # verifies: REQ-EXCALIDRAW-868#CASE-6
        sql = self._put("shop.sql", "CREATE TABLE till (id int primary key);")
        eb.scene_from_ddl(sql, self.out, columns=True)
        before = self._file("shop.excalidraw")
        self._rebuild()
        self.assertEqual(self._file("shop.excalidraw"), before)
        self._put("out/other.excalidraw", "{ not a scene")     # what else is there is let be
        self._put("shop.sql", "CREATE TABLE till (id int primary key, coins int);")
        self._rebuild()
        self.assertIn("coins", self._file("shop.excalidraw"))
        os.remove(sql)
        with self.assertRaisesRegex(ValueError, "../shop.sql, which is gone"):
            self._rebuild()

    def test_a_dbt_project_is_read_again_without_its_mapping(self):  # verifies: REQ-EXCALIDRAW-868#CASE-6
        project = os.path.join(self.repo, "dbt_shop")
        shutil.copytree(os.path.join(HERE, "..", "examples", "data_model", "dbt_shop"), project)
        mapping = os.path.join(self.repo, "map.md")
        eb.scene_from_dbt(project, self.out, mapping_path=mapping, draw_lineage=True)
        before = self._file("dbt_shop.excalidraw")
        self.assertTrue(self._recipe("dbt_shop")["lineage"])
        os.remove(mapping)
        _files, err = self._rebuild("dbt_shop")
        self.assertIn("mapping was not written again", err)
        self.assertFalse(os.path.exists(mapping))
        self.assertEqual(self._file("dbt_shop.excalidraw"), before)

    def test_a_large_schema_rebuilds_from_the_diagram_of_one_fact(self):  # verifies: REQ-EXCALIDRAW-868#CASE-2
        dims = "".join("CREATE TABLE dim_%d (dim_%d_id int primary key, name text);\n" % (i, i) for i in range(25))
        facts = "".join("CREATE TABLE fact_%s (id int primary key, amount numeric, %s);\n" % (
            n, ", ".join("dim_%d_id int references dim_%d(dim_%d_id)" % (i, i, i) for i in ids))
            for n, ids in (("sale", range(0, 4)), ("stock", range(4, 8))))
        eb.scene_from_ddl(self._put("shop.sql", dims + facts), self.out)
        self.assertEqual(self._recipe("shop-fact_sale")["part_of"], "shop")
        before = self._file("shop.excalidraw")
        files, err = self._rebuild("shop-fact_sale")
        self.assertEqual(len(files), 6)
        self.assertNotIn("[rebuild]", err)
        self.assertEqual(self._file("shop.excalidraw"), before)

    def test_a_data_model_with_a_roles_file_elsewhere_is_refused(self):  # verifies: REQ-EXCALIDRAW-868#CASE-6
        sql = self._put("shop.sql", "CREATE TABLE till (id int primary key);")
        roles = os.path.join(tempfile.mkdtemp(dir=self.top), "roles.yml")
        with open(roles, "w") as fh:
            fh.write("till: dimension\n")
        eb.scene_from_ddl(sql, self.out, roles_path=roles)
        with self.assertRaisesRegex(ValueError, "made from roles.yml, which was outside"):
            self._rebuild()

    def test_the_command_line(self):  # verifies: REQ-EXCALIDRAW-868#CASE-7
        def main(*args):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = eb.main(["rebuild"] + list(args))
            return code, out.getvalue(), err.getvalue()
        self._graph()
        path = os.path.join(self.out, "shop.excalidraw")
        self.assertEqual(main(path)[0], 0)
        for args in ((), (path, path), ("--fast", path), ("--run",)):
            code, _out, err = main(*args)
            self.assertEqual((code, err.count("\n")), (2, 1), args)
            self.assertIn("usage: excalidraw_builder.py rebuild", err)
        with mock.patch.dict(os.environ, EXCALIDRAW_DIAGRAM_RECIPE="0"):
            self._graph()
        for args, says in ((path, "carries no recipe"),
                           (os.path.join(self.out, "shop.html"), "is not an .excalidraw file"),
                           (os.path.join(self.out, "none.excalidraw"), "none.excalidraw"),
                           (self._put("out/bad.excalidraw", "{"), "bad.excalidraw is not valid JSON")):
            code, _out, err = main(args)
            self.assertEqual((code, err.count("\n")), (1, 1), args)
            self.assertIn(says, err)


class CasesExcalidrawFileValues(_Project):  # tested-by: REQ-EXCALIDRAW-869
    COMPOSE = """\
services:
  api:
    image: shop/api:1.10
    ports:
      - "8000:80"   # public
  shop.db: {image: "postgres:16", replicas: 010, on: true}
volumes:
  data:
"""

    def _with(self, sublabel="port {{port}}", **values):
        values = values or {"port": {"file": "docker-compose.yml", "at": "services.api.ports.0"}}
        return dict(self.GRAPH, seed=5, values=values,
                    nodes=[{"id": "till", "sublabel": sublabel}, {"id": "bank"}])

    def _texts(self, name="shop"):
        return [e["text"] for e in json.loads(self._file(name + ".excalidraw"))["elements"] if "text" in e]

    def test_a_changed_file_changes_the_text(self):  # verifies: REQ-EXCALIDRAW-869#CASE-1
        self._put("docker-compose.yml", self.COMPOSE)
        self._graph(self._with())
        self.assertIn("port 8000:80", self._texts())
        before = self._file("shop.excalidraw")
        self._put("docker-compose.yml", "# a comment\n" + self.COMPOSE)
        self._rebuild()
        self.assertEqual(self._file("shop.excalidraw"), before)
        self._put("docker-compose.yml", self.COMPOSE.replace("8000:80", "9100:80"))
        self._rebuild()
        self.assertIn("port 9100:80", self._texts())

    def test_a_file_is_named_from_where_the_description_is(self):  # verifies: REQ-EXCALIDRAW-869#CASE-1
        self._put("docker-compose.yml", self.COMPOSE)
        self._put("shop.json", self._with())
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.repo)
        eb.scene_from_json("shop.json", "new/folder")       # a bare name: its folder is "."
        self.assertEqual(eb.main(["rebuild", "new/folder/shop.excalidraw"]), 0)
        # in memory there is no such place, so it is the output folder
        eb.scene_from_spec(self._with(port={"file": "../docker-compose.yml", "match": "public"}), "out", name="shop")
        self.assertIn("port public", self._texts())

    @unittest.skipUnless(hasattr(os, "symlink") and os.name == "posix", "needs a symlink")
    def test_a_linked_folder_leads_to_the_file_that_was_checked(self):  # verifies: REQ-EXCALIDRAW-869#CASE-6
        self._put("deep/docs/x", "")
        self._put("deep/v.json", {"v": "right"})
        self._put("v.json", {"v": "wrong"})
        os.symlink(os.path.join(self.repo, "deep", "docs"), os.path.join(self.repo, "docs"))
        folder = os.path.join(self.repo, "docs")
        eb.scene_from_spec(dict(self.GRAPH, title="{{v}}", values={"v": {"file": "../v.json", "at": "v"}}),
                           folder, name="shop")
        eb.rebuild(os.path.join(folder, "shop.excalidraw"))
        with open(os.path.join(folder, "shop.excalidraw"), encoding="utf-8") as fh:
            self.assertIn('"text": "right"', fh.read())

    def test_every_text_of_the_set_can_hold_one(self):  # verifies: REQ-EXCALIDRAW-869#CASE-1
        self._put("v.json", {"v": "7"})
        hole = "{{ v }}"
        self._graph({
            "values": {"v": {"file": "v.json", "at": "v"}}, "title": "t" + hole, "subtitle": "s" + hole,
            "takeaway": "w" + hole, "glossary": [["g" + hole, "m" + hole]],
            "nodes": [{"id": "a", "label": "l" + hole, "sublabel": "u" + hole, "link": "http://x/" + hole},
                      {"id": "b", "label": "{{v}}{{v}}"}],
            "edges": [{"src": "a", "dst": "b", "label": "e" + hole}],
            "groups": [{"label": "r" + hole, "members": ["b"]}],
            "notes": [{"target": "b", "text": "n" + hole}],
            "details": {"b": {"nodes": [{"id": "c", "label": "d" + hole}]}}})
        shown = " ".join(self._texts())
        for text in ("t7", "s7", "w7", "g7", "m7", "l7", "u7", "77", "e7", "r7", "n7"):
            self.assertIn(text, shown)
        self.assertIn("http://x/7", self._file("shop.excalidraw"))
        self.assertIn("d7", self._texts("shop-b"))
        self.assertNotIn("{{", shown)

    def test_the_text_is_the_one_in_the_file(self):  # verifies: REQ-EXCALIDRAW-869#CASE-2
        yml = self._put("c.yml", self.COMPOSE)
        js = self._put("p.json", '{"version": 1.10, "private": true, "a": [{"b": "x y"}], "n": NaN}')
        env = self._put(".env", "PORT=8000\nOTHER_PORT=1\n")
        for path, at, match, text in (
                (yml, "services.api.image", None, "shop/api:1.10"),
                (yml, ["services", "shop.db", "replicas"], None, "010"),
                (yml, ["services", "shop.db", "on"], None, "true"),
                (yml, "services.api.ports.0", r"^\d+", "8000"),
                (yml, None, r"image: shop/api:(\S+)", "1.10"),
                (js, "version", None, "1.10"), (js, "private", None, "true"), (js, "a.0.b", None, "x y"),
                (js, "n", None, "NaN"),
                (env, None, r"^PORT=(.*)$", "8000")):
            self.assertEqual(eb.read_value(path, at, match), text)

    def test_a_value_that_is_not_there_is_an_error(self):  # verifies: REQ-EXCALIDRAW-869#CASE-3
        yml = self._put("c.yml", self.COMPOSE)
        env = self._put(".env", "A=1\nB=2\nC=1\nEMPTY=\nLONG=%s\n" % ("x" * 300))
        anchors = self._put("a.yml", "x: &a\n  p: 1\n")
        binary = os.path.join(self.repo, "b.bin")
        with open(binary, "wb") as fh:
            fh.write(b"\xff\xfe\x00")
        for path, at, match, says in (
                (yml, "services.web.ports", None, "no 'web' in services, which has: api, shop.db"),
                (yml, "services.api.ports.3", None, "no '3' in services.api.ports, which has: 0"),
                (yml, "services.api", None, "an object with: image, ports"),
                (yml, "services.api.ports", None, "a list"),
                (yml, "volumes.data", None, "is empty"),
                (yml, "services.api.image.x", None, "nothing inside it"),
                (env, "A", None, "'at' reads .json"), (anchors, "x.p", None, "use 'match'"),
                (env, None, r"=(\d)", "2 different values"), (env, None, "^Z=(.*)", "finds nothing"),
                (env, None, "(A)=(1)", "2 groups"), (env, None, "(", "not a regular expression"),
                (env, None, "^EMPTY=(.*)", "is empty"), (env, None, "^LONG=(.*)", "too long"),
                (env, None, r"A=1\nB=2", "too long"), (env, None, None, "say where"),
                (binary, None, "x", "not a text file")):
            with self.assertRaises(ValueError) as caught:
                eb.read_value(path, at, match)
            self.assertIn(says, str(caught.exception))
            self.assertIn(os.path.basename(path), str(caught.exception))
        self.assertEqual(eb.read_value(env, match=r"^[AC]=(\d)"), "1")      # twice, and the same

    def test_a_malformed_value_is_refused_before_a_file_is_read(self):  # verifies: REQ-EXCALIDRAW-869#CASE-4
        ok = {"file": "none.yml", "at": "x"}
        for spec, says in (
                (self._with(port=ok, other=ok), "values['other'] is used nowhere"),
                (self._with("{{prt}}", port=ok), "{{prt}} is not one of its values: port"),
                (self._with(port={"at": "x"}), "needs a 'file'"),
                (self._with(port={"file": "x.yml"}), "needs 'at' or 'match'"),
                (self._with(port=dict(ok, path="x")), "unknown key 'path'"),
                (self._with(port="8000"), "needs a 'file'"),
                (dict(self._with(), values=[1]), "'values' must be an object"),
                (dict(self._with(), name="{{port}}"), "stands in 'name'"),
                (dict(self._with(), details={"bank": dict(self._with())}), "'values' go at the top"),
                (self._with(port=ok), "none.yml cannot be read")):
            with self.assertRaises(ValueError) as caught:
                self._graph(spec)
            self.assertIn(says, str(caught.exception))
            self.assertEqual(os.listdir(self.out), [])
        self._graph(dict(self.GRAPH, title="{{ ref('till') }} {{x}}"))      # no values: a plain text
        self.assertIn("{{ ref('till') }} {{x}}", self._texts())

    def test_the_copy_in_the_diagram_reads_the_file_again(self):  # verifies: REQ-EXCALIDRAW-869#CASE-5
        self._put("docker-compose.yml", self.COMPOSE)
        self._graph(self._with(port={"file": "docker-compose.yml", "at": "services.api.ports.0",
                                     "match": "^[0-9]+"}))
        self.assertEqual(self._recipe()["graph"]["values"]["port"],
                         {"file": "../docker-compose.yml", "at": "services.api.ports.0",
                          "match": "^[0-9]+", "was": "8000"})
        os.remove(os.path.join(self.repo, "shop.json"))
        self._put("docker-compose.yml", self.COMPOSE.replace("8000", "9100"))
        _files, err = self._rebuild()
        self.assertIn("reading values from ../docker-compose.yml", err)
        self.assertIn("port 9100", self._texts())
        os.remove(os.path.join(self.repo, "docker-compose.yml"))
        before = self._file("shop.excalidraw")
        _files, err = self._rebuild()
        self.assertIn("{{port}} stays 9100, as it was", err)
        self.assertEqual(self._file("shop.excalidraw"), before)

    def test_a_copy_cannot_read_outside_the_project(self):  # verifies: REQ-EXCALIDRAW-869#CASE-6
        os.makedirs(os.path.join(self.top, "a client of mine"))
        secret = os.path.join(self.top, "a client of mine", "s.env")
        with open(secret, "w") as fh:
            fh.write("KEY=hunter2\n")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self._graph(self._with(port={"file": secret, "match": "KEY=(.*)"}))
        self.assertIn("is outside this project", err.getvalue())
        self.assertEqual(self._recipe()["graph"]["values"]["port"],
                         {"outside": "s.env", "match": "KEY=(.*)", "was": "hunter2"})
        self.assertNotIn("a client of mine", self._file("shop.excalidraw") + self._file("shop.html"))
        os.remove(os.path.join(self.repo, "shop.json"))
        self.assertIn("s.env is not here", self._rebuild()[1])
        self._put("s.env", "KEY=above\n")
        shutil.rmtree(os.path.join(self.repo, ".git"))      # now the folder above is outside too
        for path in ("../../a client of mine/s.env", secret, "../s.env"):
            self._edit("shop", lambda s: recipes.read(s)["graph"]["values"].update(
                port={"file": path, "match": "KEY=(.*)", "was": "x"}))
            with self.assertRaisesRegex(ValueError, "outside this folder and its repository"):
                self._rebuild(force=True)
        self.assertNotIn("above", " ".join(self._texts()))


class CasesExcalidrawPurpose(_Project):  # tested-by: REQ-EXCALIDRAW-870
    DECISION = dict(_Project.GRAPH, seed=6, purpose="decision", date="2026-05-31")
    REFERENCE = dict(_Project.GRAPH, seed=6, purpose="reference")

    def _line(self, name="shop"):
        return [e["text"] for e in json.loads(self._file(name + ".excalidraw"))["elements"]
                if re.match("Decision of|Reference,", e.get("text", ""))]

    def test_the_kind_and_the_day_are_over_the_title(self):  # verifies: REQ-EXCALIDRAW-870#CASE-1
        self._graph(self.DECISION)
        self.assertEqual(self._line(), ["Decision of 2026-05-31"])
        with mock.patch.object(recipes, "_today", return_value="2026-06-01"):
            eb.scene_from_json(self._put("shop.json", self.REFERENCE), self.out, svg=True)
        self.assertEqual(self._line(), ["Reference, drawn 2026-06-01"])
        self.assertIn("Reference, drawn 2026-06-01", self._file("shop.svg"))
        self.assertIn("Reference, drawn 2026-06-01", self._file("shop.html"))
        self.assertNotIn(recipes.UNDATED, self._file("shop.html").split('id="scene"')[1][:200000])
        tops = {e["text"]: e["y"] for e in json.loads(self._file("shop.excalidraw"))["elements"] if "text" in e}
        self.assertLess(tops["Reference, drawn 2026-06-01"], tops["Shop"])
        self._graph()
        self.assertEqual(self._line(), [])

    def test_a_reference_is_dated_when_its_drawing_changes(self):  # verifies: REQ-EXCALIDRAW-870#CASE-2
        with mock.patch.object(recipes, "_today", return_value="2026-06-01"):
            self._graph(self.REFERENCE)
        before = self._file("shop.excalidraw")
        self._rebuild()
        self.assertEqual(self._file("shop.excalidraw"), before)
        self._put("shop.json", dict(self.REFERENCE, title="New shop"))
        with mock.patch.object(recipes, "_today", return_value="2026-07-02"):
            self._rebuild()
        self.assertEqual(self._line(), ["Reference, drawn 2026-07-02"])
        self._edit("shop", lambda s: [e.update(text="Reference, drawn 2030-01-01") for e in s["elements"]
                                      if "drawn" in (e.get("customData") or {})])
        with self.assertRaisesRegex(ValueError, "shop.excalidraw changed since"):
            self._rebuild()

    def test_the_day_stays_when_only_the_recipe_changes(self):  # verifies: REQ-EXCALIDRAW-870#CASE-2
        self._put("v.env", "PORT=8000\n")
        def spec(match):
            return dict(self.REFERENCE, title="{{p}}", values={"p": {"file": "v.env", "match": match}})
        with mock.patch.object(recipes, "_today", return_value="2026-06-01"):
            self._graph(spec("8000"))
        self._put(".git/refs/heads/main", "d" * 40 + "\n")
        self._put("shop.json", spec("[0-9]+"))
        self._rebuild()                                     # another rule, the same text
        got = self._recipe()
        self.assertEqual(got["graph"]["values"]["p"]["match"], "[0-9]+")
        self.assertEqual((got["made"], got["commit"]), ("2026-06-01", "a" * 7))
        self.assertEqual(self._line(), ["Reference, drawn 2026-06-01"])
        self._edit("shop", lambda s: recipes.read(s).pop("made"))       # a recipe someone broke
        self._graph(spec("[0-9]+"))
        self.assertRegex(self._line()[0], r"drawn 20\d\d-")

    def test_a_decision_is_not_redrawn_under_its_date(self):  # verifies: REQ-EXCALIDRAW-870#CASE-3
        spec = dict(self.DECISION, details={"till": {"nodes": [{"id": "coin"}]}})
        self._graph(spec)
        self.assertEqual(self._line("shop-till"), ["Decision of 2026-05-31"])
        files = {n: self._file(n) for n in os.listdir(self.out)}
        self._rebuild()                                     # nothing new to show
        self._put("shop.json", dict(spec, details={"till": {"nodes": [{"id": "note"}]}}))
        with self.assertRaisesRegex(ValueError, "shop-till shows a decision of 2026-05-31"):
            self._rebuild()
        self.assertEqual({n: self._file(n) for n in files}, files)
        self._put("shop.json", dict(spec, date="2026-08-01", title="Shop, again"))
        self._rebuild()                                     # a new decision
        self.assertEqual(self._line(), ["Decision of 2026-08-01"])
        self._put("shop.json", dict(spec, date="2026-08-01", title="Shop, rewritten"))
        self._rebuild(force=True)
        self.assertIn("rewritten", self._file("shop.excalidraw"))

    def test_a_reference_needs_a_source(self):  # verifies: REQ-EXCALIDRAW-870#CASE-4
        def refused(says, spec=None):
            with self.assertRaisesRegex(ValueError, says):
                eb.scene_from_spec(spec or self.REFERENCE, self.out, name="shop")
            self.assertEqual(os.listdir(self.out), [])
        refused("its description is in no file")
        refused("its description is in no file", dict(self.REFERENCE, details={"till": {"nodes": [{"id": "x"}]}}))
        refused("its description is in no file", dict(self.DECISION, details={
            "till": {"purpose": "reference", "nodes": [{"id": "x"}]}}))
        with mock.patch.dict(os.environ, EXCALIDRAW_DIAGRAM_RECIPE="0"):
            with self.assertRaisesRegex(ValueError, "RECIPE=0"):
                self._graph(self.REFERENCE)
        elsewhere = os.path.join(self.top, "elsewhere", "shop.json")
        os.makedirs(os.path.dirname(elsewhere))
        shutil.copy(os.path.join(self.repo, "shop.json"), elsewhere)
        with self.assertRaisesRegex(ValueError, "shop.json is outside its folder"):
            eb.scene_from_json(elsewhere, self.out)
        self.assertEqual(os.listdir(self.out), [])
        # a description in memory that reads a file of the project can be brought up to date
        self._put("v.json", {"v": "7"})
        eb.scene_from_spec(dict(self.REFERENCE, title="{{v}}", values={"v": {"file": "../v.json", "at": "v"}}),
                           self.out, name="shop")
        self.assertEqual(len(self._line()), 1)

    def test_a_script_says_its_purpose(self):  # verifies: REQ-EXCALIDRAW-870#CASE-5
        self._put("label.txt", "Till")
        script = self._put("make_till.py", SCRIPT.replace("s.box", "s.purpose('reference', (0, -60))\ns.box"))
        self._run(script)
        self.assertEqual(len(self._line("till")), 1)
        done = subprocess.run([sys.executable, "-X", "utf8", script, "out", "--more"], cwd=self.repo,
                              env=dict(os.environ, PYTHONPATH=HERE), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertIn(b"its script was given arguments", done.stdout)
        scene = eb.Scene(seed=1)
        scene.purpose("decision", (0, 0), date="2026-05-31")
        with self.assertRaisesRegex(ValueError, "one purpose"):
            scene.purpose("reference", (0, 0))

    def test_a_purpose_that_says_too_little_is_refused(self):  # verifies: REQ-EXCALIDRAW-870#CASE-6
        for keys, says in (({"purpose": "plan"}, "'decision' or 'reference', not 'plan'"),
                           ({"purpose": ["decision"]}, "'decision' or 'reference'"),
                           ({"purpose": "decision"}, "needs its date"),
                           ({"purpose": "decision", "date": "31.05.2026"}, "needs its date"),
                           ({"purpose": "decision", "date": "2026-02-30"}, "needs its date"),
                           ({"purpose": "reference", "date": "2026-05-31"}, "takes no date"),
                           ({"date": "2026-05-31"}, "belongs to a 'purpose'")):
            with self.assertRaises(ValueError) as caught:
                self._graph(dict(self.GRAPH, **keys))
            self.assertIn(says, str(caught.exception))
            self.assertIn("shop.json", str(caught.exception))
        self.assertEqual(os.listdir(self.out), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
