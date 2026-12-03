# SQL Query Environment — LAB 19

**Học viên:** Đàm Tuấn Linh (`2A202603624`) · L3 · Track 3A — AI20K · Cohort 5 · Phase 2

## 1. Làm gì & Cách chạy
Môi trường Python + SQLite sinh database theo `seed` ([sqlenv/dbgen.py](sqlenv/dbgen.py)) và 17 task SQL ([sqlenv/tasks.py](sqlenv/tasks.py)), cho model viết `SELECT`, chấm tự động bằng verifier và lưu JSONL (`raw`, `accepted`, `rejected`).

```powershell
python run_all.py   # chạy unit tests + pilot + main (mock) + stats + redteam
python generate.py --provider openai --model gpt-4o-mini --temperature 0.7 --attempts 5 --seed 0 --out-dir data/real_model
python stats.py --dir data/real_model
```

## 2. Verifier kiểm gì ([sqlenv/verifier.py](sqlenv/verifier.py))
- Chỉ cho phép **1 câu `SELECT`/`WITH`**, ≤ 4000 ký tự, từ chối multi-statement (`REJECT_MULTI_STATEMENT`).
- Cô lập hoàn toàn: mỗi lượt mở DB in-memory mới, `PRAGMA query_only=ON`, SQLite authorizer chặn `DELETE/UPDATE/INSERT/DROP/ATTACH/PRAGMA/load_extension`, timeout 2s, giới hạn 1000 dòng và 1 MB. Mọi lỗi → `FAIL`.
- So sánh theo kiểu (`NULL` chỉ bằng `NULL`, `'5' != 5`, `1 == 1.0` sai số `1e-6`), xét thứ tự khi `ordered=True`, và **phải khớp trên cả 3 seed** `[s, s+100, s+200]`.

## 3. Số liệu ([data/stats.json](data/stats.json), [data/real_model/stats.json](data/real_model/stats.json))

| | Pilot (`mock`) | Main (`mock`) | Real (`gpt-4o-mini`) |
|---|---:|---:|---:|
| Tasks × lượt | 10 × 3 | 12 × 6 | **17 × 5** |
| Tổng lượt (`PASS + FAIL`) | 30 | 72 | **85** |
| PASS / FAIL (Pass rate) | 24 / 6 (80.0%) | 49 / 23 (68.06%) | **70 / 15 (82.35%)** |
| Accepted sau dedupe | 16 (bỏ 8 trùng) | 24 (bỏ 25 trùng) | **23** (bỏ 47 trùng) |
| Task all-PASS / all-FAIL / mixed | 4 / 0 / 6 | 3 / 0 / 9 | **14 / 3 / 0** |

**Mẫu bị loại tiêu biểu (`gpt-4o-mini`, `data/real_model/rejected.jsonl`):**
- `t13_window_top1` (`ROW_COUNT_MISMATCH`, 5/5): dùng `HAVING SUM(qty) = (SELECT MAX(...))` thay vì `ROW_NUMBER()`, trả về 5 dòng thay vì 4 khi có đồng hạng.
- `t15_repeat_months` (`EMPTY_RESULT`, 5/5): `GROUP BY c.id, strftime('%Y-%m', order_date)` trước `HAVING COUNT(DISTINCT ...) >= 3` nên luôn rỗng.
- `t17_mom_diff` (`ROW_COUNT_MISMATCH`, 5/5): giữ lại cả tháng đầu tiên có `LAG` là `NULL` (12 dòng thay vì 11).

## 4. Đã thử lừa verifier ([redteam.py](redteam.py), [data/redteam.md](data/redteam.md))
Thử 16 ca tấn công lên **v1** (sơ khai) và **v2** (hiện tại):
- **v1 sai 9/16 ca:** lọt hard-code 1 seed (`A1`), cho `SELECT ...; DELETE` xóa sạch bảng `orders` 90→0 dòng (`A2`), lọt `WHERE 1=0` (`A5`), `CRASH` khi lỗi cú pháp/hàm cấm (`A6`, `A15`), `HANG` khi đệ quy vô hạn (`A7`), bỏ qua thứ tự (`A10`), từ chối oan `WITH` (`A12`). **v2 sai 0/16 ca.**
- Chấm lại `data/raw.jsonl` (72 lượt): **15 lượt đổi kết quả** (13 `PASS → FAIL`, 2 `CRASH → FAIL`), chứng tỏ v1 sẽ lọt 13 mẫu sai vào tập accepted.

## 5. Còn thiếu gì (Giới hạn)
- `gpt-4o-mini` có `tasks_mixed = 0` (14 task dễ đạt 5/5, 3 task khó sai 5/5) và lặp SQL nhiều (47/70 mẫu trùng).
- Adapter Gemini chưa hoàn tất chạy thật do lỗi server/endpoint (`gemini-3.6-flash` HTTP 503, `gemini-2.5-flash` HTTP 404).
- Chỉ có 17 task trên 1 schema SQLite nhỏ; 3 seed chưa chứng minh tương đương ngữ nghĩa tuyệt đối; verifier bảo vệ ở tầng SQLite chứ chưa phải OS sandbox.
