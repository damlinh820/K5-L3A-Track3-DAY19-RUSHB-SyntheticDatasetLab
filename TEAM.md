# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): `RUSHB`
- Lớp: `L3A`
- Nơi nộp (repo, notebook hoặc thư mục; hình thức tự do, miễn người khác mở ra và hiểu được): `K5-L3A-Track3-DAY19-RUSHB-SyntheticDatasetLab`
- Task nhóm chọn: SQL Query Environment (Python + SQLite, 17 task `SELECT` trên 3 bảng `customers`, `products`, `orders`)

## Thành viên

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Đàm Tuấn Linh | 2A202603624 | Environment + Verifier + Dataset và README |

## Cá nhân

## DamTuanLinh-2A202603624

### Phần việc phụ trách

- **Phần 1 (Environment & Verifier):** [sqlenv/dbgen.py](sqlenv/dbgen.py), [sqlenv/tasks.py](sqlenv/tasks.py), [sqlenv/verifier.py](sqlenv/verifier.py), [sqlenv/verifier_v1.py](sqlenv/verifier_v1.py), [redteam.py](redteam.py), [tests/test_env.py](tests/test_env.py).
- **Phần 2 (Sinh, chấm, lọc & README):** [sqlenv/model.py](sqlenv/model.py), [generate.py](generate.py), [stats.py](stats.py), [run_all.py](run_all.py), [README.md](README.md).

### Đóng góp cụ thể

- **Task & Environment:** Sinh DB SQLite in-memory deterministic theo `seed` (`make_db(seed)`, khóa `PRAGMA query_only=ON`) với 17 task SQL (`t01`–`t17`: lọc, tổng hợp có `NULL`, `JOIN`, `GROUP BY/HAVING`, Top-N, anti-join, window function `ROW_NUMBER()`/`LAG()`, tỷ lệ float).
- **Verifier:** Chỉ cho 1 câu `SELECT`/`WITH`, chặn ghi/hàm cấm bằng SQLite authorizer, timeout 2.0s, giới hạn 1000 dòng / 1 MB, so sánh theo kiểu (`NULL == NULL`, `'5' != 5`, `1 == 1.0` sai số `1e-6`), kiểm tra trên 3 seed `[s, s+100, s+200]`.
- **Thử lừa verifier (Red-team):** Chạy 16 ca tấn công lên v1 và v2. Verifier v1 sai 9/16 ca (lọt hard-code 1 seed `A1`, cho `SELECT ...; DELETE` xóa sạch bảng `orders` 90→0 dòng `A2`, lọt `WHERE 1=0` `A5`, timeout/crash `A6`/`A7`/`A15`); v2 đã vá toàn bộ (sai 0/16 ca).
- **Dataset:**
  - `mock` (`simulated-noisy-model-v1`): sinh 72 lượt (12×6), giữ 24 mẫu sau dedupe (49 PASS, loại 23 FAIL).
  - Model thật `gpt-4o-mini` (`temperature=0.7`, `seed=0`): sinh 85 lượt (17×5), giữ 23 mẫu sau dedupe (70 PASS, loại 15 FAIL: 10 `ROW_COUNT_MISMATCH` ở `t13`/`t17`, 5 `EMPTY_RESULT` ở `t15`).
- **AI coding assistant:** Có sử dụng AI coding assistant để hỗ trợ viết code environment, verifier, script red-team, tổng hợp số liệu và tài liệu; toàn bộ kết quả chạy thật (`unittest`, `run_all.py`, `gpt-4o-mini`) đều được thực thi và kiểm chứng trực tiếp.

### Bằng chứng

- Unit tests (`python -m unittest tests.test_env`): 10/10 PASS.
- Lệnh tái chạy offline (`mock` + `stats` + `redteam`): `python run_all.py`.
- Lệnh tái chạy model thật (`gpt-4o-mini`): `python generate.py --provider openai --model gpt-4o-mini --temperature 0.7 --attempts 5 --seed 0 --out-dir data/real_model && python stats.py --dir data/real_model`.
- File kết quả: [data/stats.json](data/stats.json), [data/real_model/stats.json](data/real_model/stats.json), [data/real_model/rejected.jsonl](data/real_model/rejected.jsonl), [data/redteam.md](data/redteam.md).
- Phần chưa chạy: Adapter Gemini gặp lỗi server/endpoint khi thử (`gemini-3.6-flash` HTTP 503 `UNAVAILABLE`, `gemini-2.5-flash` HTTP 404) nên phần model thật được chạy hoàn chỉnh bằng `gpt-4o-mini`.
