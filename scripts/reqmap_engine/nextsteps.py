"""What to run next: at most three commands, each with its reason (ADR-0102).

One ranking for the two places that print it, the top of `gate --risk` and a
bare `reqmap.py`. It reads what the bare gate, the map check and the risk
buckets already find: no rule of its own, and it never writes.
"""
import io
import os
from contextlib import redirect_stderr, redirect_stdout

from .gate import GateMode, cmd_check
from .mapcmd import cmd_map
from .model import GateResult
from .parse import load_requirements
from .risk import pending_buckets

LIMIT = 3
_PATH_FLAGS = ("--root", "--reqs", "--code")
_BUCKET_REASON = {
    "unimplemented": "confirmed, but no code carries `# implements: {}`",
    "untested": "no test carries `# tested-by: {}`",
    "unverified-intent": "its intent has not been reviewed",
    "unreviewed": "a draft: read it, then set `status: confirmed`",
}


def workspace_flags(argv):  # implements: REQ-NEXT-1163
    """The workspace flags a call was given, as one string to repeat on every
    command it recommends: ` --code ..`, or "" for none."""
    out, it = [], iter(argv)
    for tok in it:
        name, eq, val = tok.partition("=")
        if name in _PATH_FLAGS:
            val = val if eq else next(it, "")
            out += [name, '"%s"' % val if " " in val else val]
        elif tok == "--cache":
            out.append(tok)
    return "".join(" " + t for t in out)


def nearby_corpora(root, depth=2, most=2):  # implements: REQ-CMDREGISTRY-1169
    """The directories up to `depth` levels under `root` whose `requirements/`
    holds one, largest corpus first: what a gate in the wrong place missed."""
    found, level = [], [root or "."]
    for step in range(depth + 1):
        below = []
        for base in level:
            n = len(load_requirements(os.path.join(base, "requirements")))
            if n:
                found.append((-n, os.path.normpath(base).replace(os.sep, "/")))
            try:
                names = sorted(os.listdir(base)) if step < depth else []
            except OSError:
                continue
            below += [os.path.join(base, d) for d in names
                      if not d.startswith(".") and d != "node_modules"
                      and os.path.isdir(os.path.join(base, d))]
        level = below
    return [d for _n, d in sorted(found)[:most]]


def _gate_findings(ws):
    found = GateResult()
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        cmd_check(ws, False, mode=GateMode(False, None, True), findings=found)
        cmd_map(ws, ws.code_root or ".", True, findings=found)
    return found


def next_steps(ws, flags=""):  # implements: REQ-NEXT-1163
    """[(command, reason)], most urgent first, never more than LIMIT."""
    if not ws.reqs:
        return [("init --minimal" + flags, "no requirements yet")]
    steps = []

    def add(cmd, why):
        if len(steps) < LIMIT and all(c != cmd for c, _ in steps):
            steps.append((cmd, why))
    found = _gate_findings(ws)
    stale = [f for f in found if f["rule"] == "RM028"
             or str(f["rule"]).startswith("MAP:")]
    errors = [f for f in found if f["severity"] == "error" and f not in stale]
    if errors:
        add("gate" + flags, "{} error(s); the first: {}".format(
            len(errors), str(errors[0])[:90]))
    for f in found:
        if f["rule"] == "RM018":
            add("sync" + flags + ' --accept-drift "<why>"',
                "{}'s confirmed contract changed: re-read it, then accept"
                .format(f["rid"]))
        elif f["rule"] == "RM019":
            add("sync" + flags, "code of {} changed since the lock".format(f["rid"]))
    if stale:
        add("sync" + flags, "the committed map or a generated file is out of date")
    for sig, _label, ids in pending_buckets(ws.reqs, ws.members):
        rid = ids[0][0]
        add("gate --show " + rid + flags, _BUCKET_REASON[sig].format(rid)
            + ("" if len(ids) == 1 else " (+{} more: gate --risk)".format(len(ids) - 1)))
    return steps


def render(steps, prog="reqmap.py"):  # implements: REQ-NEXT-1163
    """The Next block, the same lines wherever it is printed."""
    if not steps:
        return ("Next: nothing to do - the gate passes, the map is fresh and "
                "no requirement is waiting.")
    lines = ["Next:"]
    for i, (cmd, why) in enumerate(steps, 1):
        lines += ["  {}. {} {}".format(i, prog, cmd), "     " + why]
    return "\n".join(lines)
