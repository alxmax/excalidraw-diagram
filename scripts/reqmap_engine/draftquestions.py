"""The question a code draft asks, and the other lines worth a look."""
import ast, io, re, tokenize

# A draft used to ask every file the same thing ("anything that looks like an
# accident ... intended, or a bug to fix?"), so `_findings.md` held N copies
# of one sentence and named nothing. Each question below names the line it
# is about. The scan reads; only the author knows whether the shape is meant.
DRAFT_QUESTION_MAX = 8
# A marker counts only inside a comment: the word in a string literal is data,
# and `TODO.md` is a file name.
_MARKER_RE = re.compile(
    r"(?:#|//|/\*|<!--|--|^\s*\*)[^\n]*?\b(TODO|FIXME|HACK|XXX)\b(?!\.\w)")
_SUPPRESS_RE = re.compile(
    r"#\s*noqa\b|#\s*type:\s*ignore\b|pylint:\s*disable|eslint-disable"
    r"|@ts-(?:ignore|expect-error)\b|\bNOLINT\b")
_EMPTY_CATCH_RE = re.compile(r"\bcatch\s*(?:\([^)]*\))?\s*\{\s*\}")
# A string literal on one line: a marker or a `catch {}` quoted in it is data.
# Crude on purpose: a lone quote (`don't`) closes nothing and is kept.
_STRING_RE = re.compile(
    r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`')
# A comment on one line, after strings are blanked: a `catch {}` in it is prose.
_COMMENT_RE = re.compile(r"//.*|/\*.*?(?:\*/|$)|^\s*\*.*")
# Numbers too common to mean anything on their own.
_PLAIN_NUMBERS = frozenset((0, 1, 2, -1))
_EXIT = (ast.Return, ast.Raise, ast.Continue, ast.Break)

_ASK = {
    "marker": "left in the code. Part of the contract, or out of scope?",
    "suppress": "silences a check. Intended, or a bug the check found?",
    "swallow": "swallows the error. Intended fail-open, or a bug to fix?",
    "magic": "is an unnamed number. What does it stand for, and in what "
             "unit?",
    "dead": "can never run: it follows a return/raise. Delete it, or is "
            "the exit the bug?",
    "duplicate-key": "overwrites an earlier literal key in this dictionary. "
                     "Which value should the caller receive?",
    "discard": "discards a return value. Intended, or an unchecked error?",
}
_C_EXTS = (".c", ".h", ".cc", ".cpp", ".cxx", ".hh", ".hpp", ".hxx", ".inl")
# A scan that could not parse the file says so, rather than reading as clean.
_PARTIAL = "\nIn `{}`, {} were not looked for, because {}.\n"
_UNPARSED = "swallowed errors, unnamed numbers and dead code"


def _py_comments(src):
    # implements: ARCH-EXTRACT-008  # implements: REQ-EXTRACT-1099
    """{line: comment} from Python's own tokenizer, else None when it
    cannot tokenize the file. Before 3.12 an unclosed string is an
    ERRORTOKEN, not an exception, and what follows it reads as a comment."""
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    except (tokenize.TokenError, SyntaxError, ValueError):
        return None
    if any(t.type == tokenize.ERRORTOKEN for t in toks):
        return None
    return {t.start[0]: t.string for t in toks if t.type == tokenize.COMMENT}


def _snippet(line):
    # implements: ARCH-EXTRACT-008  # implements: REQ-EXTRACT-1099
    s = " ".join(line.strip().replace("`", "'").split())
    return s if len(s) <= 60 else s[:57] + "..."


def _swallows(handler):
    # implements: ARCH-EXTRACT-008  # implements: REQ-EXTRACT-1099
    """True when an except body only passes, continues or returns nothing."""
    for st in handler.body:
        if isinstance(st, (ast.Pass, ast.Continue)):
            continue
        if isinstance(st, ast.Return) and (
                st.value is None or (isinstance(st.value, ast.Constant)
                                     and st.value.value is None)):
            continue
        if isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant):
            continue                     # a docstring-like string or `...`
        return False
    return True


def _magic(node):
    # implements: ARCH-EXTRACT-008  # implements: REQ-EXTRACT-1099
    """The number a comparison or a keyword argument hard-codes, else None."""
    vals = []
    if isinstance(node, ast.Compare):
        vals = [node.left] + list(node.comparators)
    elif isinstance(node, ast.keyword):
        vals = [node.value]
    for v in vals:
        if isinstance(v, ast.UnaryOp) and isinstance(v.op, ast.USub):
            v = v.operand
        if (isinstance(v, ast.Constant) and type(v.value) in (int, float)
                and v.value not in _PLAIN_NUMBERS):
            return v
    return None


