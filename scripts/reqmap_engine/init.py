"""`init`: scaffold, seed .reqmapignore, wipe."""
import json
import os
import re
import sys

from . import ENGINE_DIR
from .draft import cmd_extract
from .mapdata import _roadmap_signals
from .gate import cmd_check
from .git import _git
from .mapcmd import cmd_map
from .mcpconfig import seed_mcp_files
from .versions import version_files
from .parse import load_requirements
from .scan import _walk_code, scan_members
from .site import _site_default_target, _site_pages_bootstrap, cmd_site
from .tags import PROSE_EXTS, TAG_LIST_RE, _BACKTICK_RE, _findall_tags, _visible_lines
from .workspace import Workspace


_OPENERS = r"(<!--|/\*|#+|/{2,}|--|;)"
_OPEN = re.compile(_OPENERS + r"[ \t]*$")
_JOIN = re.compile(r"(\s*@\w+)?[\s,;]*")     # what may sit between two tags


def _strip_line_tag(line, visible=None):  # implements: REQ-INIT-1161
    """Use scanner offsets. A block comment can have code on either side.
    Keep the delimiters around other comment text and never cut a suffix."""
    raw = line.rstrip("\r\n")
    visible = raw if visible is None else visible
    if len(raw) != len(visible):
        return line
    result = raw
    tail = raw
    spans = []
    for hit in TAG_LIST_RE.finditer(visible):
        if spans and _JOIN.fullmatch(raw, spans[-1][1], hit.start()):
            spans[-1][1] = hit.end()
        else:
            spans.append([hit.start(), hit.end()])
    for first, end in reversed(spans):
        opening = _OPEN.search(raw, 0, first)
        # No opener anywhere before it: an inner line of a block comment.
        if not opening and re.search(_OPENERS, raw[:first]):
            continue
        start = opening.start() if opening else first
        closer = opening and {"<!--": "-->", "/*": "*/"}.get(opening.group(1))
        tail = result[end:]
        if closer and tail.lstrip().startswith(closer):
            tail = tail.lstrip()[len(closer):]
            # A C comment can be the only separator between two tokens.
            if (closer == "*/" and tail and start and not raw[start - 1].isspace()
                    and not tail[0].isspace()):
                tail = " " + tail
        elif closer or tail.strip():
            start = first  # retain prose or an open multiline comment
        result = result[:start] + tail
    if result == raw:
        return line
    if not tail:
        result = result.rstrip()
    return result + line[len(raw):]


def _wipe(reqs_dir, code_root, dry_run=False):
    # implements: REQ-INIT-1161
    """Hard-reset: delete non-generated requirement files (names not starting
    with `_`) and strip membership tags from every scanned source file so that
    `cmd_extract` can re-draft from a clean slate. With `dry_run`, list what
    it would delete and strip and write nothing. Returns how many paths it
    could not read or change, each named on its own line."""
    deleted, changed, failed = [], [], []
    if os.path.isdir(reqs_dir):
        for fn in sorted(os.listdir(reqs_dir)):
            if fn.endswith(".md") and not fn.startswith("_"):
                path = os.path.join(reqs_dir, fn)
                try:
                    if not dry_run:
                        os.remove(path)
                    deleted.append(path)
                except OSError as e:
                    failed.append((path, e))
    for fp, rel in _walk_code(code_root, reqs_dir):
        try:
            # surrogateescape (read AND write) round-trips any non-UTF-8
            # bytes verbatim, so stripping a tag never silently corrupts
            # e.g. a Latin-1 comment elsewhere in the file (errors="ignore"
            # dropped them).
            # newline="" on both ends: read/write the file's own line
            # endings verbatim so stripping ONE tag comment never silently
            # normalizes the WHOLE file to the host platform's os.linesep
            # (e.g. flips an LF-committed shell hook to CRLF on Windows,
            # which breaks /bin/sh on the CR).
            with open(fp, encoding="utf-8", errors="surrogateescape",
                      newline="") as f:
                lines = f.readlines()
            visible = dict(_visible_lines(fp, lines))
            prose = os.path.splitext(fp)[1].lower() in PROSE_EXTS
            new_lines = []
            for i, line in enumerate(lines, 1):
                seen = visible.get(i, "")
                if prose:
                    seen = _BACKTICK_RE.sub(lambda m: " " * len(m.group()), seen)
                stripped = _strip_line_tag(line, seen)
                # implements: REQ-INITTAG-1008
                if stripped == line or stripped.strip():
                    new_lines.append(stripped)
            if new_lines != lines:
                if not dry_run:
                    with open(fp, "w", encoding="utf-8",
                              errors="surrogateescape", newline="") as f:
                        f.writelines(new_lines)
                changed.append(rel)
        except OSError as e:
            failed.append((fp, e))
    _wipe_report(code_root, dry_run, deleted, changed, failed)
    return len(failed)


