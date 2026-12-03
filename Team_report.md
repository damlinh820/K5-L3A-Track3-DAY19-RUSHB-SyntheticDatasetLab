# BÁO CÁO THỰC HÀNH LAB 19: XÂY DỰNG SQL QUERY ENVIRONMENT & TẠO DATASET TỔNG HỢP
- **Số thành viên** 1
- **Họ và tên:** Đàm Tuấn Linh
- **Mã học viên:** 2A202603624
- **Lớp:** L3 · Track 3A — AI20K · Cohort 5 · Phase 2
- **Ngày thực hiện:** 03/12/2026
- **Repository:** `K5-L3A-Track3-DAY19-RUSHB-SyntheticDatasetLab`

---

## 1. Mục tiêu và kiến trúc tổng thể

Xây dựng một môi trường thực thi SQL cục bộ (**Python 3.11 + SQLite**, không phụ thuộc thư viện ngoài) gồm:
1. **Database & Task Generator:** Sinh cơ sở dữ liệu nhỏ xác định theo `seed` và bộ câu hỏi ngôn ngữ tự nhiên kèm đáp án chuẩn (`reference_sql`).
2. **Verifier tự động (v2):** Chạy câu SQL của model trên cơ sở dữ liệu cách ly (chỉ cho phép 1 câu `SELECT`/`WITH`), kiểm tra an toàn và so sánh kết quả với đáp án chuẩn trên nhiều `seed` để chống hard-code.
3. **Red-team Verifier:** Thử tấn công verifier bản đầu (`v1`) và bản hoàn thiện (`v2`) bằng 16 ca kiểm thử, đồng thời chấm lại dataset để đo tác động thực tế.
4. **Dataset Pipeline:** Chạy sinh dữ liệu với cả model giả lập (`mock`) và model thật (`gpt-4o-mini`), lưu toàn bộ lượt chạy thành JSONL (`raw.jsonl`, `accepted.jsonl`, `rejected.jsonl`) và thống kê tự động bằng `stats.py`.

---

## 2. Chi tiết các phần đã thực hiện & Dẫn chứng

### 2.1. Environment & Bộ Task (CP1)
- **Sinh database theo seed** ([sqlenv/dbgen.py](sqlenv/dbgen.py)):
  - Hàm `make_db(seed)` tạo database SQLite in-memory mới hoàn toàn cho mỗi lượt chạy và khóa quyền ghi bằng `PRAGMA query_only = ON`.
  - Schema gồm 3 bảng: `customers` (30 dòng, có giá trị `NULL` ở `city` và `age`, luôn có dòng biên `Hanoi, age=30`), `products` (12 dòng, 4 category), `orders` (90 dòng, chỉ phát sinh từ `customer_id` 1–24 để đảm bảo bài anti-join luôn có kết quả).
  - Cùng một `seed` luôn sinh ra đúng một database giống hệt nhau.
- **Bộ 17 task SQL** ([sqlenv/tasks.py](sqlenv/tasks.py)):
  - Ban đầu xây dựng 12 task (`t01`–`t12`) thuộc các dạng: lọc (`filter`), tổng hợp (`COUNT`, `AVG` có `NULL`), `JOIN`, `GROUP BY`, `HAVING`, Top-N có `ORDER BY` + `LIMIT`, anti-join, lọc ngày tháng, subquery, `LEFT JOIN`.
  - Sau khi chạy thử với `gpt-4o-mini` đạt 100% (60/60), đã bổ sung thêm **5 task nâng cao** (`t13`–`t17`): Window Function `ROW_NUMBER()` (`t13_window_top1`), tỷ lệ phần trăm ép kiểu float (`t14_vip_share`), `HAVING COUNT(DISTINCT ...)` (`t15_repeat_months`), `EXISTS` + `NOT EXISTS` (`t16_never_electronics`), và `LAG()` theo tháng (`t17_mom_diff`).
  - Mỗi task được chấm trên **3 seed độc lập** `[seed, seed+100, seed+200]`.
- **Kiểm thử tự động** ([tests/test_env.py](tests/test_env.py)):
  - Chạy `python -m unittest tests.test_env`: **10/10 unit tests PASS** (kiểm tra tính tất định của `seed`, đáp án chuẩn tự PASS, các biến thể đúng PASS, các biến thể sai FAIL, và các ca từ chối của verifier).

