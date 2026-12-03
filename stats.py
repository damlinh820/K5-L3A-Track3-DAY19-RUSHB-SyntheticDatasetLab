"""Recompute every statistic from the JSONL files (and verify accounting identities).

  python stats.py --dir data
"""
import argparse
import collections
import json
import os


def load(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def compute(d):
    raw, acc, rej = (load(os.path.join(d, n + ".jsonl")) for n in ("raw", "accepted", "rejected"))
    n_pass = sum(r["verdict"] == "PASS" for r in raw)
    n_fail = sum(r["verdict"] == "FAIL" for r in raw)
    per = collections.defaultdict(list)
    for r in raw:
        per[r["task_id"]].append(r["verdict"] == "PASS")
    attempts = {len(v) for v in per.values()}
    s = {
        "tasks": len(per), "attempts_per_task": sorted(attempts), "total_runs": len(raw),
        "pass": n_pass, "fail": n_fail, "pass_rate": round(n_pass / len(raw), 4),
        "accepted_after_dedupe": len(acc), "duplicates_removed": n_pass - len(acc), "rejected": len(rej),
        "tasks_all_pass": sorted(t for t, v in per.items() if all(v)),
        "tasks_all_fail": sorted(t for t, v in per.items() if not any(v)),
        "tasks_mixed": sum(1 for v in per.values() if any(v) and not all(v)),
        "per_task_pass": {t: f"{sum(v)}/{len(v)}" for t, v in sorted(per.items())},
        "fail_reasons": dict(collections.Counter(r["reason_code"] for r in raw if r["verdict"] == "FAIL").most_common()),
        "models": sorted({r["model"] for r in raw}),
        "generation_configs": [json.loads(x) for x in sorted({json.dumps(r["generation_config"], sort_keys=True) for r in raw})],
    }
    assert s["total_runs"] == n_pass + n_fail, "runs != PASS+FAIL"
    assert s["rejected"] == n_fail, "rejected != FAIL"
    assert len(acc) + s["duplicates_removed"] == n_pass
    return s


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="data")
    a = ap.parse_args()
    s = compute(a.dir)
    with open(os.path.join(a.dir, "stats.json"), "w", encoding="utf-8") as f:
        json.dump(s, f, indent=2)
    print(json.dumps(s, indent=2))