def _wipe_report(code_root, dry_run, deleted, changed, failed):
    # implements: REQ-INIT-1161
    """What `_wipe` did, or with `dry_run` would do: every path, then a count."""
    def rel(p):
        return os.path.relpath(p, code_root).replace(os.sep, "/")
    if dry_run:
        print("wipe --dry-run: nothing is written.")
        for p in deleted:
            print("  would delete " + rel(p))
        for r in changed:
            print("  would strip tags from " + r)
    for path, err in failed:
        print("wipe: could not change {}: {}".format(rel(path), err))
    done = ("would delete", "would strip") if dry_run else ("deleted", "stripped")
    print("wipe{}: {} {} requirement file(s), {} tags from {} source file(s)"
          "{}.".format(" --dry-run" if dry_run else "", done[0], len(deleted),
                       done[1], len(changed),
                       ", {} failed".format(len(failed)) if failed else ""))



ROADMAP_SEED = """# Roadmap

The product plan. Not a log: versions live in CHANGELOG.md and in the git tag.

Format: `- [ ] text | req: ID` under Now or Next. A `Later` item needs \
`unpark:` —
a condition that would bring it back, because parked with no way back is parked
forever, and `gate --audit` says so.

Lines indented under an item are its note. They are carried into the map and \
shown
when its bar is selected in the Plan, so this is where the reasoning goes.

Reserved headings: Now, Next, Later, Not now. Items under any other `## ` \
heading
are skipped.

## Now

## Next

## Later

## Not now
"""


def _planning_seed():
    # implements: ARCH-INIT-012  # implements: REQ-PLANHORIZON-1010
    """Content for a freshly-seeded `_planning.json`.

    Deliberately carries NO `until`: the horizon is a live rule
    (`default_horizon`), so a calendar written today still reaches three
    months out a year from now. A date frozen here would be a plan that
    quietly stops — the failure this file already had once, when it
    planned a version that had shipped.

    The lanes are a starting vocabulary, not a schema: rename them
    freely, the chart reads whatever is here."""
    return json.dumps({
        "_comment": [
            "Bars drawn on the Plan chart. `lanes` are yours to rename.",
            "Name a milestone in full, vX.Y.Z (like v1.4.0), the form tags "
            "and CHANGELOG use.",
            "While nothing here has a date, the calendar runs to the end "
            "of this year,",
            "or three months out, whichever is later - the engine "
            "computes it. Once bars",
            "or dues exist it ends at the last of them; add `until` to "
            "`cadence` to pin it.",
        ],
        "lanes": ["Feature", "Fix", "Release"],
        "cadence": {"every": "week", "on": "friday", "lane": "Release"},
        "milestones": {},
        "bars": [],
    }, ensure_ascii=False, indent=2) + "\n"


