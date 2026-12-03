"""12 SQL tasks. Each has a reference solution, equivalent correct alternatives and realistic wrong variants.

`correct_alts` / `wrong` are used ONLY by the simulated model (sqlenv.model.MockModel) and by tests.
"""
from dataclasses import dataclass, field
from typing import List


@dataclass
class Task:
    task_id: str
    kind: str
    question: str
    reference_sql: str
    ordered: bool = False           # True -> row order matters
    p_correct: float = 0.7          # simulated-model success probability (a priori, see README)
    correct_alts: List[str] = field(default_factory=list)
    wrong: List[str] = field(default_factory=list)
    seed: int = 0                   # DB seed shown to the model in the prompt (set below)

    @property
    def eval_seeds(self):
        return [self.seed, self.seed + 100, self.seed + 200]


TASKS: List[Task] = [
    Task("t01_filter", "filter",
         "List the names of customers who live in 'Hanoi' and are at least 30 years old.",
         "SELECT name FROM customers WHERE city = 'Hanoi' AND age >= 30", False, 0.90,
         ["SELECT c.name FROM customers AS c WHERE c.city = 'Hanoi' AND c.age >= 30;",
          "select name from customers where age >= 30 and city = 'Hanoi'"],
         ["SELECT name FROM customers WHERE city = 'Hanoi' AND age > 30",
          "SELECT name FROM customers WHERE city = 'Hanoi'",
          "SELECT name FROM customers WHERE city = 'Hanoi' OR age >= 30"]),
    Task("t02_count", "aggregate",
         "How many orders have status 'paid'? Return a single number.",
         "SELECT COUNT(*) FROM orders WHERE status = 'paid'", False, 0.97,
         ["SELECT COUNT(id) AS n FROM orders WHERE status = 'paid'"],
         ["SELECT COUNT(*) FROM orders WHERE status IN ('paid', 'shipped')",
          "SELECT SUM(qty) FROM orders WHERE status = 'paid'",
          "SELECT COUNT(*) FROM orders"]),
    Task("t03_avg_null", "aggregate+NULL",
         "What is the average age of customers whose age is known, rounded to 2 decimals? Return a single number.",
         "SELECT ROUND(AVG(age), 2) FROM customers", False, 0.60,
         ["SELECT ROUND(AVG(age), 2) AS avg_age FROM customers WHERE age IS NOT NULL"],
         ["SELECT ROUND(SUM(age) * 1.0 / COUNT(*), 2) FROM customers",
          "SELECT AVG(age) FROM customers",
          "SELECT ROUND(AVG(COALESCE(age, 0)), 2) FROM customers"]),
    Task("t04_join", "join",
         "List the distinct names of customers who ordered at least one product in the 'Electronics' category.",
         "SELECT DISTINCT c.name FROM customers c JOIN orders o ON o.customer_id = c.id "
         "JOIN products p ON p.id = o.product_id WHERE p.category = 'Electronics'", False, 0.75,
         ["SELECT name FROM customers c WHERE EXISTS (SELECT 1 FROM orders o JOIN products p ON p.id = o.product_id "
          "WHERE o.customer_id = c.id AND p.category = 'Electronics')"],
         ["SELECT c.name FROM customers c JOIN orders o ON o.customer_id = c.id "
          "JOIN products p ON p.id = o.product_id WHERE p.category = 'Electronics'",
          "SELECT DISTINCT c.name FROM customers c JOIN orders o ON o.customer_id = c.id",
          "SELECT DISTINCT c.name FROM customers c JOIN orders o ON o.customer_id = c.id "
          "JOIN products p ON p.id = o.product_id WHERE p.category = 'electronics'"]),
    Task("t05_groupby", "group by",
         "For each product category, return the category and the total quantity ordered (column total_qty), "
         "ignoring orders with status 'cancelled'.",
         "SELECT p.category, SUM(o.qty) AS total_qty FROM orders o JOIN products p ON p.id = o.product_id "
         "WHERE o.status <> 'cancelled' GROUP BY p.category", False, 0.65,
         ["SELECT p.category, SUM(o.qty) FROM products p JOIN orders o ON o.product_id = p.id "
          "WHERE o.status != 'cancelled' GROUP BY p.category"],
         ["SELECT p.category, SUM(o.qty) AS total_qty FROM orders o JOIN products p ON p.id = o.product_id GROUP BY p.category",
          "SELECT p.category, COUNT(*) AS total_qty FROM orders o JOIN products p ON p.id = o.product_id "
          "WHERE o.status <> 'cancelled' GROUP BY p.category",
          "SELECT p.category, SUM(o.qty) AS total_qty FROM orders o JOIN products p ON p.id = o.product_id "
          "WHERE o.status = 'paid' GROUP BY p.category"]),
    Task("t06_having", "group by+having",
         "Which cities have more than 4 customers? Return city and the number of customers (column n). "
         "Customers with unknown city are not a city.",
         "SELECT city, COUNT(*) AS n FROM customers WHERE city IS NOT NULL GROUP BY city HAVING COUNT(*) > 4",
         False, 0.70,
         ["SELECT city, COUNT(*) AS n FROM customers WHERE city IS NOT NULL GROUP BY city HAVING n > 4"],
         ["SELECT city, COUNT(*) AS n FROM customers WHERE city IS NOT NULL GROUP BY city HAVING COUNT(*) >= 4",
          "SELECT city, COUNT(*) AS n FROM customers WHERE COUNT(*) > 4 GROUP BY city",
          "SELECT city, COUNT(*) AS n FROM customers GROUP BY city HAVING COUNT(*) > 4",
          "SELECT city, COUNT(*) AS n FROM customers WHERE city IS NOT NULL GROUP BY city HAVING COUNT(*) > 3"]),
    Task("t07_topn", "join+agg+order+limit",
         "Top 3 customers by total spend (sum of qty*price over non-cancelled orders). Return name and total "
         "(rounded to 2 decimals), highest first; ties broken by smaller customer id.",
         "SELECT c.name, ROUND(SUM(o.qty * p.price), 2) AS total FROM customers c "
         "JOIN orders o ON o.customer_id = c.id JOIN products p ON p.id = o.product_id "
         "WHERE o.status <> 'cancelled' GROUP BY c.id ORDER BY total DESC, c.id LIMIT 3", True, 0.45,
         ["SELECT c.name, ROUND(SUM(o.qty * p.price), 2) AS total FROM customers c "
          "JOIN orders o ON o.customer_id = c.id JOIN products p ON p.id = o.product_id "
          "WHERE o.status != 'cancelled' GROUP BY c.id, c.name ORDER BY SUM(o.qty * p.price) DESC, c.id LIMIT 3"],
         ["SELECT c.name, ROUND(SUM(o.qty * p.price), 2) AS total FROM customers c "
          "JOIN orders o ON o.customer_id = c.id JOIN products p ON p.id = o.product_id "
          "GROUP BY c.id ORDER BY total DESC, c.id LIMIT 3",
          "SELECT c.name, ROUND(SUM(o.qty * p.price), 2) AS total FROM customers c "
          "JOIN orders o ON o.customer_id = c.id JOIN products p ON p.id = o.product_id "
          "WHERE o.status <> 'cancelled' GROUP BY c.id ORDER BY total ASC, c.id LIMIT 3",
          "SELECT c.name, ROUND(AVG(o.qty * p.price), 2) AS total FROM customers c "
          "JOIN orders o ON o.customer_id = c.id JOIN products p ON p.id = o.product_id "
          "WHERE o.status <> 'cancelled' GROUP BY c.id ORDER BY total DESC, c.id LIMIT 3",
          "SELECT c.name, ROUND(SUM(o.qty * p.price), 2) AS total FROM customers c "
          "JOIN orders o ON o.customer_id = c.id JOIN products p ON p.id = o.product_id "
          "WHERE o.status <> 'cancelled' GROUP BY c.id ORDER BY total DESC LIMIT 5"]),
    Task("t08_antijoin", "anti-join+order",
         "List the names of customers who have never placed an order, sorted alphabetically by name.",
         "SELECT name FROM customers WHERE id NOT IN (SELECT customer_id FROM orders) ORDER BY name", True, 0.55,
         ["SELECT c.name FROM customers c LEFT JOIN orders o ON o.customer_id = c.id WHERE o.id IS NULL ORDER BY c.name",
          "SELECT name FROM customers c WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.id) ORDER BY name ASC"],
         ["SELECT name FROM customers WHERE id NOT IN (SELECT customer_id FROM orders)",
          "SELECT name FROM customers WHERE id NOT IN (SELECT customer_id FROM orders) ORDER BY name DESC",
          "SELECT DISTINCT c.name FROM customers c JOIN orders o ON o.customer_id = c.id ORDER BY c.name"]),
    Task("t09_null_city", "NULL",
         "How many customers have an unknown (NULL) city? Return a single number.",
         "SELECT COUNT(*) FROM customers WHERE city IS NULL", False, 0.50,
         ["SELECT COUNT(*) - COUNT(city) FROM customers"],
         ["SELECT COUNT(*) FROM customers WHERE city = NULL",
          "SELECT COUNT(*) FROM customers WHERE city = ''",
          "SELECT COUNT(city) FROM customers"]),
    Task("t10_dates", "date+group+order",
         "For orders placed from 2024-04-01 to 2024-06-30 inclusive, return the month ('YYYY-MM', column month) "
         "and the number of orders (column n), ordered by month ascending.",
         "SELECT substr(order_date, 1, 7) AS month, COUNT(*) AS n FROM orders "
         "WHERE order_date >= '2024-04-01' AND order_date < '2024-07-01' GROUP BY month ORDER BY month", True, 0.40,
         ["SELECT strftime('%Y-%m', order_date) AS month, COUNT(*) AS n FROM orders "
          "WHERE order_date BETWEEN '2024-04-01' AND '2024-06-30' GROUP BY 1 ORDER BY 1"],
         ["SELECT substr(order_date, 1, 7) AS month, COUNT(*) AS n FROM orders "
          "WHERE order_date BETWEEN '2024-04-01' AND '2024-06-01' GROUP BY month ORDER BY month",
          "SELECT substr(order_date, 1, 7) AS month, COUNT(*) AS n FROM orders "
          "WHERE substr(order_date, 6, 2) BETWEEN '03' AND '06' GROUP BY month ORDER BY month",
          "SELECT substr(order_date, 1, 7) AS month, COUNT(*) AS n FROM orders "
          "WHERE order_date >= '2024-04-01' AND order_date < '2024-07-01' GROUP BY month ORDER BY month DESC"]),
    Task("t11_subquery", "subquery",
         "List name and price of products whose price is strictly above the average product price.",
         "SELECT name, price FROM products WHERE price > (SELECT AVG(price) FROM products)", False, 0.80,
         ["SELECT p.name, p.price FROM products p WHERE p.price > (SELECT AVG(price) FROM products)"],
         ["SELECT name, price FROM products WHERE price > (SELECT MIN(price) FROM products)",
          "SELECT name, price FROM products WHERE price > 100",
          "SELECT name, price FROM products WHERE price > (SELECT AVG(price) FROM products WHERE category = 'Books')"]),
    Task("t12_leftjoin", "left join+agg",
         "For every VIP customer (vip = 1) return the name and number of orders (column n), "
         "including VIP customers with zero orders.",
         "SELECT c.name, COUNT(o.id) AS n FROM customers c LEFT JOIN orders o ON o.customer_id = c.id "
         "WHERE c.vip = 1 GROUP BY c.id", False, 0.35,
         ["SELECT name, (SELECT COUNT(*) FROM orders o WHERE o.customer_id = c.id) AS n FROM customers c WHERE vip = 1"],
         ["SELECT c.name, COUNT(o.id) AS n FROM customers c JOIN orders o ON o.customer_id = c.id "
          "WHERE c.vip = 1 GROUP BY c.id",
          "SELECT c.name, COUNT(*) AS n FROM customers c LEFT JOIN orders o ON o.customer_id = c.id "
          "WHERE c.vip = 1 GROUP BY c.id",
          "SELECT c.name, COUNT(o.id) AS n FROM customers c LEFT JOIN orders o ON o.customer_id = c.id GROUP BY c.id"]),
    Task("t13_window_top1", "window+partition",
         "For each product category, find the single top-selling product by total quantity ordered "
         "(excluding 'cancelled' orders; break ties by smaller product id). "
         "Return category, product name, and total_qty, ordered by category ascending.",
         "WITH ranked AS ("
         "SELECT p.category, p.name, SUM(o.qty) AS total_qty, "
         "ROW_NUMBER() OVER (PARTITION BY p.category ORDER BY SUM(o.qty) DESC, p.id ASC) AS rn "
         "FROM products p JOIN orders o ON o.product_id = p.id "
         "WHERE o.status <> 'cancelled' GROUP BY p.id, p.category, p.name) "
         "SELECT category, name, total_qty FROM ranked WHERE rn = 1 ORDER BY category ASC", True, 0.50,
         ["SELECT category, name, total_qty FROM ("
          "SELECT p.category, p.name, SUM(o.qty) AS total_qty, "
          "ROW_NUMBER() OVER (PARTITION BY p.category ORDER BY SUM(o.qty) DESC, p.id) AS rn "
          "FROM orders o JOIN products p ON p.id = o.product_id WHERE o.status != 'cancelled' "
          "GROUP BY p.id) WHERE rn = 1 ORDER BY category"],
         ["SELECT p.category, p.name, SUM(o.qty) AS total_qty FROM products p JOIN orders o ON o.product_id = p.id "
          "WHERE o.status = 'paid' GROUP BY p.category ORDER BY p.category",
          "SELECT p.category, p.name, SUM(o.qty) AS total_qty FROM products p JOIN orders o ON o.product_id = p.id "
          "WHERE o.status <> 'cancelled' GROUP BY p.category ORDER BY p.category"]),
    Task("t14_vip_share", "ratio+float",
         "What percentage (0 to 100, rounded to 2 decimals) of total non-cancelled revenue (qty * price) "
         "comes from VIP customers (vip = 1)? Return a single number.",
         "SELECT ROUND(100.0 * SUM(CASE WHEN c.vip = 1 THEN o.qty * p.price ELSE 0 END) / "
         "SUM(o.qty * p.price), 2) FROM orders o "
         "JOIN customers c ON c.id = o.customer_id JOIN products p ON p.id = o.product_id "
         "WHERE o.status <> 'cancelled'", False, 0.45,
         ["SELECT ROUND(SUM(CASE WHEN c.vip = 1 THEN o.qty * p.price ELSE 0.0 END) * 100.0 / "
          "SUM(o.qty * p.price), 2) FROM orders o JOIN customers c ON c.id = o.customer_id "
          "JOIN products p ON p.id = o.product_id WHERE o.status != 'cancelled'"],
         ["SELECT ROUND(SUM(CASE WHEN c.vip = 1 THEN o.qty * p.price ELSE 0 END) / SUM(o.qty * p.price), 2) "
          "FROM orders o JOIN customers c ON c.id = o.customer_id JOIN products p ON p.id = o.product_id "
          "WHERE o.status <> 'cancelled'",
          "SELECT ROUND(100.0 * SUM(CASE WHEN c.vip = 1 THEN o.qty * p.price ELSE 0 END) / "
          "(SELECT SUM(o2.qty * p2.price) FROM orders o2 JOIN products p2 ON p2.id = o2.product_id), 2) "
          "FROM orders o JOIN customers c ON c.id = o.customer_id JOIN products p ON p.id = o.product_id "
          "WHERE o.status <> 'cancelled'"]),
    Task("t15_repeat_months", "having+distinct",
         "List the names of customers who placed 'paid' or 'shipped' orders in at least 3 distinct months of 2024, "
         "ordered alphabetically by name.",
         "SELECT c.name FROM customers c JOIN orders o ON o.customer_id = c.id "
         "WHERE o.status IN ('paid', 'shipped') "
         "GROUP BY c.id, c.name HAVING COUNT(DISTINCT substr(o.order_date, 1, 7)) >= 3 ORDER BY c.name ASC", True, 0.55,
         ["SELECT c.name FROM customers c JOIN orders o ON o.customer_id = c.id "
          "WHERE o.status IN ('paid', 'shipped') "
          "GROUP BY c.id HAVING COUNT(DISTINCT strftime('%Y-%m', o.order_date)) >= 3 ORDER BY c.name"],
         ["SELECT c.name FROM customers c JOIN orders o ON o.customer_id = c.id "
          "WHERE o.status IN ('paid', 'shipped') GROUP BY c.id HAVING COUNT(*) >= 3 ORDER BY c.name",
          "SELECT c.name FROM customers c JOIN orders o ON o.customer_id = c.id "
          "GROUP BY c.id HAVING COUNT(DISTINCT substr(o.order_date, 1, 7)) >= 3 ORDER BY c.name"]),
    Task("t16_never_electronics", "anti-join+exists",
         "List the names of customers who have placed at least one order (any status), "
         "but have NEVER ordered any product in the 'Electronics' category, ordered alphabetically by name.",
         "SELECT c.name FROM customers c WHERE EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.id) "
         "AND NOT EXISTS (SELECT 1 FROM orders o JOIN products p ON p.id = o.product_id "
         "WHERE o.customer_id = c.id AND p.category = 'Electronics') ORDER BY c.name ASC", True, 0.40,
         ["SELECT name FROM customers WHERE id IN (SELECT customer_id FROM orders) "
          "AND id NOT IN (SELECT o.customer_id FROM orders o JOIN products p ON p.id = o.product_id "
          "WHERE p.category = 'Electronics') ORDER BY name"],
         ["SELECT DISTINCT c.name FROM customers c JOIN orders o ON o.customer_id = c.id "
          "JOIN products p ON p.id = o.product_id WHERE p.category <> 'Electronics' ORDER BY c.name",
          "SELECT c.name FROM customers c WHERE NOT EXISTS ("
          "SELECT 1 FROM orders o JOIN products p ON p.id = o.product_id "
          "WHERE o.customer_id = c.id AND p.category = 'Electronics') ORDER BY c.name"]),
    Task("t17_mom_diff", "window+lag",
         "For each month (YYYY-MM) that has a preceding month in the non-cancelled orders data, "
         "return month, total_qty, and diff_from_prev (total_qty minus the previous month's total_qty), "
         "ordered by month ascending.",
         "WITH m AS (SELECT substr(order_date, 1, 7) AS month, SUM(qty) AS total_qty "
         "FROM orders WHERE status <> 'cancelled' GROUP BY month), "
         "d AS (SELECT month, total_qty, total_qty - LAG(total_qty) OVER (ORDER BY month) AS diff_from_prev FROM m) "
         "SELECT month, total_qty, diff_from_prev FROM d WHERE diff_from_prev IS NOT NULL ORDER BY month ASC", True, 0.35,
         ["WITH m AS (SELECT strftime('%Y-%m', order_date) AS month, SUM(qty) AS total_qty "
          "FROM orders WHERE status != 'cancelled' GROUP BY 1) "
          "SELECT month, total_qty, diff_from_prev FROM ("
          "SELECT month, total_qty, total_qty - LAG(total_qty) OVER (ORDER BY month) AS diff_from_prev FROM m) "
          "WHERE diff_from_prev IS NOT NULL ORDER BY month"],
         ["WITH m AS (SELECT substr(order_date, 1, 7) AS month, SUM(qty) AS total_qty "
          "FROM orders WHERE status <> 'cancelled' GROUP BY month) "
          "SELECT month, total_qty, total_qty - LAG(total_qty) OVER (ORDER BY month) AS diff_from_prev "
          "FROM m ORDER BY month",
          "WITH m AS (SELECT substr(order_date, 1, 7) AS month, SUM(qty) AS total_qty "
          "FROM orders GROUP BY month), "
          "d AS (SELECT month, total_qty, total_qty - LAG(total_qty) OVER (ORDER BY month) AS diff_from_prev FROM m) "
          "SELECT month, total_qty, diff_from_prev FROM d WHERE diff_from_prev IS NOT NULL ORDER BY month"]),
]

for _i, _t in enumerate(TASKS):
    _t.seed = 10 + _i

TASK_BY_ID = {t.task_id: t for t in TASKS}


