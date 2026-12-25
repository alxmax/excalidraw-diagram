"""What a branch changed that a person or an assistant should read before it
merges: confirmed requirements whose code changed, and new public functions no
requirement mentions. Both compare with a git ref and only report."""
import json
import os
import re

from .git import _commit, _git
from .locks import compute_member_hashes, memberlock_records
from .memberspans import _py_spans_text
from .revisions import _blob_texts
from .tags import _is_test_path

SINCE_MAX = 10


def _base(ref, code_root):
    """The commit where this branch left `ref`, or None."""
    target = _commit(code_root, ref)
    base = _git(["merge-base", target, "HEAD"], cwd=code_root) if target else None
    return base.strip() if base else None


def code_changed_since(ws, ref):  # implements: REQ-MEMBERDRIFT-1172
    """[(rid, [member keys])] for confirmed requirements whose code differs
    from the member baseline committed at `ref`, most changed first. None when
    that commit holds no baseline. A `sync` in between hides nothing: the
    comparison is with the commit, never with today's lock file."""
    base = _base(ref, ws.code_root)
    spec = "{}:./_memberlock.json".format(base)
    text = _blob_texts(ws.reqs_dir, [spec]).get(spec) if base else None
    try:
        before = memberlock_records(json.loads(text)) if text else {}
    except ValueError:
        before = {}
    if not before:
        return None
    now = compute_member_hashes(ws.code_root, ws.members)
    out = []
    for rid, old in before.items():
        if rid in ws.reqs and ws.reqs[rid]["meta"].get("status") == "confirmed":
            keys = sorted(k for k, sha in old.items()
                          if now.get(rid, {}).get(k) != sha)
            if keys:
                out.append((rid, keys))
    return sorted(out, key=lambda row: (-len(row[1]), row[0]))


def print_code_changed(ws, ref):  # implements: REQ-MEMBERDRIFT-1172
    """The review list under `gate --since`; silent when nothing changed."""
    rows = code_changed_since(ws, ref)
    if rows is None:
        print("\nNo member baseline at {}: cannot list the requirements whose "
              "code changed.".format(ref))
    if not rows:
        return
    print("\nRead again before merging: the code of {} confirmed requirement(s) "
          "changed since {}".format(len(rows), ref))
    for rid, keys in rows[:SINCE_MAX]:
        more = " and {} more".format(len(keys) - 3) if len(keys) > 3 else ""
        print("  {}  {}{}".format(rid, ", ".join(keys[:3]), more))
    if len(rows) > SINCE_MAX:
        print("  ... {} more".format(len(rows) - SINCE_MAX))
    print("  (code tagged by several requirements is not in this list)")


def _unmentioned(ws):  # implements: REQ-COVERAGE-1173
    """[(relfile, name)]: public top-level Python functions and classes that
    sit in a tagged file, hold no tag and are named in no requirement."""
    tags = {}
    for hits in ws.members.values():
        for _role, fp, ln in hits:
            tags.setdefault(fp, set()).add(ln)
    words = set()
    for r in ws.reqs.values():
        words.update(re.findall(r"\w+", r["body"]))
    out = []
    for fp in sorted(tags):
        path = os.path.join(ws.code_root, fp)
        if not fp.lower().endswith(".py") or _is_test_path(fp, path):
            continue
        for lead, _lo, hi, name in _spans(path):
            if (not name.startswith("_") and name not in words
                    and not any(lead <= ln <= hi for ln in tags[fp])):
                out.append((fp, name))
    return out


def _spans(path):
    try:
        with open(path, encoding="utf-8-sig", errors="ignore") as f:
            return _py_spans_text(f.read()) or []
    except OSError:
        return []


def print_new_functions(ws, ref=None):  # implements: REQ-COVERAGE-1173
    """The function half of the coverage report: the total, and with `ref` the
    ones added since it."""
    rows = _unmentioned(ws)
    if not rows:
        return
    print("\n{} public Python function(s) in tagged files are named in no "
          "requirement.{}".format(len(rows), "" if ref else
          " List the new ones: `gate --risk --untagged --since <ref>`"))
    if not ref:
        return
    base = _base(ref, ws.code_root)
    if not base:
        print("--since {!r}: comparison unavailable".format(ref))
        return
    specs = {fp: "{}:./{}".format(base, fp) for fp, _ in rows}
    texts = _blob_texts(ws.code_root, sorted(specs.values()))
    before = {}
    for fp, spec in specs.items():
        spans = _py_spans_text(texts.get(spec, "").lstrip("\ufeff"))
        before[fp] = None if spans is None else {s[3] for s in spans}
    new = [(fp, n) for fp, n in rows
           if before[fp] is not None and n not in before[fp]]
    print("New since {}: {}".format(ref, len(new)))
    for fp, name in new[:SINCE_MAX]:
        print("  {}#{}".format(fp, name))
    if len(new) > SINCE_MAX:
        print("  ... {} more".format(len(new) - SINCE_MAX))