def _reqmapignore_seed(code_root, reqs_dir):
    # implements: ARCH-INIT-012  # implements: REQ-INIT-860
    """Content for a freshly-seeded `.reqmapignore`. Normally ignores the
    vendored engine at `scripts/reqmap.py` — its `implements:` self-tags
    would otherwise read as dangling refs in a consumer repo. EXCEPTION —
    a self-hosting repo: when that file carries membership tags that
    resolve to requirements already present, the engine IS the managed
    code and must stay scanned, so the line is omitted (a comment
    explains why) to avoid orphaning those requirements."""
    header = ("# Paths reqmap should not scan (one fnmatch glob per "
              "line, # comments ok).\n"
              "# The bundled single-file viewer is a generated "
              "artifact, never a member.\n"
              "scripts/_map_viewer.html\n"
              "# Isolated agent worktrees. Each holds a FULL second "
              "copy of this repo, so a\n"
              "# local scan counts every member twice and reads the "
              "copies' tags as dangling\n"
              "# refs — errors that do not exist in the code, in "
              "files CI never checks out.\n"
              "# Both spellings: Claude Code creates "
              "`.claude/worktrees/`, older\n"
              "# parallel-session tooling `.worktrees/`.\n"
              ".worktrees/**\n"
              ".claude/worktrees/**\n"
              "# The plan, not a capability. `_read_roadmap` opens "
              "it by name, so the\n"
              "# scanner never needs to: left scanned, the extractor "
              "reads it as untagged\n"
              "# prose and drafts a requirement whose subject is the "
              "plan file itself.\n"
              "ROADMAP.md\n"
              "# The release history and the release workflow `init` "
              "seeds: read by name,\n"
              "# or run by CI, and neither is a capability to draft.\n"
              "CHANGELOG.md\n"
              ".github/workflows/reqmap-release.yml\n")
    engine = os.path.join(code_root, "scripts", "reqmap.py")
    req_ids = set(load_requirements(reqs_dir))
    if req_ids and os.path.isfile(engine):
        try:
            with open(engine, encoding="utf-8") as f:
                # expand comma-lists like scan_members
                tagged = {cap for (_role, cap) in _findall_tags(f.read())}
        except OSError:
            tagged = set()
        # self-hosting: the engine's tags point at local reqs
        if tagged & req_ids:
            return (header +
                    "# scripts/reqmap.py is intentionally NOT ignored: "
                    "this repo hosts its own\n"
                    "# requirements there (its membership tags resolve "
                    "to local requirements), so\n"
                    "# the engine must stay scanned. Add other "
                    "vendored/generated paths below.\n")
    return (header +
            "# The engine carries its own `implements:` self-tags; "
            "ignore it so the\n"
            "# gate does not flag them as dangling refs.\n"
            "scripts/reqmap.py\n"
            "scripts/reqmap_engine/**\n")


def _ignore_generated_map(code_root, reqs_dir):
    # implements: ARCH-INIT-012  # implements: REQ-INIT-860
    # implements: REQ-MAPUNTRACKED-1175
    """Add the map files to `.gitignore`, once. Every `sync` rebuilds them
    (ADR-0034, ADR-0111), so a committed copy only rewrites itself and
    conflicts on every parallel branch. A file git already tracks is left
    out: that repository chose to commit it. Appends; never rewrites a
    line already there. Returns the entries it added."""
    entries = [os.path.relpath(os.path.join(reqs_dir, name),
                               code_root).replace(os.sep, "/")
               for name in ("_map.html", "_map.json", "_map.md")
               if _git(["ls-files", "--error-unmatch", "--", name],
                       cwd=reqs_dir) is None]
    if not entries:
        return []
    path = os.path.join(code_root, ".gitignore")
    text = ""
    if os.path.exists(path):
        with open(path, encoding="utf-8", errors="surrogateescape") as f:
            text = f.read()
    if "\0" in text or text.startswith(("\udcff\udcfe", "\udcfe\udcff")):
        print("note: .gitignore is UTF-16, left as it is - add "
              + ", ".join(entries))
        return []
    there = {ln.strip().lstrip("/") for ln in text.splitlines()}
    entries = [entry for entry in entries if entry not in there]
    if not entries:
        return []
    with open(path, "a", encoding="utf-8") as f:
        f.write(("\n" if text and not text.endswith("\n") else "")
                + "# Rebuilt by every reqmap sync; never committed.\n"
                + "\n".join(entries) + "\n")
    return entries


def _seed_plan_files(code_root, reqs_dir, created):
    # implements: ARCH-INIT-012  # implements: REQ-PLANHORIZON-1010
    """Seed the plan and what a release needs, appending each file made
    to `created`. Returns the notes the release seeding raised.

    A plan file a repo does not have is a plan nobody writes, and a
    release needs a CHANGELOG to write into and, on GitHub, the
    workflow that tags it (ARCH-RELEASE-072). Every file is seeded
    once and never clobbered, so `init` stays idempotent."""
    roadmap = os.path.join(code_root, "ROADMAP.md")
    if not os.path.exists(roadmap):
        with open(roadmap, "w", encoding="utf-8") as f:
            f.write(ROADMAP_SEED)
        created.append("ROADMAP.md")
    planning = os.path.join(reqs_dir, "_planning.json")
    if not os.path.exists(planning):
        with open(planning, "w", encoding="utf-8") as f:
            f.write(_planning_seed())
        created.append(
            os.path.relpath(planning, code_root).replace(os.sep, "/"))
    from .release import seed_release_files  # only here (ADR-0057)
    seeded, notes = seed_release_files(code_root, reqs_dir)
    created.extend(seeded)
    # implements: REQ-MCPSEED-1029
    seeded, mcp_notes = seed_mcp_files(code_root, reqs_dir)
    created.extend(seeded)
    return notes + mcp_notes


