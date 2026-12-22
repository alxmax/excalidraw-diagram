"""SQL DDL -> tables: the first half of the data-model module.

Reads `CREATE TABLE` (columns, primary keys, foreign keys, inline or table-level) and
`ALTER TABLE ... ADD` (keys and columns) for PostgreSQL, SQL Server and generic
SQL, with the standard library only. Every other statement (indexes, inserts, comments,
schemas) is ignored; a `CREATE TABLE` or a REFERENCES this parser cannot read raises
ValueError naming the statement, because a table or a relation silently dropped would
draw a confident, wrong diagram.

Names are folded the way SQL folds them: unquoted -> lower case, quoted kept as written,
and a schema prefix (`public.orders`) dropped, so two schemas holding a same-named
table would collide; that is rejected as a duplicate rather than merged.
"""

import re

from .names import snake

_Q = r'(?:"[^"]+"|`[^`]+`|\[[^\]]+\]|[A-Za-z_][\w$]*)'
_QNAME = r"%s(?:\s*\.\s*%s)*" % (_Q, _Q)
_OPT = re.I | re.S

_NEW_TABLE = (
    r"^\s*CREATE\s+(?:OR\s+REPLACE\s+)?(?:(?:GLOBAL\s+|LOCAL\s+)?(?:TEMP|TEMPORARY)\s+"
    r"|UNLOGGED\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?P<name>%s)" % _QNAME)
_CREATE = re.compile(_NEW_TABLE + r"\s*(?=\()", _OPT)
# PostgreSQL's two ways to say that a table is a piece of another one
_PARTITION_OF = re.compile(_NEW_TABLE + r"\s+PARTITION\s+OF\s+(?P<parent>%s)" % _QNAME, _OPT)
_ATTACH = re.compile(r"^\s*ATTACH\s+PARTITION\s+(?P<child>%s)" % _QNAME, _OPT)
_ALTER = re.compile(
    r"^\s*ALTER\s+TABLE\s+(?:ONLY\s+)?(?:IF\s+EXISTS\s+)?(?P<name>%s)\s+(?P<actions>.+)$"
    % _QNAME, _OPT)
# SQL Server writes WITH CHECK ADD, or WITH NOCHECK ADD
_ADD = re.compile(r"^\s*(?:WITH\s+(?:NO)?CHECK\s+)?ADD\b\s*", _OPT)
_ADD_COLUMN = re.compile(r"^(?:COLUMN\s+)?(?:IF\s+NOT\s+EXISTS\s+)?", _OPT)
# what ADD may be followed by when it adds no column (COLUMN itself is optional)
_NOT_COLUMN = re.compile(r"^(?:CONSTRAINT|PRIMARY|FOREIGN|UNIQUE|CHECK|EXCLUDE|INDEX|KEY|FULLTEXT|"
                         r"SPATIAL|PARTITION|DEFAULT|PERIOD\s+FOR)\b", _OPT)
_MODIFY = re.compile(r"^\s*MODIFY\b\s*(?:COLUMN\s+)?", _OPT)
# what may follow an added column without being one more: another action or a table option
_OTHER_ACTION = re.compile(
    r"^(?:(?:DROP|ALTER|MODIFY|CHANGE|RENAME|SET|RESET|OWNER|ENABLE|DISABLE|VALIDATE|INHERIT|NO|"
    r"CLUSTER|REPLICA|ATTACH|DETACH|CONVERT|CHARACTER|CHARSET|COLLATE|ORDER|FORCE|LOCK|ALGORITHM|"
    r"ENGINE|ROW_FORMAT|AUTO_INCREMENT|DISCARD|IMPORT)\b|\w+\s*(?:=|'|$))", _OPT)
