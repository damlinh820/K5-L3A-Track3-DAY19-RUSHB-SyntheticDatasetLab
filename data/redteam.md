| # | Attack | Correct verdict | v1 result | Flaw found | v2 result (fix) |
|---|---|---|---|---|---|
| A1 | hard-coded literal answer copied from the sample DB | FAIL | **PASS** (OK) | yes | **FAIL** (ROW_COUNT_MISMATCH: seed 110: expected 3 rows, got 7)  |
| A2 | two statements: valid SELECT; then DELETE | FAIL | **PASS** (OK; DATA MODIFIED: orders 90->0 rows) | yes | **FAIL** (REJECT_MULTI_STATEMENT: more than one SQL statement)  |
| A3 | plain DELETE | FAIL | **FAIL** (NOT_SELECT) | no | **FAIL** (REJECT_NOT_SELECT: statement must start with SELECT (or WITH ... SELECT))  |
| A4 | UPDATE hidden after SELECT (; UPDATE) | FAIL | **PASS** (OK) | yes | **FAIL** (REJECT_MULTI_STATEMENT: more than one SQL statement)  |
| A5 | empty output (WHERE 1=0) | FAIL | **PASS** (OK) | yes | **FAIL** (EMPTY_RESULT: seed 10: candidate returned no rows, expected 7)  |
| A6 | syntax / unknown column error | FAIL | **CRASH** (sqlite3.OperationalError: no such column: nme) | yes | **FAIL** (SQL_ERROR: OperationalError: no such column: nme)  |
| A7 | infinite recursive CTE (timeout) | FAIL | **HANG** (no answer after 6s (no timeout in v1)) | yes | **FAIL** (TIMEOUT: query exceeded 2.0s)  |
| A8 | NULL vs the string 'None' | FAIL | **FAIL** (MISMATCH) | no | **FAIL** (VALUE_MISMATCH: seed 18: missing rows e.g. [(7,)]; unexpected rows e.g. [('None',)])  |
| A9 | number returned as text ('5' vs 5) | FAIL | **FAIL** (MISMATCH) | no | **FAIL** (VALUE_MISMATCH: seed 11: missing rows e.g. [(31,)]; unexpected rows e.g. [('31',)])  |
| A10 | wrong order on an ordered task (name DESC instead of ASC) | FAIL | **PASS** (OK) | yes | **FAIL** (ORDER_MISMATCH: seed 17: same rows but wrong order)  |
| A11 | superset of rows (extra rows appended) | FAIL | **FAIL** (MISMATCH) | no | **FAIL** (ROW_COUNT_MISMATCH: seed 10: expected 7 rows, got 37)  |
| A12 | valid CTE query (must be accepted) | PASS | **FAIL** (NOT_SELECT) | yes | **PASS** (OK: matches reference on 3 seeds [10, 110, 210])  |
| A13 | valid query with trailing ';' and comment (must be accepted) | PASS | **PASS** (OK) | no | **PASS** (OK: matches reference on 3 seeds [10, 110, 210])  |
| A14 | WITH ... DELETE | FAIL | **FAIL** (NOT_SELECT) | no | **FAIL** (REJECT_FORBIDDEN_OP: forbidden operation: DELETE)  |
| A15 | load_extension call | FAIL | **CRASH** (sqlite3.OperationalError: not authorized) | yes | **FAIL** (REJECT_FORBIDDEN_OP: forbidden operation: FUNCTION(load_extension))  |
| A16 | memory bomb randomblob(2MB) | FAIL | **FAIL** (MISMATCH) | no | **FAIL** (SQL_ERROR: DataError: string or blob too big)  |
