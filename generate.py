"""Generate dataset: every task x N attempts -> model -> verifier v2 -> raw / accepted / rejected JSONL + stats.

  python generate.py --provider mock --attempts 6 --temperature 0.8 --seed 0 --out-dir data
"""
import argparse
import json
import os
import re
import time

from sqlenv import verifier
from sqlenv.model import build_prompt, get_model
from sqlenv.tasks import TASKS


def normalize_sql(sql: str) -> str:
    """Canonical form for dedupe: strip comments, trailing ';', collapse whitespace, lowercase outside quotes."""
    s = re.sub(r"--[^\n]*|/\*.*?\*/", " ", sql, flags=re.S)
    parts = re.split(r"('(?:[^']|'')*')", s)
    s = "".join(p if p.startswith("'") else p.lower() for p in parts)
    return re.sub(r"\s+", " ", s).strip().rstrip(";").strip()


def load_env(path=".env"):
    """Minimal .env loader (KEY=VALUE, # comments); real environment variables take precedence."""
    if os.path.exists(path):
        for line in open(path, encoding="utf-8-sig"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip(chr(34)).strip(chr(39)))


def main():
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default=os.environ.get("LLM_PROVIDER", "mock"), choices=["mock", "openai", "gemini"])
    ap.add_argument("--model", default=os.environ.get("LLM_MODEL", "simulated"))
    ap.add_argument("--temperature", type=float, default=0.8)
    ap.add_argument("--attempts", type=int, default=6)
    ap.add_argument("--n-tasks", type=int, default=len(TASKS))
    ap.add_argument("--seed", type=int, default=0, help="sampling seed for the model")
    ap.add_argument("--out-dir", default="data")
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    model = get_model(a.provider, a.model)
    cfg = {"provider": a.provider, "temperature": a.temperature, "sampling_seed": a.seed}
    raw = []
    for task in TASKS[: a.n_tasks]:
        prompt = build_prompt(task)
        for k in range(a.attempts):
            try:
                cand = model.generate(task, prompt, a.temperature, k, a.seed)
            except Exception as e:  # API failure -> recorded as FAIL, pipeline continues
                cand = ""
                v = dict(verdict="FAIL", reason_code="MODEL_ERROR", reason=f"{type(e).__name__}: {e}",
                         result=[], seeds_checked=0)
            else:
                v = verifier.verify(cand, task.reference_sql, task.ordered, task.eval_seeds)
            raw.append({
                "task_id": task.task_id, "seed": task.seed, "eval_seeds": task.eval_seeds, "attempt": k,
                "prompt": prompt, "model": model.name, "generation_config": cfg,
                "candidate_sql": cand, "reference_sql": task.reference_sql, "ordered": task.ordered,
                "verdict": v["verdict"], "reason_code": v["reason_code"], "reason": v["reason"],
                "result": v["result"], "verifier_version": verifier.VERSION,
            })
    seen, accepted, rejected = set(), [], []
    for r in raw:
        if r["verdict"] == "PASS":
            key = (r["task_id"], normalize_sql(r["candidate_sql"]))
            if key in seen:
                continue
            seen.add(key)
            accepted.append(r)
        else:
            rejected.append(r)
    for name, rows in (("raw", raw), ("accepted", accepted), ("rejected", rejected)):
        with open(os.path.join(a.out_dir, f"{name}.jsonl"), "w", encoding="utf-8", newline="\n") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"raw={len(raw)} accepted(after dedupe)={len(accepted)} rejected={len(rejected)} -> {a.out_dir}")


if __name__ == "__main__":
    main()

