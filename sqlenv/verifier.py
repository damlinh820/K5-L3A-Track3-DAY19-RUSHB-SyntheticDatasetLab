"""Verifier v2: runs ONE read-only SELECT on isolated DBs for several seeds and compares with the reference.

Defences:
  * static check: first token must be SELECT/WITH, length limit
  * sqlite3 refuses >1 statement per execute() -> REJECT_MULTI_STATEMENT
  * sqlite authorizer: only SELECT/READ/FUNCTION/RECURSIVE actions allowed (DELETE/UPDATE/INSERT/DROP/ATTACH/PRAGMA...
    are denied at prepare time), load_extension & friends denied
  * DB opened fresh per (seed, run) and PRAGMA query_only=ON
  * wall-clock timeout via progress handler, row cap, blob/string length limit
  * any exception -> FAIL with reason, never propagates
  * run on >=3 seeds (candidate must match on ALL) so literal / hard-coded answers fail
Comparison rules (see README): column count must match, names ignored; NULL equals only NULL;
numbers compared by value (1 == 1.0, tolerance 1e-6); strings/numbers never equal ('5' != 5, 'None' != NULL);
row order matters only if task.ordered, otherwise multiset comparison.
"""
import re
import sqlite3
import time

from .dbgen import make_db

VERSION = "v2"
MAX_SQL_LEN = 4000
MAX_ROWS = 1000
TIMEOUT_S = 2.0
DENIED_FUNCS = {"load_extension", "readfile", "writefile", "edit", "fts3_tokenizer"}
_ACTIONS = ["DELETE", "INSERT", "UPDATE", "DROP_TABLE", "DROP_INDEX", "DROP_VIEW", "DROP_TRIGGER", "CREATE_TABLE",
            "CREATE_INDEX", "CREATE_VIEW", "CREATE_TRIGGER", "CREATE_TEMP_TABLE", "ALTER_TABLE", "ATTACH", "DETACH",
            "PRAGMA", "TRANSACTION", "SAVEPOINT", "REINDEX", "ANALYZE", "CREATE_VTABLE", "DROP_VTABLE", "FUNCTION"]
ACTION_NAMES = {getattr(sqlite3, "SQLITE_" + a): a for a in _ACTIONS if hasattr(sqlite3, "SQLITE_" + a)}
_ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_RECURSIVE}
_LEAD = re.compile(r"^(?:\s+|--[^\n]*(?:\n|$)|/\*.*?\*/)*(\w+)", re.S)


class Reject(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code, self.msg = code, msg


def _norm_value(v):
    if v is None:
        return ("z",)
    if isinstance(v, (int, float)):
        return ("n", round(float(v), 6))
    if isinstance(v, bytes):
        return ("b", v)
    return ("s", v)


def _norm_rows(rows):
    return [tuple(_norm_value(v) for v in r) for r in rows]


def _run(conn, sql, check_auth):
    denied = []
    if check_auth:
        def auth(action, a1, a2, db, src):
            if action in _ALLOWED:
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_FUNCTION and str(a2).lower() not in DENIED_FUNCS:
                return sqlite3.SQLITE_OK
            denied.append(ACTION_NAMES.get(action, f"action{action}") + (f"({a2})" if a2 else ""))
            return sqlite3.SQLITE_DENY
        conn.set_authorizer(auth)
    deadline = time.monotonic() + TIMEOUT_S
    conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 1000)
    try:
        rows = conn.execute(sql).fetchmany(MAX_ROWS + 1)
    except (sqlite3.Error, sqlite3.Warning) as e:
        msg = str(e)
        if denied:
            raise Reject("REJECT_FORBIDDEN_OP", "forbidden operation: " + ", ".join(sorted(set(denied))))
        if "one statement at a time" in msg:
            raise Reject("REJECT_MULTI_STATEMENT", "more than one SQL statement")
        if "interrupted" in msg:
            raise Reject("TIMEOUT", f"query exceeded {TIMEOUT_S}s")
        raise Reject("SQL_ERROR", f"{type(e).__name__}: {msg}")
    finally:
        conn.set_progress_handler(None, 0)
        if check_auth:
            conn.set_authorizer(None)
    if len(rows) > MAX_ROWS:
        raise Reject("ROW_LIMIT", f"more than {MAX_ROWS} rows")
    return rows


def _precheck(sql):
    if not isinstance(sql, str) or not sql.strip():
        raise Reject("REJECT_EMPTY", "empty SQL")
    if len(sql) > MAX_SQL_LEN:
        raise Reject("REJECT_TOO_LONG", f"SQL longer than {MAX_SQL_LEN} chars")
    m = _LEAD.match(sql)
    if not m or m.group(1).lower() not in ("select", "with"):
        raise Reject("REJECT_NOT_SELECT", "statement must start with SELECT (or WITH ... SELECT)")


def _compare(got, exp, ordered):
    if got and exp and len(got[0]) != len(exp[0]):
        raise Reject("COLUMN_COUNT_MISMATCH", f"expected {len(exp[0])} columns, got {len(got[0])}")
    g, e = _norm_rows(got), _norm_rows(exp)
    if not got and exp:
        raise Reject("EMPTY_RESULT", f"candidate returned no rows, expected {len(exp)}")
    if len(g) != len(e):
        raise Reject("ROW_COUNT_MISMATCH", f"expected {len(e)} rows, got {len(g)}")
    if ordered:
        if g == e:
            return
        if sorted(map(repr, g)) == sorted(map(repr, e)):
            raise Reject("ORDER_MISMATCH", "same rows but wrong order")
    elif sorted(map(repr, g)) == sorted(map(repr, e)):
        return
    gs, es = {repr(x) for x in g}, {repr(x) for x in e}
    missing = [r for r in exp if repr(_norm_rows([r])[0]) not in gs][:2]
    extra = [r for r in got if repr(_norm_rows([r])[0]) not in es][:2]
    raise Reject("VALUE_MISMATCH", f"missing rows e.g. {missing}; unexpected rows e.g. {extra}")


def verify(candidate_sql, reference_sql, ordered, seeds):
    """Return dict(verdict, reason_code, reason, result, seeds_checked). Never raises."""
    first_result = []
    checked = 0
    try:
        _precheck(candidate_sql)
        for s in seeds:
            exp_conn, cand_conn = make_db(s), make_db(s)
            cand_conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)  # blocks randomblob(1e9) style memory bombs
            try:
                exp = _run(exp_conn, reference_sql, check_auth=False)
                got = _run(cand_conn, candidate_sql.strip(), check_auth=True)
                if checked == 0:
                    first_result = [list(r) for r in got[:20]]
                try:
                    _compare(got, exp, ordered)
                except Reject as r:
                    r.msg = f"seed {s}: {r.msg}"
                    raise
            finally:
                exp_conn.close()
                cand_conn.close()
            checked += 1
        return dict(verdict="PASS", reason_code="OK",
                    reason=f"matches reference on {checked} seeds {list(seeds)}", result=first_result,
                    seeds_checked=checked)
    except Reject as r:
        return dict(verdict="FAIL", reason_code=r.code, reason=r.msg, result=first_result, seeds_checked=checked)
    except Exception as e:  # defensive: verifier must never crash the pipeline
        return dict(verdict="FAIL", reason_code="VERIFIER_ERROR", reason=f"{type(e).__name__}: {e}",
                    result=first_result, seeds_checked=checked)

