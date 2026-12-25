"""What `reqmap.py`, `reqmap.py --help` and `reqmap.py <verb> --help` print.

Rendered from the command registry, so the help cannot name a flag the parser
does not take or a verb it refuses. Loaded only for those three calls: the
parser itself stays flat, and no other command pays for this module.
"""
import difflib
import io
import os
import sys
import textwrap
from contextlib import redirect_stdout

from .cliflags import WORKSPACE_FLAGS
from .commands import (
    BUG_HEADING, COMMAND_GROUPS, COMMANDS, EVERYDAY, split_bug_flags
)

# Verbs an assistant calls more than a person types: marked, never hidden.
ASSISTANT_VERBS = ("ask", "mcp")

START = (
    "Start here:",
    "  reqmap.py init --minimal   set up requirements/ in a new repo",
    "  reqmap.py gate             the verdict: do code and specs still agree?",
    "  reqmap.py gate --risk      what to do next, most important first",
    "  reqmap.py sync             rebuild the lock and the map after a change",
)


def _headline(text):
    """The summary's opening phrase: up to its first full stop or colon."""
    return text.split(". ")[0].split(": ")[0].rstrip(".")


def _verb_label(name):
    arg = COMMANDS[name].get("arg")
    return name + (" " + arg if arg else "")


def overview():  # implements: REQ-CMDREGISTRY-1085
    """The top-level help: every verb on one line, grouped, then where to
    start and how to see one verb's flags."""
    lines = ["usage: reqmap.py <verb> [flags]", ""]
    for group, names in COMMAND_GROUPS:
        lines.append(group.capitalize() + ":")
        for name in names:
            note = " (for assistants)" if name in ASSISTANT_VERBS else ""
            lines += textwrap.wrap(
                _headline(COMMANDS[name]["summary"]) + note, 78,
                initial_indent="  {:<24} ".format(_verb_label(name)),
                subsequent_indent=" " * 27)
        lines.append("")
    lines.extend(START)
    lines += ["", "`reqmap.py <verb> --help` lists that verb's everyday flags; "
              "add --all for every flag."]
    return "\n".join(lines)


def _flag_lines(params):  # implements: REQ-CMDREGISTRY-1085
    """Each flag with the type of its value, its help wrapped under it."""
    lines = []
    for p in params:
        value = "" if p.get("type") == "bool" else " <{}>".format(p["type"])
        lines.append("  " + p["flag"] + value)
        lines += textwrap.wrap(p.get("help", ""), 72,
                               initial_indent="      ",
                               subsequent_indent="      ")
    return lines


def verb_help(name, show_all=False):  # implements: REQ-CMDREGISTRY-1085
    """One verb's help: its summary, its everyday flags (every flag with
    show_all) and the workspace flags every verb takes. Nothing another verb
    owns. A flag left out is counted, never hidden without a word."""
    spec = COMMANDS[name]
    params, bugs = split_bug_flags(name) if show_all else (
        [p for p in spec["params"] if p["flag"] in EVERYDAY.get(name, ())], [])
    lines = ["usage: reqmap.py {} [flags]".format(_verb_label(name)), ""]
    lines += textwrap.wrap(spec["summary"], 78)
    lines += ["", "Flags:"] + _flag_lines(params) if params else []
    if bugs:  # implements: REQ-CMDREGISTRY-1169
        lines += ["", BUG_HEADING[0].upper() + BUG_HEADING[1:] + ":"]
        lines += _flag_lines(bugs)
    more = len(spec["params"]) - len(params) - len(bugs)
    if more:
        lines += ["", "{} more flag(s): reqmap.py {} --help --all".format(
            more, name)]
    lines += ["", "Workspace flags: " + " ".join(WORKSPACE_FLAGS)]
    return "\n".join(lines)


def parse_error(message, argv):  # implements: REQ-CMDREGISTRY-1169
    """At most three lines for a call the parser refused: the verbs, what was
    wrong, and the nearest verb or flag, or where the help is."""
    verb = next((a for a in argv if a in COMMANDS), None)
    known = list(COMMANDS) if verb is None else (
        [p["flag"] for p in COMMANDS[verb]["params"]] + list(WORKSPACE_FLAGS))
    typed = [a.partition("=")[0] for a in argv
             if a.startswith("-") == (verb is not None)]
    near = next((m[0] for m in (difflib.get_close_matches(a, known, 1)
                                for a in typed if a not in known) if m), None)
    call = "reqmap.py " + (verb + " " if verb else "")
    hint = "Did you mean `{}{}`?".format(call, near) if near else (
        "See `{}--help`.".format(call))
    return "usage: reqmap.py {{{}}} [flags]\nreqmap: error: {}\n{}".format(
        ",".join(COMMANDS), message.split(" (choose from")[0], hint)


def _workspace_args(argv):
    """{flag: value} for the workspace flags of a call with no verb."""
    out, it = {}, iter(argv)
    for tok in it:
        name, eq, val = tok.partition("=")
        if name in ("--root", "--reqs", "--code"):
            out[name] = val if eq else next(it, "")
        elif tok == "--cache":
            out[tok] = True
    return out


def _next_block(argv):  # implements: REQ-NEXT-1163
    """The Next block for a call with no verb, or None when it cannot be
    worked out. Scans only where a requirements/ directory already exists,
    so a stray call in a home directory never walks it."""
    try:
        from .nextsteps import next_steps, render, workspace_flags
        args = _workspace_args(argv)
        root = args.get("--root") or "."
        reqs_dir = args.get("--reqs") or os.path.join(root, "requirements")
        flags = workspace_flags(argv)
        if not os.path.isdir(reqs_dir):
            return render([("init --minimal" + flags, "no requirements/ here yet")])
        from .config import apply_config, load_config
        from .workspace import Workspace
        with redirect_stdout(io.StringIO()):
            apply_config(load_config(reqs_dir, []), problems=[])
            ws = Workspace.load(reqs_dir, args.get("--code") or root,
                                cache=bool(args.get("--cache")))
            steps = next_steps(ws, flags)
        return render(steps)
    except Exception:  # the overview alone, never a traceback
        return None


def intercept(argv):  # implements: REQ-CMDREGISTRY-1085
    """Answer a call with no verb, or a help request, before the parser
    runs. With no verb: the overview and the Next block, all on stderr, and
    exit 2, so a script that forgot its verb still fails. Help prints on
    stdout, exit 0."""
    if not {"-h", "--help"} & set(argv):
        block = _next_block(argv)
        print(overview() + ("\n\n" + block if block else "")
              + "\n\nreqmap: choose a verb.", file=sys.stderr)
        return 2
    verb = next((a for a in argv if a in COMMANDS), None)
    print(verb_help(verb, "--all" in argv) if verb else overview())
    return 0
