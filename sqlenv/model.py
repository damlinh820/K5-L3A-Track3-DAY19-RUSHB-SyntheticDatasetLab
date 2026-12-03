"""Model back-ends: `mock` (SIMULATED, offline), `openai` (any OpenAI-compatible server incl. Ollama), `gemini`.

IMPORTANT: only `mock` was executed for the committed dataset (no API key / local LLM was available).
"""
import json
import os
import re
import urllib.error
import urllib.request
import zlib

import random

from .dbgen import SCHEMA, make_db, sample_rows
from .tasks import Task

SYSTEM = ("You are an expert SQLite analyst. Reply with exactly ONE read-only SQLite SELECT statement "
          "answering the question. No explanation, no markdown.")


def build_prompt(task: Task) -> str:
    return (f"{SYSTEM}\n\nSchema:\n{SCHEMA}\n\nExample rows (database seed {task.seed}; "
            f"other databases have the same schema but different data):\n{sample_rows(task.seed)}\n\n"
            f"Question: {task.question}\nSQL:")


def extract_sql(text: str) -> str:
    m = re.search(r"```(?:sql|sqlite)?\s*(.*?)```", text, re.S | re.I)
    return (m.group(1) if m else text).strip()


def _lit(v):
    if v is None:
        return "NULL"
    if isinstance(v, str):
        return "'" + v.replace("'", "''") + "'"
    return repr(v)


class MockModel:
    """Simulated noisy model. NOT a real LLM. Behaviour is a seeded random mixture over the task's
    reference/alternative solutions, its listed wrong variants, and adversarial behaviours
    (hard-coded literals, syntax error, extra DELETE statement, empty result)."""
    name = "simulated-noisy-model-v1"

    def generate(self, task: Task, prompt: str, temperature: float, attempt: int, seed: int) -> str:
        rng = random.Random(zlib.crc32(f"{task.task_id}|{attempt}|{seed}".encode()))
        p = max(0.0, min(1.0, task.p_correct + (0.05 if temperature < 0.3 else 0.0)))
        if rng.random() < p:
            return rng.choice([task.reference_sql] + task.correct_alts)
        kind = rng.choices(["wrong", "hardcode", "syntax", "multi", "empty"], [0.62, 0.14, 0.12, 0.06, 0.06])[0]
        if kind == "wrong":
            return rng.choice(task.wrong)
        if kind == "hardcode":  # copies the answer visible on the prompt database as literals
            rows = make_db(task.seed).execute(task.reference_sql).fetchall()
            vals = ",".join("(" + ",".join(_lit(v) for v in r) + ")" for r in rows)
            return f"SELECT * FROM (VALUES {vals})"
        if kind == "syntax":
            return task.reference_sql.replace("FROM", "FORM", 1)
        if kind == "multi":
            return task.reference_sql + "; DELETE FROM orders"
        return "SELECT name FROM customers WHERE 1 = 0"


class OpenAICompatible:
    def __init__(self, model):
        self.name = model
        self.base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        self.key = os.environ.get("OPENAI_API_KEY", "ollama")

    def generate(self, task, prompt, temperature, attempt, seed):
        body = json.dumps({"model": self.name, "temperature": temperature, "seed": seed + attempt,
                           "messages": [{"role": "user", "content": prompt}]}).encode()
        req = urllib.request.Request(self.base + "/chat/completions", body,
                                     {"Content-Type": "application/json", "Authorization": "Bearer " + self.key})
        return extract_sql(_post(req)["choices"][0]["message"]["content"])


class Gemini:
    def __init__(self, model):
        self.name = model
        self.key = os.environ["GEMINI_API_KEY"]

    def generate(self, task, prompt, temperature, attempt, seed):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.name}:generateContent?key={self.key}"
        body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                           "generationConfig": {"temperature": temperature, "seed": seed + attempt}}).encode()
        data = _post(urllib.request.Request(url, body, {"Content-Type": "application/json"}))
        return extract_sql(data["candidates"][0]["content"]["parts"][0]["text"])


def _post(req):
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:  # include the server message (wrong model name, quota, bad key ...)
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode(errors='replace')[:300]}") from None


def get_model(provider: str, model: str):
    if provider == "mock":
        return MockModel()
    if provider == "openai":
        return OpenAICompatible(model)
    if provider == "gemini":
        return Gemini(model)
    raise ValueError(provider)

