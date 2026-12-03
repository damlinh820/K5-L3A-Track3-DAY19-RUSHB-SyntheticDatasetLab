"""Deterministic generator of small SQLite databases (same seed -> identical database)."""
import datetime
import random
import sqlite3
from functools import lru_cache

SCHEMA = """CREATE TABLE customers (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  city TEXT,              -- may be NULL (unknown)
  age INTEGER,            -- may be NULL (unknown)
  vip INTEGER NOT NULL    -- 1 = VIP, 0 = normal
);
CREATE TABLE products (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  category TEXT NOT NULL, -- Electronics | Books | Home | Toys
  price REAL NOT NULL
);
CREATE TABLE orders (
  id INTEGER PRIMARY KEY,
  customer_id INTEGER NOT NULL REFERENCES customers(id),
  product_id INTEGER NOT NULL REFERENCES products(id),
  qty INTEGER NOT NULL,
  order_date TEXT NOT NULL, -- ISO 'YYYY-MM-DD', year 2024
  status TEXT NOT NULL      -- paid | shipped | cancelled | pending
);"""

FIRST = ["An", "Binh", "Chi", "Dung", "Em", "Giang", "Hoa", "Khoa", "Lan", "Minh",
         "Nam", "Oanh", "Phuc", "Quynh", "Son", "Thao", "Uyen", "Vinh"]
LAST = ["Nguyen", "Tran", "Le", "Pham", "Hoang", "Vu", "Dang", "Bui"]
CITIES = ["Hanoi", "Hue", "Danang", "Saigon", "Cantho"]
CATEGORIES = ["Electronics", "Books", "Home", "Toys"]
PRODUCT_NAMES = ["Phone", "Laptop", "Novel", "Atlas", "Lamp", "Chair", "Robot", "Puzzle",
                 "Tablet", "Comic", "Kettle", "Blocks"]
STATUSES = ["paid", "paid", "shipped", "shipped", "cancelled", "pending"]
N_CUSTOMERS, N_ORDERS = 30, 90


def _q(v):
    if v is None:
        return "NULL"
    if isinstance(v, str):
        return "'" + v.replace("'", "''") + "'"
    return repr(v)


@lru_cache(maxsize=256)
def build_script(seed: int) -> str:
    rng = random.Random(seed)
    names = rng.sample([f"{f} {l}" for f in FIRST for l in LAST], N_CUSTOMERS)
    out = [SCHEMA]
    for i, name in enumerate(names, 1):
        city = None if rng.random() < 0.25 else rng.choice(CITIES)
        age = None if rng.random() < 0.10 else rng.randint(18, 65)
        vip = 1 if rng.random() < 0.3 else 0
        if i == 1:  # boundary case guaranteed in every DB (distinguishes >= 30 from > 30)
            city, age = "Hanoi", 30
        out.append(f"INSERT INTO customers VALUES ({i},{_q(name)},{_q(city)},{_q(age)},{vip});")
    for i, pname in enumerate(PRODUCT_NAMES, 1):
        price = round(rng.uniform(5, 500), 2)
        out.append(f"INSERT INTO products VALUES ({i},{_q(pname)},{_q(CATEGORIES[(i - 1) % 4])},{price!r});")
    base = datetime.date(2024, 1, 1)
    for i in range(1, N_ORDERS + 1):
        cust = rng.randint(1, 24)  # customers 25..30 never order -> anti-join tasks are non-trivial
        prod = rng.randint(1, len(PRODUCT_NAMES))
        qty = rng.randint(1, 5)
        d = (base + datetime.timedelta(days=rng.randint(0, 365))).isoformat()
        out.append(f"INSERT INTO orders VALUES ({i},{cust},{prod},{qty},{_q(d)},{_q(rng.choice(STATUSES))});")
    return "\n".join(out)


def make_db(seed: int) -> sqlite3.Connection:
    """Fresh, isolated in-memory DB for `seed`. Read-only (PRAGMA query_only) once loaded."""
    conn = sqlite3.connect(":memory:")
    conn.executescript(build_script(seed))
    conn.commit()
    conn.execute("PRAGMA query_only = ON")
    return conn


def sample_rows(seed: int, n: int = 3) -> str:
    conn = make_db(seed)
    parts = []
    for t in ("customers", "products", "orders"):
        cur = conn.execute(f"SELECT * FROM {t} LIMIT {n}")
        cols = [c[0] for c in cur.description]
        parts.append(f"-- {t}({', '.join(cols)})\n" + "\n".join(f"-- {r}" for r in cur.fetchall()))
    conn.close()
    return "\n".join(parts)