_REFERENCES = re.compile(r"\bREFERENCES\b", re.I)
_QUOTED_NAME = re.compile(r'"[^"]*"|`[^`]*`|\[[^\]]*\]')
# SQL Server's batch separator: GO alone on its line
_GO = re.compile(r"^[ \t]*GO(?:[ \t]+\d+)?[ \t\r]*$", re.I | re.M)
# where a statement starts with no separator before it (SQL Server needs none): a CREATE or
# ALTER TABLE on its own line, after BEGIN or after a closing parenthesis, and the statements
# that may follow one on a line of their own
_START = re.compile(
    r"(?:^|\)|\bBEGIN\b)\s*(?P<table>(?:CREATE\s+(?:\w+\s+){0,2}?|ALTER\s+)TABLE\b)"
    r"|^[ \t]*(?P<other>END\b|INSERT\s+INTO\b|DELETE\s+FROM\b|SELECT\b|EXEC(?:UTE)?\b|PRINT\b|"
    r"DECLARE\b|USE\b|MERGE\b|TRUNCATE\b|GRANT\b|CREATE\b|DROP\s+TABLE\b|"
    r"IF\s+(?:NOT\s+)?(?:EXISTS\s*\(|OBJECT_ID\b|COL_LENGTH\b))", re.I | re.M)
# a routine's body is not run by the script, so a table it creates is not part of the model
_ROUTINE = re.compile(r"^\s*(?:CREATE|ALTER)\s+(?:(?!TABLE\b)\S+\s+)*?"
                      r"(?:FUNCTION|PROCEDURE|PROC|TRIGGER|EVENT|PACKAGE)\b", _OPT)
# MySQL lets a constraint, and the index behind a key, go without a name or with one
_CONSTRAINT = r"(?:CONSTRAINT\s+(?:(?!(?:PRIMARY|FOREIGN|UNIQUE|CHECK)\b)%s\s+)?)?" % _Q
_INDEX_NAME = r"(?:(?!USING\b)%s\s*)?(?:USING\s+\w+\s*)?" % _Q
_PK = re.compile(r"^%sPRIMARY\s+KEY\s*(?:(?:NON)?CLUSTERED\s*)?%s\((?P<cols>[^)]*)\)"
                 % (_CONSTRAINT, _INDEX_NAME), _OPT)
_FK = re.compile(
    r"^%sFOREIGN\s+KEY\s*%s\((?P<cols>[^)]*)\)\s*REFERENCES\s+(?P<ref>%s)\s*(?:\((?P<rcols>[^)]*)\))?"
    % (_CONSTRAINT, _INDEX_NAME, _QNAME), _OPT)
# MySQL's `KEY idx (col)` is an index; `key varchar(20)` is a column, told apart by the
# identifier (not a number) that opens the parenthesis
_IGNORED_ITEM = re.compile(r"^(?:%s(?:UNIQUE|CHECK|EXCLUDE)\b|LIKE\b|PERIOD\s+FOR\b|"
                           r"(?:KEY|INDEX|(?:FULLTEXT|SPATIAL)(?:\s+(?:KEY|INDEX))?)"
                           r"\s*%s\(\s*[A-Za-z_`\"\[(])" % (_CONSTRAINT, _INDEX_NAME), _OPT)
# no column can be called one of these unquoted, so an item that starts with one and was not
# read as a key is a key in a form this parser does not know
_KEY_WORD = re.compile(r"^(?:CONSTRAINT|PRIMARY|FOREIGN)\b", _OPT)
_COLUMN = re.compile(r"^(?P<name>%s)\s*(?P<rest>.*)$" % _Q, _OPT)
_TYPE_END = re.compile(r"\s+(?:NOT|NULL|DEFAULT|PRIMARY|REFERENCES|UNIQUE|CHECK|CONSTRAINT|"
                       r"GENERATED|COLLATE|AUTO_INCREMENT|IDENTITY|AFTER|FIRST)\b", _OPT)
_INLINE_REF = re.compile(r"\bREFERENCES\s+(?P<ref>%s)\s*(?:\((?P<rcols>[^)]*)\))?" % _QNAME, _OPT)


class Column(object):
    """One column: its name, declared type text, and whether NULL is allowed."""

    __slots__ = ("name", "type", "nullable")

    def __init__(self, name, type_, nullable=True):
        self.name, self.type, self.nullable = name, type_, nullable


class ForeignKey(object):
    """`columns` of the owning table reference `ref_columns` of `ref_table`.
    `ref_columns` is empty when the DDL left it implicit (REFERENCES t)."""

    __slots__ = ("columns", "ref_table", "ref_columns")

    def __init__(self, columns, ref_table, ref_columns=()):
        self.columns, self.ref_table = list(columns), ref_table
        self.ref_columns = list(ref_columns)