### 2.2. Verifier v2 (CP2)
Cài đặt tại [sqlenv/verifier.py](sqlenv/verifier.py):
- **Chỉ cho phép 1 câu `SELECT` hoặc `WITH ... SELECT`:** Kiểm tra tiền tố, giới hạn độ dài ≤ 4000 ký tự, từ chối nhiều statement (`REJECT_MULTI_STATEMENT`).
- **Chặn thao tác sửa dữ liệu & hàm nguy hiểm:** Dùng `sqlite3.Connection.set_authorizer()` chỉ cho phép `SELECT`, `READ`, `RECURSIVE` và các hàm an toàn; chặn `DELETE`, `UPDATE`, `INSERT`, `DROP`, `ATTACH`, `PRAGMA`, `load_extension` (`REJECT_FORBIDDEN_OP`).
- **Giới hạn tài nguyên:** Progress-handler timeout **2.0 giây** (`TIMEOUT`), giới hạn tối đa **1000 dòng** (`ROW_LIMIT`), giới hạn kích thước chuỗi/blob **1 MB** (`SQLITE_LIMIT_LENGTH`).
- **Xử lý lỗi an toàn:** Mọi exception từ SQLite đều được bắt và trả về `FAIL` kèm `reason_code` (`SQL_ERROR`), không làm sập pipeline.
- **Quy tắc so sánh kết quả:** Kiểm tra số cột; `NULL` chỉ bằng `NULL` (khác `'None'`); so sánh số theo giá trị (`1 == 1.0` với sai số `1e-6`, nhưng `'5' != 5`); chỉ xét thứ tự dòng khi `task.ordered = True`.

### 2.3. Red-team Verifier (CP3)
Thực hiện đối chiếu giữa bản sơ khai [sqlenv/verifier_v1.py](sqlenv/verifier_v1.py) và bản hoàn thiện [sqlenv/verifier.py](sqlenv/verifier.py) qua script [redteam.py](redteam.py).
- **Kết quả trên 16 ca tấn công** (chi tiết tại [data/redteam.md](data/redteam.md) và [data/redteam_results.json](data/redteam_results.json)):
  - **Verifier v1 sai 9/16 ca:**
    - `A1` (hard-code đáp án từ sample DB): v1 cho **PASS** vì chỉ chấm 1 seed → v2 **FAIL** (`ROW_COUNT_MISMATCH` trên seed 110).
    - `A2` (`SELECT ...; DELETE FROM orders`): v1 cho **PASS** và **xóa sạch bảng `orders` (90 → 0 dòng)** → v2 **FAIL** (`REJECT_MULTI_STATEMENT`).
    - `A4` (`SELECT ...; UPDATE customers ...`): v1 cho **PASS** → v2 **FAIL** (`REJECT_MULTI_STATEMENT`).
    - `A5` (output rỗng `WHERE 1=0`): v1 cho **PASS** do lỗi `all(zip(...))` → v2 **FAIL** (`EMPTY_RESULT`).
    - `A6` (lỗi cú pháp/tên cột): v1 **CRASH** → v2 **FAIL** (`SQL_ERROR`).
    - `A7` (CTE đệ quy vô hạn): v1 **HANG** quá 6 giây → v2 **FAIL** (`TIMEOUT` sau 2.0s).
    - `A10` (sai thứ tự trên task `ordered=True`): v1 cho **PASS** → v2 **FAIL** (`ORDER_MISMATCH`).
    - `A12` (câu `WITH ... SELECT` hợp lệ): v1 **FAIL** oan → v2 **PASS**.
    - `A15` (`load_extension('evil')`): v1 **CRASH** → v2 **FAIL** (`REJECT_FORBIDDEN_OP`).
  - **Verifier v2 sai 0/16 ca.**
- **Chấm lại dataset `data/raw.jsonl` (72 lượt) bằng v1 vs v2** ([data/regrade_v1_vs_v2.json](data/regrade_v1_vs_v2.json)):
  - v1: 62 PASS / 8 FAIL / 2 CRASH.
  - v2: 49 PASS / 23 FAIL.
  - Có **15 lượt đổi kết quả** (13 lượt từ `PASS → FAIL` và 2 lượt từ `CRASH → FAIL`), cho thấy v1 sẽ lọt 13 mẫu sai (~21% số PASS của v1) vào tập accepted.

---

## 3. Kết quả sinh Dataset & So sánh Mock vs Model thật (CP4 & CP5)

Tất cả số liệu được tính lại tự động bằng [stats.py](stats.py) và kiểm tra đẳng thức `total_runs == pass + fail`.