def _print_release_setup(reqs_dir, code_root, notes):
    # implements: ARCH-INIT-012  # implements: REQ-VERSIONFILES-1014
    """Say where this repo's version is read from, so a release is
    never set up blind."""
    found = version_files(reqs_dir, code_root)
    if found:
        print("version: read from " + ", ".join(
            "{} ({})".format(p, v) for p, v in found))
    else:
        print("version: no version file found - releases follow git "
              "tags only. Name the "
              "file in _config.json as VERSION_FILES if it lives elsewhere.")
    for note in notes:
        print("note: " + note)
    # implements: REQ-ROADMAP-983
    # Said once, here: a TODO.md with no version heading gives the
    # roadmap chart nothing, and silence there reads the same as
    # "all is well".
    roadmap = _roadmap_signals(code_root)
    if (roadmap and not roadmap["newest_milestone"]
            and roadmap["unversioned_headings"]):
        print("roadmap: TODO.md has {} heading(s) and none starts with "
              "a version (`## vX.Y`), "
              "so the roadmap chart stays empty".format(
                  len(roadmap["unversioned_headings"])))


def _init_site(ws, code_root):
    # implements: ARCH-SITE-026  # implements: REQ-SITE-924
    """Best-effort project site: the Pages signal plus the nav and stats
    regions of docs/architecture.html, scaffolding the page when absent. A
    failure here must never break the bootstrap."""
    target = _site_default_target(code_root)
    if not target:
        print("note: no docs/ folder, so no project site was written.")
        return
    try:
        _site_pages_bootstrap(os.path.dirname(target))
        cmd_site(ws, code_root, attach=target, regions=["nav", "stats"])
    except Exception as e:   # decorative: a failure must not break init
        print("note: site step skipped ({}).".format(e))


# What a person pastes into the file their assistant reads. `<ID>` keeps each
# line from reading as a tag wherever it is pasted.
ASSISTANT_BLOCK = (
    "Before you finish, run `python {e} gate --full` and fix every error.",
    "Before changing a requirement's code, read it: `python {e} gate --show <ID>`.",
    "Tag code with an `implements: <ID>` comment, and its test with `tested-by: <ID>`.",
    "Never set `status: confirmed`: a person confirms a requirement.",
)


def _print_assistant_block(code_root):
    # implements: ARCH-INIT-012  # implements: REQ-INIT-1132
    """The instructions for an assistant that does not load the skill, such
    as Copilot's chat: printed, never written, since that file is the
    repository's own (ADR-0084). The engine path is the one this repository
    runs; one outside it is named bare, as it cannot be committed."""
    try:
        rel = os.path.relpath(os.path.join(ENGINE_DIR, "reqmap.py"), code_root)
    except ValueError:          # Windows: another drive has no relative form
        rel = ".."
    engine = "reqmap.py" if rel.startswith("..") else rel.replace(os.sep, "/")
    print("\nFor Copilot or another assistant, paste into "
          ".github/copilot-instructions.md or AGENTS.md:")
    for line in ASSISTANT_BLOCK:
        print("  - " + line.format(e=engine))


def _wipe_flags(wipe, dry_run, apply_it):
    # implements: REQ-INIT-1161
    """None when the wipe flags agree, else exit 2 after saying why."""
    if (dry_run or apply_it) and not wipe:
        print("usage: reqmap init --wipe [--dry-run | --apply] "
              "(--dry-run and --apply act on a wipe and need --wipe)")
        return 2
    if dry_run and apply_it:
        print("usage: reqmap init --wipe [--dry-run | --apply] (one of the two)")
        return 2
    return None


