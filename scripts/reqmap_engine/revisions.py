"""`gate --show ID --history`: one requirement's contract revisions, read
from git (ADR-0098).

A revision is a change of `binding_hash` along the first-parent history of
the requirement's file: the Description clauses and the Cases. An edit to
the intent quote, the Context, another block in the same file or the
frontmatter is not one. Nothing here is stored: the history is git's, so
it cannot drift from it, and no lock, map or frontmatter field carries a
version a person would have to keep.

What git cannot answer is said, never guessed: a shallow clone, a file git
does not track, and the commit where an id first appears in a file that
already existed (a rename or a fold) each print a marker instead of a
shorter list that looks complete.
"""
import os
import re

from .git import _git
from .parse import parse_frontmatter, split_requirement_blocks
from .scan import _UTF16_BOMS
from .sections import _NORMATIVE_HEADING_RE, _body_lines, binding_hash

# One commit per record: \x1e opens it, \x1f separates the fields, \x1d
# ends the header before git's --name-only path. A commit body has
# newlines, so the format cannot be line-based.
_FORMAT = "--format=%x1e%h%x1f%ad%x1f%s%x1f%b%x1d"
_MERGE_RE = re.compile(r"^Merge (pull request|branch) ")
# A unit of the clause diff starts at a bullet, a bold group label or a case
# label; any other line continues the unit above it. A bullet's own "- " is
# dropped, so the diff's -/+ is the only marker.
_UNIT_START_RE = re.compile(r"^\s*(- |\*\*|(CASE|AC)-\d+|Scenario:)")


def contract_units(body):  # implements: REQ-REVISION-1157
    """The normative span as diffable units: one per clause bullet and one
    per case, continuation lines joined. Intent quotes are skipped, as the
    drift hash skips them."""
    units, grab = [], False
    for _is_heading, line in _body_lines(body):
        h = line.strip()
        if h.lower().startswith("## "):
            grab = bool(_NORMATIVE_HEADING_RE.match(h.lower()))
            continue
        if not grab or not h or h.startswith(">"):
            continue
        if _UNIT_START_RE.match(line) or not units:
            units.append(h[2:] if h.startswith("- ") else h)
        else:
            units[-1] += " " + h
    return units


def _commits(top, path):  # implements: REQ-REVISION-1157
    """[(sha, date, subject, path-at-that-commit)], oldest first. --reverse
    is not used: git applies it before --follow, which then sees one
    commit."""
    out = _git(["log", "--first-parent", "--follow", "--name-only",
                "--date=short", _FORMAT, "--", path], cwd=top, timeout=30)
    rows = []
    for rec in (out or "").split("\x1e")[1:]:
        head, _, names = rec.partition("\x1d")
        sha, date, subj, body = (head.split("\x1f") + [""] * 4)[:4]
        if _MERGE_RE.match(subj) and body.strip():
            subj = body.strip().splitlines()[0]   # the PR's own title
        paths = [n.strip() for n in names.splitlines() if n.strip()]
        if paths:
            rows.append((sha, date, subj, paths[0]))
    rows.reverse()
    return rows


def _blocks(text):
    """{id: (meta, body)} for every block of one file's text."""
    out = {}
    for blk in split_requirement_blocks(text or ""):
        meta, body = parse_frontmatter(blk)[:2]
        if meta.get("id"):
            out[meta["id"]] = (meta, body)
    return out


def _deleted_beside(top, sha, at):  # implements: REQ-REVISION-1158
    """Requirement files deleted next to `at` in the commit that created it.
    A file born while its neighbours died is a fold or a rename git did not
    pair, and the history before it is in those files: name them, ones with
    the same trailing number first, rather than call the creation r1 of a
    whole story."""
    folder = at.rsplit("/", 1)[0] if "/" in at else "."
    out = _git(["diff", "--name-status", "--no-renames", sha + "^", sha,
                "--", folder], cwd=top) or ""
    gone = [os.path.splitext(ln.split("	")[-1].rsplit("/", 1)[-1])[0]
            for ln in out.splitlines() if ln.startswith("D	")]
    num = re.search(r"\d+$", os.path.splitext(at.rsplit("/", 1)[-1])[0])
    same = [g for g in gone if num and g.endswith("-" + num.group())]
    return same + sorted(set(gone) - set(same))