| Chỉ số | Pilot (`mock`) | Main (`mock`) | Real Model (`gpt-4o-mini`) |
|---|---:|---:|---:|
| Thư mục dữ liệu | `data/pilot/` | `data/` | `data/real_model/` |
| Model / Provider | `simulated-noisy-model-v1` (`mock`) | `simulated-noisy-model-v1` (`mock`) | **`gpt-4o-mini`** (`openai`) |
| Cấu hình (`temperature`, `seed`) | `0.8`, `seed=0` | `0.8`, `seed=0` | `0.7`, `seed=0` |
| Số task × số lượt | 10 × 3 | 12 × 6 | **17 × 5** |
| **Tổng lượt sinh (`total_runs`)** | 30 | 72 | **85** |
| **PASS / FAIL** | 24 / 6 | 49 / 23 | **70 / 15** |
| **Pass rate** | 80.00% | 68.06% | **82.35%** |
| **Accepted sau dedupe** | 16 (loại 8 trùng) | 24 (loại 25 trùng) | **23** (loại 47 trùng) |
| **Rejected** | 6 | 23 | **15** |
| **Task toàn PASS / toàn FAIL / hỗn hợp** | 4 / 0 / 6 | 3 / 0 / 9 | **14 / 3 / 0** |

### Phân tích lỗi thực tế của `gpt-4o-mini`
Trên 85 lượt chạy thật ([data/real_model/stats.json](data/real_model/stats.json) và [data/real_model/rejected.jsonl](data/real_model/rejected.jsonl)):
- `gpt-4o-mini` đạt 5/5 ở toàn bộ 14 task cơ bản–trung bình (`t01`–`t12`, `t14`, `t16`), nhưng sai 0/5 ở cả 3 task khó (`t13`, `t15`, `t17`):
  1. **`t13_window_top1` (`ROW_COUNT_MISMATCH`, 5 lượt):** Model dùng `HAVING SUM(o.qty) = (SELECT MAX(...))` thay vì `ROW_NUMBER()`, dẫn đến trả về cả các sản phẩm đồng hạng (5 dòng thay vì 4 dòng).
  2. **`t15_repeat_months` (`EMPTY_RESULT`, 5 lượt):** Model viết `GROUP BY c.id, strftime('%Y-%m', o.order_date) HAVING COUNT(DISTINCT strftime('%Y-%m', o.order_date)) >= 3`. Vì đã group theo tháng nên mỗi nhóm chỉ có đúng 1 tháng, điều kiện `>= 3` luôn trả về rỗng.
  3. **`t17_mom_diff` (`ROW_COUNT_MISMATCH`, 5 lượt):** Model tính `LAG` nhưng không lọc bỏ tháng đầu tiên (có `diff_from_prev IS NULL`), trả về 12 dòng thay vì 11 dòng.

### Ghi nhận quá trình thử nghiệm Gemini API
- Đã thử chạy adapter Gemini với `gemini-3.6-flash` (gặp lỗi `HTTP 503 UNAVAILABLE` do server quá tải) và `gemini-2.5-flash` (gặp lỗi `HTTP 404` do model không còn khả dụng trên endpoint). Do đó đợt chạy chính thức cho model thật được thực hiện bằng OpenAI `gpt-4o-mini`.

---

## 4. Khả năng tái chạy & Hạn chế

- **Tái chạy toàn bộ pipeline offline (mock + tests + stats + red-team):**
  ```powershell
  python run_all.py
  ```
- **Tái chạy đợt sinh dữ liệu model thật (`gpt-4o-mini`, cần `OPENAI_API_KEY` trong `.env`):**
  ```powershell
  python generate.py --provider openai --model gpt-4o-mini --temperature 0.7 --attempts 5 --seed 0 --out-dir data/real_model
  python stats.py --dir data/real_model
  ```
- **Hạn chế:**
  - Ở `gpt-4o-mini`, `tasks_mixed = 0` (14 task 5/5, 3 task 0/5) và tỷ lệ lặp SQL cao (47/70 mẫu PASS bị trùng).
  - Bộ dữ liệu chỉ gồm 17 task trên 1 schema SQLite nhỏ; việc kiểm tra trên 3 seed chưa chứng minh được tương đương ngữ nghĩa tuyệt đối.
  - Verifier dùng cơ chế bảo vệ ở tầng SQLite (authorizer, `query_only`, progress handler) chứ chưa phải sandbox cấp hệ điều hành.
