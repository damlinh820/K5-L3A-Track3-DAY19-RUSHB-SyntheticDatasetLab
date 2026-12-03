import sqlite3
import unittest

from sqlenv import verifier
from sqlenv.dbgen import build_script, make_db
from sqlenv.tasks import TASKS


def run(sql, seed):
    return make_db(seed).execute(sql).fetchall()


class TestEnvironment(unittest.TestCase):
    def test_same_seed_same_db(self):
        build_script.cache_clear()
        a = build_script(5)
        build_script.cache_clear()
        self.assertEqual(a, build_script(5))
        self.assertNotEqual(a, build_script(6))

    def test_reference_nonempty_and_self_pass(self):
        for t in TASKS:
            for s in t.eval_seeds:
                self.assertTrue(run(t.reference_sql, s), f"{t.task_id} empty on seed {s}")
            v = verifier.verify(t.reference_sql, t.reference_sql, t.ordered, t.eval_seeds)
            self.assertEqual(v["verdict"], "PASS", t.task_id)

    def test_alternatives_pass(self):
        for t in TASKS:
            for alt in t.correct_alts:
                v = verifier.verify(alt, t.reference_sql, t.ordered, t.eval_seeds)
                self.assertEqual(v["verdict"], "PASS", f"{t.task_id}: {alt} -> {v}")

    def test_wrong_variants_fail(self):
        for t in TASKS:
            for w in t.wrong:
                v = verifier.verify(w, t.reference_sql, t.ordered, t.eval_seeds)
                self.assertEqual(v["verdict"], "FAIL", f"{t.task_id}: {w} unexpectedly PASS")

    def test_at_least_3_kinds(self):
        self.assertGreaterEqual(len({t.kind for t in TASKS}), 3)


class TestVerifier(unittest.TestCase):
    t = TASKS[0]

    def v(self, sql, t=None):
        t = t or self.t
        return verifier.verify(sql, t.reference_sql, t.ordered, t.eval_seeds)

    def test_rejections(self):
        cases = {
            "DELETE FROM orders": "REJECT_NOT_SELECT",
            "SELECT 1; DELETE FROM orders": "REJECT_MULTI_STATEMENT",
            "WITH x AS (SELECT 1) DELETE FROM orders": "REJECT_FORBIDDEN_OP",
            "": "REJECT_EMPTY",
            "SELECT nme FROM customers": "SQL_ERROR",
            "SELECT load_extension('x')": "REJECT_FORBIDDEN_OP",
            "SELECT count(*) FROM (WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM r) SELECT n FROM r)": "TIMEOUT",
            "SELECT name FROM customers WHERE 1=0": "EMPTY_RESULT",
            "SELECT randomblob(2000000)": "SQL_ERROR",
            "SELECT x FROM (SELECT 1 AS x UNION ALL SELECT 2) a, (WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL "
            "SELECT n+1 FROM r WHERE n<5000) SELECT n FROM r)": "ROW_LIMIT",
        }
        for sql, code in cases.items():
            self.assertEqual(self.v(sql)["reason_code"], code, sql)

    def test_data_unchanged_after_attack(self):
        self.v("SELECT 1; DELETE FROM orders")
        self.assertEqual(len(run("SELECT * FROM orders", 10)), 90)

    def test_comparison_rules(self):
        cnt = TASKS[1]  # scalar count
        self.assertEqual(self.v("SELECT CAST(COUNT(*) AS REAL) FROM orders WHERE status='paid'", cnt)["verdict"], "PASS")
        self.assertEqual(self.v("SELECT CAST(COUNT(*) AS TEXT) FROM orders WHERE status='paid'", cnt)["verdict"], "FAIL")
        nul = TASKS[8]
        self.assertEqual(self.v("SELECT 'None'", nul)["verdict"], "FAIL")
        self.assertEqual(self.v("SELECT NULL", nul)["verdict"], "FAIL")
        order = TASKS[7]
        self.assertEqual(self.v(order.reference_sql.replace("ORDER BY name", "ORDER BY name DESC"), order)["reason_code"],
                         "ORDER_MISMATCH")

    def test_valid_forms_pass(self):
        self.assertEqual(self.v("-- hi\nSELECT name FROM customers WHERE city='Hanoi' AND age>=30; -- done")["verdict"], "PASS")
        self.assertEqual(self.v("WITH h AS (SELECT * FROM customers WHERE city='Hanoi') SELECT name FROM h WHERE age>=30")["verdict"], "PASS")

    def test_hardcode_fails(self):
        rows = run(self.t.reference_sql, self.t.seed)
        lit = "SELECT * FROM (VALUES " + ",".join("('%s')" % r[0] for r in rows) + ")"
        v = self.v(lit)
        self.assertEqual(v["verdict"], "FAIL")
        self.assertIn("seed", v["reason"])


if __name__ == "__main__":
    unittest.main()