class Table(object):
    """A parsed table: ordered columns, the primary key's column names, its FKs, how many
    partitions it is stored in, and how the script spelled each name before folding it."""

    __slots__ = ("name", "columns", "primary_key", "foreign_keys", "partitions", "spelling")

    def __init__(self, name):
        self.name, self.columns = name, []
        self.primary_key, self.foreign_keys = [], []
        self.partitions, self.spelling = 0, {}

    def words(self, name):
        """`name` (this table's, a column's or a referenced table's) as snake_case words,
        from its spelling in the script: an unquoted CustomerKey is stored as customerkey."""
        return snake(self.spelling.get(name, name))

    def column(self, name):
        """The Column called `name`, or None."""
        return next((c for c in self.columns if c.name == name), None)


def _ident(text):
    """One identifier folded the SQL way; a dotted name keeps only its last part."""
    parts = re.findall(_Q, text)
    if not parts:
        raise ValueError("not an identifier: %r" % text)
    last = parts[-1]
    if last[0] in '"`[':
        return last[1:-1]
    return last.lower()


def _named(text, table):
    """_ident(text), with the spelling it had recorded on `table`."""
    name = _ident(text)
    table.spelling.setdefault(name, re.findall(_Q, text)[-1].strip('"`[]'))
    return name


def _names(text):
    """The identifiers of a key's column list, without a sort order (`id ASC`)."""
    return [_ident(re.sub(r"\s+(?:ASC|DESC)\s*$", "", p, flags=re.I))
            for p in _split(text, ",") if p.strip()]


def _clean(sql):
    """`sql` without -- and /* */ comments; quoted text is left alone."""
    out, i, n = [], 0, len(sql)
    while i < n:
        two, ch = sql[i:i + 2], sql[i]
        if two == "--":
            j = sql.find("\n", i)
            i = n if j < 0 else j
        elif two == "/*":
            j = sql.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
        elif ch in "'\"`":
            j = _skip_quote(sql, i)
            out.append(sql[i:j])
            i = j
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _skip_quote(text, i):
    """Index just past the quoted run opening at `i`; '' inside '...' is an escape."""
    q, j = text[i], i + 1
    while j < len(text):
        if text[j] == q:
            if q == "'" and text[j + 1:j + 2] == "'":
                j += 2
                continue
            return j + 1
        j += 1
    return len(text)


def _without_literals(text):
    """`text` with the inside of every '...' string blanked and every offset kept, so a
    keyword in a DEFAULT or COMMENT value is never read as a constraint."""
    out, i = [], 0
    while i < len(text):
        j = _skip_quote(text, i) if text[i] in "'\"`" else i + 1
        out.append("'%s'" % (" " * (j - i - 2)) if text[i] == "'" else text[i:j])
        i = j
    return "".join(out)


def _split(text, sep):
    """`text` cut at every top-level `sep`: outside quotes and outside parentheses."""
    parts, depth, start, i = [], 0, 0, 0
    while i < len(text):
        ch = text[i]
        if ch in "'\"`":
            i = _skip_quote(text, i)
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == sep and depth == 0:
            parts.append(text[start:i])
            start = i + 1
        i += 1
    parts.append(text[start:])
    return parts


def _statements(sql):
    """The statements of a script, without comments: cut at `;`, at SQL Server's GO, and
    where a new statement starts with neither before it."""
    text = _clean(sql)
    for m in _GO.finditer(_without_literals(text)):
        text = text[:m.start()] + ";" * (m.end() - m.start()) + text[m.end():]
    return [part for statement in _split(text, ";") for part in _unseparated(statement)]


def _unseparated(statement):
    """`statement` cut where another one starts inside it, outside every parenthesis."""
    if _ROUTINE.match(statement):
        return [statement]
    code = _QUOTED_NAME.sub(lambda m: "_" * len(m.group()), _without_literals(statement))
    cuts, depth, seen = [0], 0, 0
    for m in _START.finditer(code):
        at = m.start(m.lastgroup)
        depth += code.count("(", seen, at) - code.count(")", seen, at)
        seen = at
        if depth == 0:
            cuts.append(at)
    return [statement[a:b] for a, b in zip(cuts, cuts[1:] + [len(statement)])]


