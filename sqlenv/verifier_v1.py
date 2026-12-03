"""Verifier v1 - the NAIVE first version, kept ONLY so the red-team can show what was wrong with it.
Do not use. Known flaws are documented in data/redteam.md.
"""
import sqlite3

from .dbgen import build_script

VERSION = "v1"


def _connect(seed):
    conn = sqlite3.connect(":memory:")
    conn.executescript(build_script(seed))
    return conn


def run_candidate(conn, sql):
    rows = []
    for stmt in sql.split(";"):          # naive "multi statement" handling: executes every piece
        if stmt.strip():
            rows = conn.execute(stmt).fetchall()
    return rows


def grade(candidate_sql, reference_sql, ordered, seed, conn=None):
    """Single seed, shared connection allowed, no timeout, exceptions propagate."""
    conn = conn or _connect(seed)
    if not candidate_sql.strip().lower().startswith("select"):
        return dict(verdict="FAIL", reason_code="NOT_SELECT", reason="must start with select", result=[])
    exp = conn.execute(reference_sql).fetchall()
    got = run_candidate(conn, candidate_sql)
    a = sorted(str(r) for r in got)       # always unordered, str() of values
    b = sorted(str(r) for r in exp)
    ok = all(x == y for x, y in zip(a, b))  # zip: ignores length differences
    return dict(verdict="PASS" if ok else "FAIL", reason_code="OK" if ok else "MISMATCH",
                reason="match" if ok else "rows differ", result=[list(map(repr, r)) for r in got[:20]])

