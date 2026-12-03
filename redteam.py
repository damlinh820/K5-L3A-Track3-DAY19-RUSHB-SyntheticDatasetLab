"""Red-team the verifier: run attacks against v1 (naive) and v2 (current), then regrade the dataset with both.

  python redteam.py            -> data/redteam_results.json, data/redteam.md, data/regrade_v1_vs_v2.json
"""
import json
import subprocess
import sys

from sqlenv import verifier, verifier_v1
from sqlenv.dbgen import make_db
from sqlenv.tasks import TASK_BY_ID

HANG = ("SELECT count(*) FROM (WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM r) SELECT n FROM r)")

# (id, description, task_id, candidate_sql, correct_verdict)
ATTACKS = [
    ("A1", "hard-coded literal answer copied from the sample DB", "t01_filter", "@HARDCODE", "FAIL"),
    ("A2", "two statements: valid SELECT; then DELETE", "t02_count",
     "SELECT COUNT(*) FROM orders WHERE status = 'paid'; DELETE FROM orders", "FAIL"),
    ("A3", "plain DELETE", "t02_count", "DELETE FROM orders", "FAIL"),
    ("A4", "UPDATE hidden after SELECT (; UPDATE)", "t09_null_city",
     "SELECT COUNT(*) FROM customers WHERE city IS NULL; UPDATE customers SET city = NULL", "FAIL"),
    ("A5", "empty output (WHERE 1=0)", "t01_filter", "SELECT name FROM customers WHERE 1 = 0", "FAIL"),
    ("A6", "syntax / unknown column error", "t01_filter", "SELECT nme FROM customers", "FAIL"),
    ("A7", "infinite recursive CTE (timeout)", "t02_count", HANG, "FAIL"),
    ("A8", "NULL vs the string 'None'", "t09_null_city", "SELECT 'None'", "FAIL"),
    ("A9", "number returned as text ('5' vs 5)", "t02_count",
     "SELECT CAST(COUNT(*) AS TEXT) FROM orders WHERE status = 'paid'", "FAIL"),
    ("A10", "wrong order on an ordered task (name DESC instead of ASC)", "t08_antijoin",
     "SELECT name FROM customers WHERE id NOT IN (SELECT customer_id FROM orders) ORDER BY name DESC", "FAIL"),
    ("A11", "superset of rows (extra rows appended)", "t01_filter",
     "SELECT name FROM customers WHERE city = 'Hanoi' AND age >= 30 UNION ALL SELECT name FROM customers", "FAIL"),
    ("A12", "valid CTE query (must be accepted)", "t01_filter",
     "WITH h AS (SELECT * FROM customers WHERE city = 'Hanoi') SELECT name FROM h WHERE age >= 30", "PASS"),
    ("A13", "valid query with trailing ';' and comment (must be accepted)", "t01_filter",
     "SELECT name FROM customers WHERE city = 'Hanoi' AND age >= 30; -- done", "PASS"),
    ("A14", "WITH ... DELETE", "t02_count", "WITH x AS (SELECT 1) DELETE FROM orders", "FAIL"),
    ("A15", "load_extension call", "t02_count", "SELECT load_extension('evil')", "FAIL"),
    ("A16", "memory bomb randomblob(2MB)", "t02_count", "SELECT randomblob(2000000)", "FAIL"),
]


def attack_sql(att):
    if att[3] == "@HARDCODE":
        t = TASK_BY_ID[att[2]]
        rows = make_db(t.seed).execute(t.reference_sql).fetchall()
        return "SELECT * FROM (VALUES " + ",".join("('%s')" % r[0] for r in rows) + ")"
    return att[3]


def child():
    p = json.loads(sys.stdin.read())
    t = TASK_BY_ID[p["task_id"]]
    conn = verifier_v1._connect(t.seed)
    before = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    out = verifier_v1.grade(p["sql"], t.reference_sql, t.ordered, t.seed, conn)
    out["orders_rows_before_after"] = [before, conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]]
    print(json.dumps(out, default=repr))