def _unavailable(reason):
    return {"available": False, "reason": reason, "revisions": [],
            "commits": 0, "trail_end": None, "uncommitted": False}


def _blob_texts(top, specs):  # implements: REQ-REVISION-1159
    """{"sha:path": text} for every spec, from one `git cat-file --batch`
    process: a `git show` per commit cost ~50 ms each on Windows, a minute
    for this corpus. A spec git cannot read, or a git that cannot run, is
    left out, so its commit reads as a file without the id."""
    if not specs:
        return {}
    out = _git(["cat-file", "--batch"], cwd=top, timeout=120,
               stdin="\n".join(specs) + "\n")
    if out is None:
        return {}
    texts, pos = {}, 0
    for spec in specs:
        end = out.find(b"\n", pos)
        if end < 0:
            break
        line = out[pos:end]
        pos = end + 1
        if line.endswith(b" missing"):   # "<spec> missing"; a spec may hold spaces
            continue
        size = int(line.split()[-1])
        raw = out[pos:pos + size]     # UTF-16 as the scan reads it
        wide = raw[:2] in _UTF16_BOMS
        texts[spec] = raw.decode("utf-16" if wide else "utf-8", "replace")
        pos += size + 1
    return texts


def _file_trail(path):  # implements: REQ-REVISION-1157
    """(top, commits) for one requirement file, or (None, reason)."""
    # realpath: an 8.3 short name (RUNNER~1, REQ-X-~1.MD) is not the name
    # git keeps, and `git log -- <short>` finds no commit.
    path = os.path.realpath(path)
    folder = os.path.dirname(path)
    top = (_git(["rev-parse", "--show-toplevel"], cwd=folder) or "").strip()
    if not top:
        return None, "not a git work tree"
    shallow = (_git(["rev-parse", "--is-shallow-repository"], cwd=top) or "")
    if shallow.strip() == "true":
        return None, "shallow clone"
    # git's own prefix, not os.path.relpath against --show-toplevel, which
    # can name the same directory another way (a drive's case, a junction).
    prefix = (_git(["rev-parse", "--show-prefix"], cwd=folder) or "").strip()
    commits = _commits(top, prefix + os.path.basename(path))
    if not commits:
        return None, "the file has no committed history"
    return top, commits


def requirement_history(path, rid, current_body=None):
    # implements: ARCH-SHOW-015  # implements: REQ-REVISION-1157
    # implements: REQ-REVISION-1158
    """The contract revisions of `rid`, oldest first, each with the units
    it added and removed against the revision before it."""
    top, commits = _file_trail(path)
    if top is None:
        return _unavailable(commits)
    texts = _blob_texts(top, [c[0] + ":" + c[3] for c in commits])
    return _history_in(top, commits, texts, rid, current_body)


def corpus_history(reqs):  # implements: REQ-REVISION-1159
    """{id: history} for every requirement, one `git log` per file and one
    blob reader for the whole corpus. What `sync --history` puts in
    `_map.html`."""
    by_path = {}
    for rid, r in sorted(reqs.items()):
        by_path.setdefault(r["path"], []).append(rid)
    trails = {p: _file_trail(p) for p in by_path}
    specs = {}
    for top, commits in trails.values():
        if top:
            specs.setdefault(top, set()).update(
                c[0] + ":" + c[3] for c in commits)
    texts = {}
    for top, wanted in specs.items():
        texts.update(_blob_texts(top, sorted(wanted)))
    out = {}
    for p, rids in by_path.items():
        top, commits = trails[p]
        for rid in rids:
            out[rid] = (_unavailable(commits) if top is None else _history_in(
                top, commits, texts, rid, reqs[rid]["body"]))
    return out


