"""`ask --mutation ID`: requirement-linked mutation testing, report only
(ADR-0100). One small change at a time to the requirement's own code, in a
temporary copy of the repository, with its traced tests run against each;
the changes they miss are listed. Loaded only by this flag: `sync` and `gate`
never import it, and nothing here reaches the verdict, the map or the locks.

Three guards come before any score: the tests pass on the unchanged copy,
pass with the module only rewritten by `ast.unparse`, and fail when it raises
on import. Without the last, tests that never load the copy (wrong working
directory, stray PYTHONPATH) fail for their own reasons: a false 100%.
"""
# implements: REQ-MUTATION-1160
import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

from .git import _git
from .memberspans import _member_span_key, _py_def_spans
from .vacuoustests import _owner

MAX_MUTANTS = 60       # mutants run per call unless --max says otherwise
BASELINE_TIMEOUT = 600  # seconds for the unchanged copy, as an MCP call
_TIMEOUT_PAD = 5       # a mutant run may take 3x the baseline plus this
OPERATORS = ("comparison-flip", "and-or-swap", "plus-minus-swap",
             "constant-off-by-one", "return-none")
_FLIP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.GtE,
         ast.GtE: ast.Lt, ast.Gt: ast.LtE, ast.LtE: ast.Gt,
         ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot,
         ast.IsNot: ast.Is}
_CANARY = "raise RuntimeError('reqmap mutation canary')\n"


def _members(ws, rid):
    """({file: {(lo, hi)}}, skipped): the def-level spans `memberspans` keys
    to `rid`, and every other `implements:` member, with why it is left
    alone. A file-level tag or a non-Python file is never mutated."""
    spans, skipped, cache = {}, [], {}
    for kind, fp, line in (ws.members or {}).get(rid, ()):
        if kind != "implements":
            continue
        path = os.path.join(ws.code_root, fp)
        if fp not in cache:
            cache[fp] = _py_def_spans(path)
        _key, span = _member_span_key(cache[fp], fp, line, path)
        if span is None:
            why = "file-level tag" if fp.endswith(".py") else "not Python"
            skipped.append({"file": fp, "line": line, "reason": why})
        else:
            spans.setdefault(fp, set()).add(span[1:])
    return spans, skipped


def _resolve(tree, line, tested_by):
    """(class, [methods]) a tag at `line` points at, or a reason it cannot
    be run by `unittest`. A `tested-by:` tag on (or just above) a class
    names its `test*` methods; any other tag names the function it sits in
    or directly above, which must be a `test*` method of a class."""
    classes = [n for n in tree.body if isinstance(n, ast.ClassDef)]
    if tested_by:
        for c in classes:
            if 0 <= c.lineno - line <= 3:
                tests = [f for f in c.body if isinstance(
                    f, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and f.name.startswith("test")]
                return (c, tests) if c.bases and tests else \
                    "class is not a unittest TestCase with test methods"
    fns = [n for n in ast.walk(tree)
           if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    fn = _owner(fns, line)
    if tested_by and fn is not None and not fn.lineno <= line <= fn.end_lineno:
        fn = None
    if fn is None:
        return "file-level tag" if tested_by else "no test function"
    owner = [c for c in classes if fn in c.body]
    if not owner or not owner[0].bases or not fn.name.startswith("test"):
        return "not a test method of a unittest class (pytest-style?)"
    return owner[0], [fn]


def _traced_tests(ws, rid):
    """({test dir: [dotted ids]}, not_runnable): the unittest ids of the
    tests `rid`'s `verifies:` and `tested-by:` tags point at."""
    hits = [(fp, ln, False) for locs in (ws.ac_cover or {}).get(rid, {})
            .values() for fp, ln in locs]
    hits += [(fp, ln, True) for kind, fp, ln in (ws.members or {})
             .get(rid, ()) if kind == "tested-by"]
    groups, bad, trees = {}, [], {}
    for fp, line, tested_by in sorted(set(hits)):
        module = os.path.splitext(os.path.basename(fp))[0]
        if not fp.endswith(".py"):
            bad.append({"file": fp, "line": line, "reason": "not Python"})
            continue
        if fp not in trees:
            trees[fp] = _read(os.path.join(ws.code_root, fp))[1]
        got = "does not parse" if trees[fp] is None else \
            _resolve(trees[fp], line, tested_by)
        if isinstance(got, str) or not module.isidentifier():
            bad.append({"file": fp, "line": line, "reason": got
                        if isinstance(got, str) else "not an importable name"})
            continue
        groups.setdefault(os.path.dirname(fp), set()).update(
            "{}.{}.{}".format(module, got[0].name, fn.name) for fn in got[1])
    return {d: sorted(ids) for d, ids in groups.items()}, bad


def _read(path):
    """(text, tree) of a Python file, or (None, None) when it cannot be read."""
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
        return text, ast.parse(text)
    except (OSError, SyntaxError, ValueError):
        return None, None


def _sites(tree, spans):
    """[(line, col, operator, node index, sub index)] inside `spans`, in
    file order. The node index is the node's place in `ast.walk`, which is
    the same on every parse of the same text."""
    out = []
    for i, n in enumerate(ast.walk(tree)):
        line = getattr(n, "lineno", None)
        if line is None or not any(lo <= line <= hi for lo, hi in spans):
            continue
        at = (line, n.col_offset)
        if isinstance(n, ast.Compare):
            out += [at + (OPERATORS[0], i, k) for k, op in enumerate(n.ops)
                    if type(op) in _FLIP]
        elif isinstance(n, ast.BoolOp):
            out.append(at + (OPERATORS[1], i, 0))
        elif isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub)):
            out.append(at + (OPERATORS[2], i, 0))
        elif isinstance(n, ast.Constant) and type(n.value) in (int, float):
            out.append(at + (OPERATORS[3], i, 0))
        elif isinstance(n, ast.Return) and n.value is not None and not (
                isinstance(n.value, ast.Constant) and n.value.value is None):
            out.append(at + (OPERATORS[4], i, 0))
    return sorted(out)