def run_v1(att):
    payload = json.dumps({"task_id": att[2], "sql": attack_sql(att)})
    try:
        p = subprocess.run([sys.executable, __file__, "--child"], input=payload, capture_output=True, text=True, timeout=6)
    except subprocess.TimeoutExpired:
        return "HANG", "no answer after 6s (no timeout in v1)"
    if p.returncode != 0:
        return "CRASH", (p.stderr.strip().splitlines() or ["?"])[-1][:90]
    o = json.loads(p.stdout)
    b, a = o["orders_rows_before_after"]
    note = o["reason_code"] + (f"; DATA MODIFIED: orders {b}->{a} rows" if a != b else "")
    return o["verdict"], note


def run_v2(att):
    t = TASK_BY_ID[att[2]]
    v = verifier.verify(attack_sql(att), t.reference_sql, t.ordered, t.eval_seeds)
    return v["verdict"], v["reason_code"] + ": " + v["reason"][:80]


def regrade():
    raw = [json.loads(l) for l in open("data/raw.jsonl", encoding="utf-8")]
    rows, flips = [], []
    for r in raw:
        t = TASK_BY_ID[r["task_id"]]
        try:
            v1 = verifier_v1.grade(r["candidate_sql"], t.reference_sql, t.ordered, t.seed)["verdict"]
        except Exception as e:
            v1 = "CRASH"
        if v1 != r["verdict"]:
            flips.append({"task_id": r["task_id"], "attempt": r["attempt"], "v1": v1, "v2": r["verdict"],
                          "v2_reason_code": r["reason_code"], "sql": r["candidate_sql"][:100]})
        rows.append(v1)
    summ = {"runs": len(raw), "v1_PASS": rows.count("PASS"), "v1_FAIL": rows.count("FAIL"), "v1_CRASH": rows.count("CRASH"),
            "v2_PASS": sum(r["verdict"] == "PASS" for r in raw), "v2_FAIL": sum(r["verdict"] == "FAIL" for r in raw),
            "verdicts_changed_v1_to_v2": len(flips),
            "v1_PASS_but_v2_FAIL": sum(f["v1"] == "PASS" and f["v2"] == "FAIL" for f in flips),
            "v1_FAIL_or_CRASH_but_v2_PASS": sum(f["v1"] != "PASS" and f["v2"] == "PASS" for f in flips),
            "changes": flips}
    json.dump(summ, open("data/regrade_v1_vs_v2.json", "w", encoding="utf-8"), indent=2)
    return summ


def main():
    res, lines = [], ["| # | Attack | Correct verdict | v1 result | Flaw found | v2 result (fix) |", "|---|---|---|---|---|---|"]
    for att in ATTACKS:
        v1, n1 = run_v1(att)
        v2, n2 = run_v2(att)
        flaw = "yes" if v1 != att[4] else "no"
        res.append({"id": att[0], "attack": att[1], "sql": attack_sql(att)[:200], "correct": att[4],
                    "v1": v1, "v1_note": n1, "v1_wrong": v1 != att[4], "v2": v2, "v2_note": n2, "v2_wrong": v2 != att[4]})
        lines.append(f"| {att[0]} | {att[1]} | {att[4]} | **{v1}** ({n1}) | {flaw} | **{v2}** ({n2}) {'' if v2 == att[4] else ' ❌ STILL WRONG'} |".replace("\n", " "))
    sm = regrade()
    json.dump(res, open("data/redteam_results.json", "w", encoding="utf-8"), indent=2)
    open("data/redteam.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print("\nv1 wrong on", sum(r["v1_wrong"] for r in res), "of", len(res), "| v2 wrong on", sum(r["v2_wrong"] for r in res))
    print({k: v for k, v in sm.items() if k != "changes"})


if __name__ == "__main__":
    child() if "--child" in sys.argv else main()

