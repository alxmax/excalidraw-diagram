"""_map.json: the JSON registry graph and `--since` file keys."""
import json, os
from datetime import datetime

from . import MAP_ENGINE_VERSION, config as cfg
from .git import _git
from .registry import commands_manifest


def _path_key(path):  # implements: ARCH-CHECK-006
    """Comparison key for a filesystem path: fully resolved, then case-folded.

    `abspath` is not enough where a git-derived path meets a caller-derived
    one. It normalizes separators and (with normcase) case, but leaves an
    8.3 SHORT component alone: `C:/Users/RUNNER~1/...` from the caller and
    `C:/Users/runneradmin/...` from `git rev-parse --show-toplevel` (always
    long form) are the same directory and compare unequal. In `--since` that
    made every member fall out of the changed-set, so the gate reported a
    clean tree with a dangling tag still in it - a gate failing OPEN,
    silently, on Windows only. Found by the CI portability matrix on its
    first run (ARCH-PYFLOOR-040).

    realpath resolves the short form, and symlinks with it - a repo reached
    through a symlinked path hit the same mismatch on POSIX. Both sides of
    every comparison go through this one function, so resolution can never
    apply to just one of them.
    """
    return os.path.normcase(os.path.realpath(path))


def _since_changed_files(ref, code_root, previous=None, reqs_dir=None):
    # implements: REQ-CHECK-828
    """Paths on both sides of the diff. Scan the old blobs in batches
    to keep a removed file's requirements in scope even after its last
    tag disappears. None asks the caller for a genuine full scan."""
    import fnmatch
    from .watch import _commit
    from .scan import load_ignore
    from .revisions import _blob_texts
    from .tags import _is_code_file, _scan_file_tags
    target = _commit(code_root, ref)
    base = _git(["merge-base", target, "HEAD"], cwd=code_root) if target else None
    if not base:
        return None
    base = base.strip()
    diff = _git(["diff", "--relative", "--no-renames", "--name-status", "-z",
                 base, "HEAD", "--", "."], cwd=code_root)
    if diff is None:
        return None
    fields = diff.split("\0")
    if len(fields) % 2 != 1 or fields[-1]:
        return None
    ignore = load_ignore(code_root, reqs_dir)
    excluded = _path_key(reqs_dir) + os.sep if reqs_dir else None
    paths, old = set(), {}
    for status, rel in zip(fields[::2], fields[1::2]):
        path = _path_key(os.path.join(code_root, rel))
        paths.add(path)
        if previous is None or status == "A" or not _is_code_file(os.path.basename(rel)):
            continue
        if excluded and path.startswith(excluded):
            continue
        if set(rel.split("/")[:-1]).intersection((".git", "node_modules", "__pycache__")):
            continue
        if any(fnmatch.fnmatch(rel, pattern) for pattern in ignore):
            continue
        if "\n" in rel or "\r" in rel:
            return None
        old[base + ":./" + rel] = rel
    # Bound batch size on large changes without narrowing the review.
    specs = list(old)
    for start in range(0, len(specs), 64):
        batch = specs[start:start + 64]
        blobs = _blob_texts(code_root, batch)
        if len(blobs) != len(batch):
            return None
        for spec in batch:
            rel = old[spec]
            hits = _scan_file_tags(rel, blobs[spec].splitlines(True), rel)
            previous.update(rid for _, rid, _ in hits)
    return paths


def _utf8_safe(text):  # implements: ARCH-MAP-007  # implements: REQ-MAP-870
    """Text with any lone surrogate replaced by U+FFFD, so the write cannot
    fail.

    A lone surrogate has no UTF-8 encoding, so
    `open(..., encoding="utf-8").write()` raises UnicodeEncodeError and
    takes the whole `map` run down - and with it the gate's map-freshness
    check. It is not a theoretical input: os.walk hands back a filename
    whose bytes are not valid UTF-8 surrogate-escaped, and member paths go
    straight into the map. Losing one character beats losing the command.

    The fast path is a C-level encode that touches nothing; the
    per-character walk runs only for a string that genuinely cannot be
    encoded.
    """
    try:
        text.encode("utf-8")
        return text
    except UnicodeEncodeError:
        return "".join(
            "\uFFFD" if 0xD800 <= ord(c) <= 0xDFFF else c for c in text)


def _build_json_text(data, compact=None, stamped=False):
    # implements: ARCH-MAP-007  # implements: REQ-MAP-870
    """The registry graph as a JSON string:
    {engine_version, repo, nodes, edges, upstream_edges, todos, roadmap,
    commands [, design][, health]}. `stamped` adds what says which build this
    is, for `_map.html` only: in the committed `_map.json` a clock and a branch
    name would rewrite a line on every run.
    json.dumps neutralizes any hostile id/title/body by construction —
    there is no markup context to break out of — so no extra escaping is
    needed."""
    payload = {"engine_version": MAP_ENGINE_VERSION, "repo": data.get("repo"),
               "nodes": data["nodes"], "edges": data["edges"],
               # `satisfies:` edges — the specification hierarchy. Computed
               # since ARCH-TRACE-020 and, until now, discarded here: the
               # graph carried the dependency axis and dropped the level
               # axis on the floor.
               "upstream_edges": data.get("upstream_edges", []),
               "todos": data.get("todos", []),
               # ROADMAP.md's horizon items, beside TODO.md's versioned ones.
               # implements: REQ-ROADMAP-998
               "roadmap": data.get("roadmap", []),
               # one row per calendar month of shipped releases
               # implements: REQ-HISTORY-1003
               "history": data.get("history", []),
               # the CLI, as data: the viewer documents the verbs it was
               # generated by
               "commands": commands_manifest()}
    if data.get("design"):                      # implements: REQ-DESIGN-954
        payload["design"] = data["design"]
    if data.get("health"):                      # implements: REQ-HEALTH-968
        payload["health"] = data["health"]
    if data.get("planning"):
        payload["planning"] = data["planning"]
    if data.get("trace"):                       # implements: REQ-MAP-1144
        payload["trace"] = data["trace"]
    if data.get("audit"):                       # implements: REQ-AUDITRUN-1108
        payload["audit"] = data["audit"]
    if data.get("bugs"):                        # implements: REQ-BUGS-1117
        payload["bugs"] = data["bugs"]
    for key in ("bugs_fixed", "bug_format"):    # implements: REQ-BUGS-1129
        if data.get(key):
            payload[key] = data[key]
    # implements: ARCH-MAPSTAMP-079 - the language it opens in and the build it is
    if cfg.MAP_LANGUAGE != "en":                # implements: REQ-MAPSTAMP-1125
        payload["language"] = cfg.MAP_LANGUAGE
    if stamped:                                 # implements: REQ-MAPSTAMP-1124
        payload["generated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        if data.get("branch"):
            payload["branch"] = data["branch"]
        if data.get("forge"):                   # implements: REQ-BUGS-1129
            payload["forge"] = data["forge"]
        if data.get("revisions"):               # implements: REQ-REVISION-1159
            payload["revisions"] = data["revisions"]
    compact =cfg.MAP_PROFILE == "compact" if compact is None else compact
    return _utf8_safe(json.dumps(
        payload, indent=None if compact else 2, ensure_ascii=False,
        separators=(",", ":") if compact else None))


def render_json(data, reqs_dir):
    # implements: ARCH-MAP-007  # implements: REQ-MAP-870
    """Write `_map.json`, the registry graph the viewer and any external
    front-end read."""
    out = os.path.join(reqs_dir, "_map.json")
    os.makedirs(reqs_dir, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(_build_json_text(data))
    return out