def cmd_init(reqs_dir, code_root, wipe=False, no_site=False, minimal=False,
             dry_run=False, apply_it=False):
    # implements: ARCH-INIT-012  # implements: REQ-INIT-861
    """First-use bootstrap for a fresh repo: create requirements/, seed
    a minimal .reqmapignore (idempotent — never clobbers an existing
    one), draft requirements from existing code, build the lock + map,
    then print guided next steps. Pass wipe=True with apply_it
    (--wipe --apply) for a hard reset: all non-generated requirement
    files are deleted and membership tags stripped from source before
    re-extracting. A wipe without apply_it lists what it would change
    and stops before writing anything, scaffolding included; it exits 1
    unless dry_run asked for the preview."""
    bad_flags = _wipe_flags(wipe, dry_run, apply_it)
    if bad_flags is not None:
        return bad_flags
    if wipe and not apply_it:  # implements: REQ-INIT-1161
        if not os.path.exists(os.path.join(code_root, ".reqmapignore")):
            print("note: no .reqmapignore yet. A real run seeds one before "
                  "wiping, so it may strip fewer files than listed here.")
        failed = _wipe(reqs_dir, code_root, dry_run=True)
        if not dry_run:
            print("wipe: preview only, nothing was deleted. Pass `--apply` "
                  "to delete.", file=sys.stderr)
        return 0 if dry_run and not failed else 1
    created = []
    if not os.path.isdir(reqs_dir):
        os.makedirs(reqs_dir, exist_ok=True)
        created.append(
            os.path.relpath(reqs_dir, code_root).replace(os.sep, "/")
            + "/")
    # Seed the ignore file BEFORE a wipe reads it: on a fresh consumer
    # the wipe otherwise ran with no patterns and stripped the
    # vendored engine's own tags.
    ignore = os.path.join(code_root, ".reqmapignore")
    if not os.path.exists(ignore):
        with open(ignore, "w", encoding="utf-8") as f:
            f.write(_reqmapignore_seed(code_root, reqs_dir))
        created.append(".reqmapignore")
    if _ignore_generated_map(code_root, reqs_dir):
        created.append(".gitignore entries for the map")
    release_notes = ([] if minimal else
                     _seed_plan_files(code_root, reqs_dir, created))
    if wipe and _wipe(reqs_dir, code_root):  # implements: REQ-INIT-1161
        print("wipe: stopped before re-extracting, so no draft is written "
              "over a half-wiped corpus. Fix the paths above and run "
              "`init --wipe --apply` again.")
        return 1
    print("Bootstrapping draft requirements from existing code...\n")
    cmd_extract(Workspace(load_requirements(reqs_dir),
                          scan_members(code_root, reqs_dir),
                          reqs_dir, code_root))
    # extract wrote new files -> reload before locking + mapping
    ws = Workspace(load_requirements(reqs_dir),
                   scan_members(code_root, reqs_dir), reqs_dir, code_root)
    reqs = ws.reqs
    cmd_check(ws, update_lock=True)
    cmd_map(ws, code_root)
    if not (no_site or minimal):
        _init_site(ws, code_root)
    print("\n" + "=" * 60)
    if not reqs:   # nothing to extract — don't masquerade as "all clean"
        print("reqmap initialized, but no requirements were extracted")
        print("(no supported source files found, or all are ignored "
              "by .reqmapignore).")
        if created:
            print("created: " + ", ".join(created))
        print("\nNext: write your first requirement as "
              "requirements/AREA-NAME-NNN.md.")
        return 0
    print("reqmap initialized — {} requirement(s) tracked.".format(len(reqs)))
    if created:
        print("created: " + ", ".join(created))
    if not minimal:
        _print_release_setup(reqs_dir, code_root, release_notes)
    print("\nNext: run `reqmap.py gate --risk` — it shows what to do, "
          "most important first.")
    print("Then wire the gate: add `python scripts/reqmap.py gate` to "
          "your pre-commit hook.")
    _print_assistant_block(code_root)
    # `init` drafts the three rungs only for code it EXTRACTED, and it
    # extracts only untagged files (ARCH-EXTRACT-008). On a repo that
    # already carries membership tags it therefore proposes nothing
    # and says so — which reads as "nothing to do" when the truth is
    # "this run could not reach your existing requirements".
    # `clarify --levels` is the path that can (ADR-0031); naming it
    # here is the difference between a gap a reader can close and one
    # they never learn about.
    _unlevelled = sum(1 for r in reqs.values() if not r["meta"].get("level"))
    if _unlevelled:
        print("\nNote: {} of {} requirement(s) declare no `level:`. "
              "`init` proposes rungs "
              "only for code it extracted, and it skips files that "
              "already carry a tag, so "
              "it cannot reach those.".format(_unlevelled, len(reqs)))
        print("Run `reqmap.py clarify --levels` to see a proposed "
              "rung for each "
              "(read-only; --apply writes them, marked "
              "`level_source: auto`).")
    return 0