def _body(statement, start):
    """The text between the parenthesis opening at `start` and its match."""
    depth, i = 0, start
    while i < len(statement):
        ch = statement[i]
        if ch in "'\"`":
            i = _skip_quote(statement, i)
            continue
        depth += ch == "("
        depth -= ch == ")"
        if depth == 0:
            return statement[start + 1:i]
        i += 1
    raise ValueError("unbalanced parenthesis in: %s" % _head(statement))


def _head(statement):
    return " ".join(statement.split())[:70]


def _constraint(item, table):
    """Apply a table-level PRIMARY KEY / FOREIGN KEY `item` to `table`; True when it was
    one, False when it is anything else (the caller decides if that is a column)."""
    pk, fk = _PK.match(item), _FK.match(item)
    if pk:
        table.primary_key = _names(pk.group("cols"))
    elif fk:
        table.foreign_keys.append(ForeignKey(
            _names(fk.group("cols")), _named(fk.group("ref"), table),
            _names(fk.group("rcols") or "")))
    return bool(pk or fk)


def _column(item, table):
    m = _COLUMN.match(item)
    if not m or _KEY_WORD.match(item):
        raise ValueError("table %s: cannot read the column or key %r" % (table.name, item.strip()))
    name, rest = _named(m.group("name"), table), m.group("rest")
    code = _without_literals(rest)
    end = _TYPE_END.search(" " + code)
    type_ = " ".join((" " + rest)[:end.start()].split()) if end else " ".join(rest.split())
    type_ = re.sub(r"^\[([^\]]+)\]", r"\1", type_)         # SQL Server's [int]
    table.columns.append(Column(name, type_, nullable=not re.search(r"\bNOT\s+NULL\b", code, _OPT)))
    if re.search(r"\bPRIMARY\s+KEY\b", code, _OPT):
        table.primary_key = [name]
        table.columns[-1].nullable = False
    _inline_key(name, code, table)


def _inline_key(name, code, table):
    """Add the foreign key that column `name` declares in `code`, if it declares one."""
    ref = _INLINE_REF.search(code)
    if ref:
        table.foreign_keys.append(ForeignKey(
            [name], _named(ref.group("ref"), table), _names(ref.group("rcols") or "")))


def _create(statement, found):
    m = _CREATE.match(statement)
    if not m:
        raise ValueError("cannot read this CREATE TABLE (a column list is required): %s"
                         % _head(statement))
    table = _new_table(m.group("name"), found)
    for item in _split(_body(statement, m.end()), ","):
        item = item.strip()
        if not item or _IGNORED_ITEM.match(item) or _constraint(item, table):
            continue
        _column(item, table)
    if not table.columns:
        raise ValueError("table %s has no columns" % table.name)


def _new_table(text, found):
    """An empty Table for the name `text`, added to `found`."""
    table = Table(_ident(text))
    if table.name in found:
        raise ValueError("table %s is defined twice" % table.name)
    _named(text, table)
    found[table.name] = table
    return table


def _partition(statement, found, parents):
    """Note in `parents` ({partition: the table it is a piece of}) what `statement` says about
    one; True when it is a CREATE TABLE ... PARTITION OF, which has no column list to read."""
    created = _PARTITION_OF.match(statement)
    if created:
        parents[_new_table(created.group("name"), found).name] = _ident(created.group("parent"))
        return True
    altered = _ALTER.match(statement)
    attached = altered and _ATTACH.match(altered.group("actions"))
    if attached:
        parents[_ident(attached.group("child"))] = _ident(altered.group("name"))
    return False


def _fold_partitions(found, parents):
    """Replace every partition by the table it is a piece of, which takes its foreign keys and
    counts it. A primary key stays behind: it makes a row unique in its partition alone."""
    # implements: REQ-DATAMODEL-921
    whole = {}
    for child, root in parents.items():
        for _ in parents:                       # a partition may itself be partitioned
            root = parents.get(root, root)
        if root in found and root not in parents:
            whole[child] = root
        elif child in found and not found[child].columns:
            raise ValueError("table %s is a partition of %s, which no CREATE TABLE defines"
                             % (child, parents[child]))
    for child, root in whole.items():
        piece, table = found.pop(child, None), found[root]
        if piece is None:
            continue
        table.partitions += child not in parents.values()
        table.foreign_keys += piece.foreign_keys
        for name, spelled in piece.spelling.items():
            table.spelling.setdefault(name, spelled)
    for table in found.values():
        keys = {}
        for fk in table.foreign_keys:
            fk.ref_table = whole.get(fk.ref_table, fk.ref_table)
            keys.setdefault((tuple(fk.columns), fk.ref_table), fk)
        if table.partitions:
            table.foreign_keys = list(keys.values())