def _py_signals(src):
    # implements: ARCH-EXTRACT-008  # implements: REQ-EXTRACT-1099
    """(line, kind) for repeated literal keys, swallowed errors, magic numbers inside a
    function, and statement after an unconditional exit. None for an
    unparseable file: the regex signals still apply."""
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        return None
    out = []
    for fn in ast.walk(tree):
        if isinstance(fn, ast.Dict):  # implements: REQ-EXTRACT-1165
            seen = set()
            for key in fn.keys:
                # A computed key or **mapping has no known value here.
                if isinstance(key, ast.Constant):
                    if key.value in seen:
                        out.append((key.lineno, "duplicate-key"))
                    seen.add(key.value)
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for node in ast.walk(fn):
            if isinstance(node, ast.ExceptHandler) and _swallows(node):
                out.append((node.lineno, "swallow"))
            v = _magic(node)
            if v is not None:
                out.append((v.lineno, "magic"))
            out += [(line, "dead") for line in _dead_after_exit(node)]
    return out


def _dead_after_exit(node):
    # implements: ARCH-EXTRACT-008  # implements: REQ-EXTRACT-1099
    """The line of the first statement after an unconditional exit, per body
    of `node` (its body, else and finally)."""
    out = []
    for body in (getattr(node, f, None) for f in ("body", "orelse", "finalbody")):
        if not isinstance(body, list):
            continue
        dead = next((b for a, b in zip(body, body[1:])
                     if isinstance(a, _EXIT) and isinstance(b, ast.stmt)), None)
        if dead is not None:
            out.append(dead.lineno)
    return out


def draft_questions(rel, src):
    # implements: ARCH-EXTRACT-008  # implements: REQ-EXTRACT-1099
    """The Verify-intent bullets for one code draft, ordered by line, at
    most DRAFT_QUESTION_MAX of them, the number left out, and why the
    parsed signals were not looked for ('' when they were). Each bullet
    reads `Observed at `rel:N`: `code` <question>`. Empty when the scan
    finds nothing. A Python
    marker counts only in a comment token, and none when the file does
    not tokenize; elsewhere string literals are blanked first, and comments
    too before looking for an empty `catch`."""
    # as ast and tokenize count them: a form feed ends no line
    lines = re.split(r"\r\n|\r|\n", src)
    is_py = rel.endswith(".py")
    is_c = rel.lower().endswith(_C_EXTS)  # implements: REQ-EXTRACT-1142
    comments = _py_comments(src) if is_py else None
    found = []
    for n, line in enumerate(lines, 1):
        bare = _STRING_RE.sub('""', line)
        text = (comments or {}).get(n, "") if is_py else bare
        if _MARKER_RE.search(text):
            found.append((n, "marker"))
        elif _SUPPRESS_RE.search(text):
            found.append((n, "suppress"))
        if _EMPTY_CATCH_RE.search(_COMMENT_RE.sub("", bare)):
            found.append((n, "swallow"))
    if is_c:
        from .csignals import c_signals
    parsed = (_py_signals(src) if is_py else c_signals(src) if is_c
              else None)
    found += parsed or []
    partial = "" if parsed is not None else (
        (_UNPARSED, "its braces do not balance") if is_c else
        (_UNPARSED, "no parser reads this language") if not is_py else
        (_UNPARSED, "it does not parse as Python") if comments is not None
        else ("comment markers, suppressions, " + _UNPARSED,
              "it does not tokenize as Python"))
    seen, items = set(), []
    ordered = sorted(set(found), key=lambda k: (k[0], k[1] != "duplicate-key", k[1]))
    for n, kind in ordered:
        if n in seen or not 0 < n <= len(lines):
            continue                     # one question per line is enough
        seen.add(n)
        items.append("Observed at `{}:{}`: `{}` {}".format(
            rel, n, _snippet(lines[n - 1]), _ASK[kind]))
    return (items[:DRAFT_QUESTION_MAX],
            max(0, len(items) - DRAFT_QUESTION_MAX), partial)


def verify_section(rel, src):
    # implements: ARCH-EXTRACT-008  # implements: REQ-EXTRACT-1099
    """(the Verify-intent section, a Context note) for one code draft. The
    section asks about the first line only, and is empty when the scan found
    none. The note lists the other lines, how many the cap left out, and
    what the scan could not look for."""
    asks, more, partial = draft_questions(rel, src)
    text = ("## Verify intent (open questions for the human)\n- {}\n\n"
            .format(asks[0]) if asks else "")
    note = "".join("- {}\n".format(q) for q in asks[1:])
    if note:
        note = "\n**Also worth a look**\n" + note
    if more:
        note += "\n{} more signal(s) past the first {} — read the file.\n".format(
            more, DRAFT_QUESTION_MAX)
    if partial:
        note += _PARTIAL.format(rel, *partial)
    return text, note