def _mutant(src, site):
    """The text of `src` with the one change `site` names."""
    tree = ast.parse(src)
    n, op, k = list(ast.walk(tree))[site[3]], site[2], site[4]
    if op == OPERATORS[0]:
        n.ops[k] = _FLIP[type(n.ops[k])]()
    elif op == OPERATORS[1]:
        n.op = ast.Or() if isinstance(n.op, ast.And) else ast.And()
    elif op == OPERATORS[2]:
        n.op = ast.Sub() if isinstance(n.op, ast.Add) else ast.Add()
    elif op == OPERATORS[3]:
        n.value = n.value + 1
    else:
        n.value = ast.Constant(None)
    return ast.unparse(tree)


def _copy_repo(code_root):
    """(tempdir, code root inside it) holding the git-tracked files of the
    work tree `code_root` is in, or (None, None) outside a work tree."""
    top = (_git(["rev-parse", "--show-toplevel"], cwd=code_root) or "").strip()
    listing = _git(["ls-files", "-z"], cwd=top) if top else None
    if not listing:
        return None, None
    tmp = tempfile.mkdtemp(prefix="reqmap-mutation-")
    for rel in filter(None, listing.split("\0")):
        src = os.path.join(top, rel)
        if os.path.isfile(src) and not os.path.islink(src):
            dst = os.path.join(tmp, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
    rel = os.path.relpath(os.path.realpath(code_root), os.path.realpath(top))
    return tmp, os.path.normpath(os.path.join(tmp, rel))


def _run(groups, root, timeout):
    """'pass', 'fail' or 'timeout': the traced tests, run in the copy from
    each test file's own directory, where their dotted ids import."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    for d in sorted(groups):
        if not os.path.isdir(os.path.join(root, d)):
            return "fail"           # the test's folder is not in git
        try:
            r = subprocess.run(
                [sys.executable, "-X", "utf8", "-B", "-m", "unittest",
                 *groups[d]], cwd=os.path.join(root, d), env=env,
                timeout=timeout, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return "timeout"
        if r.returncode:
            return "fail"
    return "pass"


def _run_with(path, text, groups, root, timeout):
    """The outcome of the traced tests with `path` holding `text`; the
    file's bytes are put back whatever happens."""
    with open(path, "rb") as f:
        original = f.read()
    try:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return _run(groups, root, timeout)
    finally:
        with open(path, "wb") as f:
            f.write(original)


def _guards(rec, groups, sources, root):
    """The mutant timeout in seconds, or None with `rec['guard']` saying
    which guard refused to score."""
    start = time.monotonic()
    if _run(groups, root, BASELINE_TIMEOUT) != "pass":
        rec["guard"] = "baseline: the traced tests do not pass on the " \
                       "unchanged copy"
        return None
    timeout = 3 * (time.monotonic() - start) + _TIMEOUT_PAD
    for fp, src in sorted(sources.items()):
        path = os.path.join(root, fp)
        if _run_with(path, ast.unparse(ast.parse(src)), groups, root,
                     timeout) != "pass":
            rec["guard"] = "null mutant: {} rewritten by ast.unparse alone " \
                           "fails the traced tests".format(fp)
            return None
        if _run_with(path, _CANARY + src, groups, root, timeout) != "fail":
            rec["guard"] = "canary: the traced tests did not notice {} " \
                           "raising on import, so they do not load the " \
                           "copy".format(fp)
            return None
    return timeout


def mutation_report(ws, rid, max_mutants=None):  # implements: REQ-MUTATION-1160
    """The report as one record. Runs nothing in the working tree: every
    mutant is written into a temporary copy, which is removed after."""
    rec = {"id": rid, "generated": 0, "ran": 0, "killed": 0, "survived": 0,
           "timeout": 0, "compile_error": 0, "not_run": 0, "score": None,
           "guard": None, "tests": [], "not_runnable": [], "skipped": [],
           "survivors": [], "mutants": [],
           "max": MAX_MUTANTS if max_mutants is None else max(0, max_mutants)}
    if rid not in (ws.reqs or {}):
        rec["guard"] = "no requirement with id " + rid
        return rec
    spans, rec["skipped"] = _members(ws, rid)
    groups, rec["not_runnable"] = _traced_tests(ws, rid)
    rec["tests"] = [os.path.join(d, t).replace(os.sep, "/") if d else t
                    for d in sorted(groups) for t in groups[d]]
    sources, sites = {}, []
    for fp in sorted(spans):
        src, tree = _read(os.path.join(ws.code_root, fp))
        if tree is None:
            rec["skipped"].append({"file": fp, "line": 0,
                                   "reason": "does not parse"})
            continue
        sources[fp] = src
        sites += [(fp,) + s for s in _sites(tree, spans[fp])]
    rec["generated"] = len(sites)
    if not groups or not sites:
        rec["guard"] = "no runnable traced test" if not groups else \
            "no def-level Python member to mutate" if rec["skipped"] else \
            "the scan found no implements: member of this requirement " \
            "under the code root"
        return _tally(rec, sites, {})
    tmp, root = _copy_repo(ws.code_root)
    if tmp is None:
        rec["guard"] = "not a git work tree: nothing to copy"
        return _tally(rec, sites, {})
    try:
        for fp in sorted(sources):
            if not os.path.isfile(os.path.join(root, fp)):
                del sources[fp]
                rec["skipped"].append({"file": fp, "line": 0,
                                       "reason": "not in git"})
        sites = [s for s in sites if s[0] in sources]
        rec["generated"] = len(sites)
        timeout = _guards(rec, groups, sources, root)
        outcomes = {} if timeout is None else _score(
            sites[:rec["max"]], sources, groups, root, timeout)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return _tally(rec, sites, outcomes)


def _score(sites, sources, groups, root, timeout):
    """{site: outcome} for each mutant run. A timeout or a mutant that does
    not compile is never counted as killed."""
    out = {}
    for site in sites:
        fp = site[0]
        try:
            text = _mutant(sources[fp], site[1:])
            compile(text, fp, "exec")
        except (SyntaxError, ValueError, TypeError):
            out[site] = "compile-error"
            continue
        got = _run_with(os.path.join(root, fp), text, groups, root, timeout)
        out[site] = {"pass": "survived", "fail": "killed"}.get(got, got)
    return out


def _tally(rec, sites, outcomes):
    """Fill the counts, the score and the per-mutant records."""
    for site in sites:
        outcome = outcomes.get(site, "not run")
        rec["mutants"].append({"file": site[0], "line": site[1],
                               "col": site[2], "operator": site[3],
                               "outcome": outcome})
        key = outcome.replace("-", "_").replace(" ", "_")
        rec[key] = rec.get(key, 0) + 1
        if outcome == "survived":
            rec["survivors"].append({"file": site[0], "line": site[1],
                                     "operator": site[3]})
    rec["ran"] = sum(1 for m in rec["mutants"]
                     if m["outcome"] not in ("not run", "compile-error"))
    scored = rec["killed"] + rec["survived"]
    rec["score"] = round(rec["killed"] / scored, 3) if scored else None
    return rec


def _text(rec):
    """The report a person reads."""
    lines = ["mutation {}: report only. Mutants are written to a temporary "
             "copy; the working tree is not touched.".format(rec["id"]),
             "  traced tests ({}):".format(len(rec["tests"]))]
    lines += ["    " + t for t in rec["tests"]]
    for title, key in (("not runnable", "not_runnable"),
                       ("not mutated (skipped)", "skipped")):
        lines += ["  {}: {}:{} ({})".format(title, s["file"], s["line"],
                                            s["reason"]) for s in rec[key]]
    lines.append("  refused to score: {}. No mutant was run.".format(
        rec["guard"]) if rec["guard"] else
        "  guards: baseline passed, null mutant passed, canary killed")
    lines.append("  generated {generated}, ran {ran} (--max {max}), killed "
                 "{killed}, survived {survived}, timeout {timeout}, compile "
                 "error {compile_error}, not run {not_run}, skipped {sk}"
                 .format(sk=len(rec["skipped"]), **rec))
    if rec["score"] is not None:
        lines.append("  score: killed / (killed + survived) = {}/{} = {:.0%}"
                     .format(rec["killed"], rec["killed"] + rec["survived"],
                             rec["score"]))
    if rec["survivors"]:
        lines.append("  survivors (a traced test passed with this change):")
        lines += ["    {file}:{line}:{operator}".format(**s)
                  for s in rec["survivors"]]
    return "\n".join(lines)


def cmd_mutation(ws, rid, max_mutants=None, as_json=False):
    # implements: ARCH-MUTATION-080  # implements: REQ-MUTATION-1160
    """`ask --mutation ID [--max N] [--json]`. Report only: always 0."""
    rec = mutation_report(ws, rid, max_mutants)
    print(json.dumps(rec, indent=2) if as_json else _text(rec))
    return 0