def _history_in(top, commits, texts, rid, current_body):
    # implements: REQ-REVISION-1157  # implements: REQ-REVISION-1158
    revs, found, first, gone = [], 0, None, []
    prev_ids = None
    for sha, date, subj, at in commits:
        blocks = _blocks(texts.get(sha + ":" + at))
        if rid not in blocks:
            prev_ids = set(blocks)
            continue
        found += 1
        if first is None:
            first = sha
            gone = sorted((prev_ids or set()) - set(blocks))
        meta, body = blocks[rid]
        h = binding_hash(body)
        if revs and revs[-1]["hash"] == h:
            continue
        units = contract_units(body)
        before = revs[-1]["_units"] if revs else []
        revs.append({"rev": len(revs) + 1, "commit": sha, "date": date,
                     "subject": subj, "status": meta.get("status"),
                     "hash": h, "_units": units,
                     "added": [u for u in units if u not in before],
                     "removed": [u for u in before if u not in units]})
    trail_end = None
    if first is not None and first != commits[0][0]:
        trail_end = {"commit": first, "file_created": False,
                     "gone_in_same_commit": gone}
    elif first is not None:
        gone = _deleted_beside(top, first, commits[0][3])
        if gone:
            trail_end = {"commit": first, "file_created": True,
                         "gone_in_same_commit": gone}
    for r in revs:
        r.pop("_units")
    uncommitted = bool(revs and current_body is not None
                       and binding_hash(current_body) != revs[-1]["hash"])
    return {"available": True, "reason": None, "revisions": revs,
            "commits": found, "trail_end": trail_end,
            "uncommitted": uncommitted}


def print_history(hist, rid):  # implements: REQ-REVISION-1158
    """Newest revision first, each with what it changed."""
    if not hist["available"]:
        print("\nHistory: unavailable ({})".format(hist["reason"]))
        return
    revs = hist["revisions"]
    if not revs:
        print("\nHistory: no committed revision yet")
        return
    print("\nHistory ({} contract revision{} over {} commit{}):".format(
        len(revs), "" if len(revs) == 1 else "s",
        hist["commits"], "" if hist["commits"] == 1 else "s"))
    if hist["uncommitted"]:
        print("  working tree: the contract differs from r{} (uncommitted)"
              .format(len(revs)))
    for r in reversed(revs):
        print("  r{:<3} {}  {}  {}  [{}]".format(
            r["rev"], r["date"], r["commit"], r["subject"][:60], r["status"]))
        for u in r["removed"]:
            print("        - " + u)
        if r["rev"] > 1:
            for u in r["added"]:
                print("        + " + u)
    end = hist["trail_end"]
    if end:
        line = "  trail ends at {}: {}".format(end["commit"], (
            "the file was created here" if end["file_created"]
            else rid + " is not in this file before it"))
        if end["gone_in_same_commit"]:
            line += "; deleted in the same commit: " + ", ".join(
                end["gone_in_same_commit"][:6])
            if len(end["gone_in_same_commit"]) > 6:
                line += ", +{} more".format(len(end["gone_in_same_commit"]) - 6)
        print(line)



def cmd_history(ws, cap_id, levels=None, as_json=False):
    # implements: REQ-REVISION-1158
    """`gate --show ID --history`: the dossier, then its history. An
    unknown id is `cmd_show`'s answer, exit 1. The history never changes
    the exit code: git that cannot answer is a marker, not a failure."""
    import json
    from .show import _print_show, cmd_show, show_record
    rec = show_record(ws, cap_id, levels)
    if rec is None:
        return cmd_show(ws, cap_id, levels, as_json=as_json)
    rec["history"] = requirement_history(rec["path"], cap_id, rec["body"])
    if as_json:
        print(json.dumps(rec, indent=2, ensure_ascii=False, default=str))
    else:
        _print_show(rec)
        print_history(rec["history"], cap_id)
    return 0