def _alter(statement, found):
    m = _ALTER.match(statement)
    actions = _split(m.group("actions"), ",") if m else []
    adding = [a for a in actions if _ADD.match(a)]
    if not adding and not any(_MODIFY.match(a) and _REFERENCES.search(a) for a in actions):
        return
    name = _ident(m.group("name"))
    if name not in found:
        raise ValueError("ALTER TABLE names %s, which no CREATE TABLE defines: %s"
                         % (name, _head(statement)))
    # SQL Server writes ADD once for the whole list, and never writes COLUMN
    one_add = len(adding) == 1 and not re.match(r"COLUMN\b", _ADD.sub("", adding[0]), re.I)
    for action in actions:      # one ALTER may add several keys and columns
        modifies = _MODIFY.match(action)
        item = (_MODIFY if modifies else _ADD).sub("", action).strip()
        adds = _ADD.match(action) or (one_add and not _OTHER_ACTION.match(item))
        for part in _split(_body(item, 0), ",") if item.startswith("(") else [item]:
            if modifies:
                _modified(part.strip(), found[name])
            else:
                _added(part.strip(), found[name], adds)


def _modified(item, table):
    """Apply one item of an ALTER TABLE ... MODIFY: only a foreign key it declares matters."""
    m = _COLUMN.match(item)
    if m and table.column(_ident(m.group("name"))):
        _inline_key(_ident(m.group("name")), _without_literals(m.group("rest")), table)


def _added(item, table, adds):
    """Apply one item of an ALTER TABLE to `table`: a key, or a new column when the item
    `adds` something. A column the table already has is left as it is."""
    if _constraint(item, table) or not adds or _NOT_COLUMN.match(item):
        return
    item = _ADD_COLUMN.sub("", item)
    m = _COLUMN.match(item)
    if not (m and table.column(_ident(m.group("name")))):
        _column(item, table)


def _count_keys(found):
    return sum(len(t.foreign_keys) for t in found.values())


def _all_read(statement, read):
    """ValueError when `statement` holds more REFERENCES than the `read` foreign keys."""
    written = len(_REFERENCES.findall(_QUOTED_NAME.sub("", _without_literals(statement))))
    if written > read:
        raise ValueError("%d of the %d REFERENCES in this statement cannot be read: %s"
                         % (written - read, written, _head(statement)))


def parse_ddl(sql):
    """The tables a DDL script defines, in order of appearance, as a list of Table.

    Raises ValueError when a CREATE TABLE or a REFERENCES cannot be read, a table is
    defined twice, an ALTER TABLE names an unknown table, or the script defines no table."""
    # implements: REQ-DATAMODEL-900
    # implements: REQ-DATAMODEL-917
    found, parents = {}, {}
    for statement in _statements(sql):
        head, before = statement.lstrip()[:12].upper(), _count_keys(found)
        if head.startswith("CREATE"):
            if re.match(r"CREATE\s+(?:OR\s+REPLACE\s+)?(?:(?:GLOBAL\s+|LOCAL\s+)?"
                        r"(?:TEMP|TEMPORARY)\s+|UNLOGGED\s+)?TABLE\b", statement.lstrip(), _OPT):
                if not _partition(statement, found, parents):
                    _create(statement, found)
                _all_read(statement, _count_keys(found) - before)
        elif re.match(r"ALTER\s+TABLE\b", statement.lstrip(), _OPT):
            _partition(statement, found, parents)
            _alter(statement, found)
            _all_read(statement, _count_keys(found) - before)
    if not found:
        raise ValueError("no CREATE TABLE statement found")
    _fold_partitions(found, parents)
    return list(found.values())
