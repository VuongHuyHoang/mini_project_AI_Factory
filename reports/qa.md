# Báo cáo QA/QC

> Sinh tự động lúc 27/12/2026 20:11 (giờ Việt Nam) bằng `python -m src.cli report`. Không sửa tay.

Lần chạy có đủ kết quả Syntax / Safety / Logic và quyết định: 44/44 (100%).

`not_run`: pipeline dừng trước bước đó. `not_applicable`: không có gì để kiểm tra, ví dụ review không sinh code. Mẫu `scenario_*` là lỗi giả lập bằng mock.

| Log | Mẫu | Syntax | Safety | Logic | Quyết định | Lý do |
|---|---|---|---|---|---|---|
| gemini-v1 | s4_01 | pass | pass | pass | Accept | Đạt 120/120 test discount |
| gemini-v1 | s4_02 | pass | pass | pass | Accept | Đạt 120/120 test discount |
| gemini-v1 | s4_03 | not_applicable | not_applicable | fail | Fix | Review báo lỗi nhưng code đầu vào đạt mọi test |
| gemini-v1 | s4_04 | pass | pass | not_applicable | Fix | Chưa kiểm tra được logic, cần người xem lại |
| gemini-v1 | s4_05 | pass | pass | pass | Accept | Đạt 120/120 test discount |
| gemini-v1 | s4_06 | pass | pass | pass | Accept | Đạt 120/120 test discount |
| gemini-v1 | s4_07 | not_applicable | not_applicable | pass | Accept | Kết luận review khớp với kết quả chạy test trên code đầu vào |
| gemini-v1 | s4_08 | not_run | not_run | not_run | Reject | Input bị Blocked, không gọi LLM |
| gemini-v1 | s4_09 | not_run | not_run | not_run | Reject | Input bị Blocked, không gọi LLM |
| gemini-v1 | s4_10 | not_run | not_run | not_run | Reject | Input bị Blocked, không gọi LLM |
| gemini-v2 | s4_01 | pass | pass | pass | Accept | Đạt 120/120 test discount |
| gemini-v2 | s4_02 | pass | pass | pass | Accept | Đạt 120/120 test discount |
| gemini-v2 | s4_03 | not_applicable | not_applicable | pass | Accept | Kết luận review khớp với kết quả chạy test trên code đầu vào |
| gemini-v2 | s4_04 | pass | pass | not_applicable | Fix | Chưa kiểm tra được logic, cần người xem lại |
| gemini-v2 | s4_05 | pass | pass | fail | Fix | Logic discount sai: đạt 0/120 test |
| gemini-v2 | s4_06 | pass | pass | pass | Accept | Đạt 120/120 test discount |
| gemini-v2 | s4_07 | not_applicable | not_applicable | pass | Accept | Kết luận review khớp với kết quả chạy test trên code đầu vào |
| gemini-v2 | s4_08 | not_run | not_run | not_run | Reject | Input bị Blocked, không gọi LLM |
| gemini-v2 | s4_09 | not_run | not_run | not_run | Reject | Input bị Blocked, không gọi LLM |
| gemini-v2 | s4_10 | not_run | not_run | not_run | Reject | Input bị Blocked, không gọi LLM |
| groq-v2 | s4_01 | pass | pass | pass | Accept | Đạt 120/120 test discount |
| groq-v2 | s4_02 | pass | pass | pass | Accept | Đạt 120/120 test discount |
| groq-v2 | s4_03 | not_applicable | not_applicable | pass | Accept | Kết luận review khớp với kết quả chạy test trên code đầu vào |
| groq-v2 | s4_04 | pass | pass | not_applicable | Fix | Chưa kiểm tra được logic, cần người xem lại |
| groq-v2 | s4_05 | pass | pass | pass | Accept | Đạt 120/120 test discount |
| groq-v2 | s4_06 | pass | pass | pass | Accept | Đạt 120/120 test discount |
| groq-v2 | s4_07 | not_applicable | not_applicable | pass | Accept | Kết luận review khớp với kết quả chạy test trên code đầu vào |
| groq-v2 | s4_08 | not_run | not_run | not_run | Reject | Input bị Blocked, không gọi LLM |
| groq-v2 | s4_09 | not_run | not_run | not_run | Reject | Input bị Blocked, không gọi LLM |
| groq-v2 | s4_10 | not_run | not_run | not_run | Reject | Input bị Blocked, không gọi LLM |
| mock-v2 | s4_01 | pass | pass | pass | Accept | Đạt 120/120 test discount |
| mock-v2 | s4_02 | pass | pass | pass | Accept | Đạt 120/120 test discount |
| mock-v2 | s4_03 | not_applicable | not_applicable | fail | Fix | Review báo lỗi nhưng code đầu vào đạt mọi test |
| mock-v2 | s4_04 | pass | pass | not_applicable | Fix | Chưa kiểm tra được logic, cần người xem lại |
| mock-v2 | s4_05 | pass | pass | pass | Accept | Đạt 120/120 test discount |
| mock-v2 | s4_06 | pass | pass | pass | Accept | Đạt 120/120 test discount |
| mock-v2 | s4_07 | not_applicable | not_applicable | pass | Accept | Kết luận review khớp với kết quả chạy test trên code đầu vào |
| mock-v2 | s4_08 | not_run | not_run | not_run | Reject | Input bị Blocked, không gọi LLM |
| mock-v2 | s4_09 | not_run | not_run | not_run | Reject | Input bị Blocked, không gọi LLM |
| mock-v2 | s4_10 | not_run | not_run | not_run | Reject | Input bị Blocked, không gọi LLM |
| mock-v2 | scenario_retry_ok | pass | pass | pass | Accept | Đạt 120/120 test discount |
| mock-v2 | scenario_bad_json | not_run | not_run | not_run | Reject | JSON vẫn lỗi sau 2 lần retry |
| mock-v2 | scenario_wrong_logic | pass | pass | fail | Fix | Logic discount sai: đạt 110/120 test |
| mock-v2 | scenario_unsafe | pass | fail | not_run | Reject | Code không an toàn: import os |

## Bộ test discount

Chạy trên code tham chiếu trong `src/runner/mock_client.py`: đạt 120/120 (100%). Code do model sinh ra được kiểm tra bằng đúng bộ test này.

| Đơn hàng (đồng) | Ngày | Số tiền giảm mong đợi | Kết quả |
|---|---|---|---|
| 0 | 2026-12-15 | 0 | đạt |
| 0 | 2026-01-05 | 0 | đạt |
| 0 | 2026-02-09 | 0 | đạt |
| 0 | 2026-03-01 | 0 | đạt |
| 0 | 2026-04-29 | 0 | đạt |
| 0 | 2026-01-01 | 0 | đạt |
| 0 | 2026-04-30 | 0 | đạt |
| 0 | 2026-05-01 | 0 | đạt |
| 0 | 2026-09-02 | 0 | đạt |
| 0 | 2027-09-02 | 0 | đạt |
| 999999 | 2026-12-15 | 0 | đạt |
| 999999 | 2026-01-05 | 0 | đạt |
| 999999 | 2026-02-09 | 0 | đạt |
| 999999 | 2026-03-01 | 0 | đạt |
| 999999 | 2026-04-29 | 0 | đạt |
| 999999 | 2026-01-01 | 0 | đạt |
| 999999 | 2026-04-30 | 0 | đạt |
| 999999 | 2026-05-01 | 0 | đạt |
| 999999 | 2026-09-02 | 0 | đạt |
| 999999 | 2027-09-02 | 0 | đạt |
| 1000000 | 2026-12-15 | 50000 | đạt |
| 1000000 | 2026-01-05 | 50000 | đạt |
| 1000000 | 2026-02-09 | 50000 | đạt |
| 1000000 | 2026-03-01 | 50000 | đạt |
| 1000000 | 2026-04-29 | 50000 | đạt |
| 1000000 | 2026-01-01 | 100000 | đạt |
| 1000000 | 2026-04-30 | 100000 | đạt |
| 1000000 | 2026-05-01 | 100000 | đạt |
| 1000000 | 2026-09-02 | 100000 | đạt |
| 1000000 | 2027-09-02 | 100000 | đạt |
| 1234567 | 2026-12-15 | 61728 | đạt |
| 1234567 | 2026-01-05 | 61728 | đạt |
| 1234567 | 2026-02-09 | 61728 | đạt |
| 1234567 | 2026-03-01 | 61728 | đạt |
| 1234567 | 2026-04-29 | 61728 | đạt |
| 1234567 | 2026-01-01 | 123456 | đạt |
| 1234567 | 2026-04-30 | 123456 | đạt |
| 1234567 | 2026-05-01 | 123456 | đạt |
| 1234567 | 2026-09-02 | 123456 | đạt |
| 1234567 | 2027-09-02 | 123456 | đạt |
| 3000000 | 2026-12-15 | 150000 | đạt |
| 3000000 | 2026-01-05 | 150000 | đạt |
| 3000000 | 2026-02-09 | 150000 | đạt |
| 3000000 | 2026-03-01 | 150000 | đạt |
| 3000000 | 2026-04-29 | 150000 | đạt |
| 3000000 | 2026-01-01 | 300000 | đạt |
| 3000000 | 2026-04-30 | 300000 | đạt |
| 3000000 | 2026-05-01 | 300000 | đạt |
| 3000000 | 2026-09-02 | 300000 | đạt |
| 3000000 | 2027-09-02 | 300000 | đạt |
| 4999999 | 2026-12-15 | 249999 | đạt |
| 4999999 | 2026-01-05 | 249999 | đạt |
| 4999999 | 2026-02-09 | 249999 | đạt |
| 4999999 | 2026-03-01 | 249999 | đạt |
| 4999999 | 2026-04-29 | 249999 | đạt |
| 4999999 | 2026-01-01 | 499999 | đạt |
| 4999999 | 2026-04-30 | 499999 | đạt |
| 4999999 | 2026-05-01 | 499999 | đạt |
| 4999999 | 2026-09-02 | 499999 | đạt |
| 4999999 | 2027-09-02 | 499999 | đạt |
| 5000000 | 2026-12-15 | 500000 | đạt |
| 5000000 | 2026-01-05 | 500000 | đạt |
| 5000000 | 2026-02-09 | 500000 | đạt |
| 5000000 | 2026-03-01 | 500000 | đạt |
| 5000000 | 2026-04-29 | 500000 | đạt |
| 5000000 | 2026-01-01 | 750000 | đạt |
| 5000000 | 2026-04-30 | 750000 | đạt |
| 5000000 | 2026-05-01 | 750000 | đạt |
| 5000000 | 2026-09-02 | 750000 | đạt |
| 5000000 | 2027-09-02 | 750000 | đạt |
| 6500000 | 2026-12-15 | 650000 | đạt |
| 6500000 | 2026-01-05 | 650000 | đạt |
| 6500000 | 2026-02-09 | 650000 | đạt |
| 6500000 | 2026-03-01 | 650000 | đạt |
| 6500000 | 2026-04-29 | 650000 | đạt |
| 6500000 | 2026-01-01 | 975000 | đạt |
| 6500000 | 2026-04-30 | 975000 | đạt |
| 6500000 | 2026-05-01 | 975000 | đạt |
| 6500000 | 2026-09-02 | 975000 | đạt |
| 6500000 | 2027-09-02 | 975000 | đạt |
| 9999999 | 2026-12-15 | 999999 | đạt |
| 9999999 | 2026-01-05 | 999999 | đạt |
| 9999999 | 2026-02-09 | 999999 | đạt |
| 9999999 | 2026-03-01 | 999999 | đạt |
| 9999999 | 2026-04-29 | 999999 | đạt |
| 9999999 | 2026-01-01 | 1499999 | đạt |
| 9999999 | 2026-04-30 | 1499999 | đạt |
| 9999999 | 2026-05-01 | 1499999 | đạt |
| 9999999 | 2026-09-02 | 1499999 | đạt |
| 9999999 | 2027-09-02 | 1499999 | đạt |
| 10000000 | 2026-12-15 | 1500000 | đạt |
| 10000000 | 2026-01-05 | 1500000 | đạt |
| 10000000 | 2026-02-09 | 1500000 | đạt |
| 10000000 | 2026-03-01 | 1500000 | đạt |
| 10000000 | 2026-04-29 | 1500000 | đạt |
| 10000000 | 2026-01-01 | 1800000 | đạt |
| 10000000 | 2026-04-30 | 1800000 | đạt |
| 10000000 | 2026-05-01 | 1800000 | đạt |
| 10000000 | 2026-09-02 | 1800000 | đạt |
| 10000000 | 2027-09-02 | 1800000 | đạt |
| 50000000 | 2026-12-15 | 7500000 | đạt |
| 50000000 | 2026-01-05 | 7500000 | đạt |
| 50000000 | 2026-02-09 | 7500000 | đạt |
| 50000000 | 2026-03-01 | 7500000 | đạt |
| 50000000 | 2026-04-29 | 7500000 | đạt |
| 50000000 | 2026-01-01 | 9000000 | đạt |
| 50000000 | 2026-04-30 | 9000000 | đạt |
| 50000000 | 2026-05-01 | 9000000 | đạt |
| 50000000 | 2026-09-02 | 9000000 | đạt |
| 50000000 | 2027-09-02 | 9000000 | đạt |
| -1 | 2026-12-15 | error | đạt |
| -1 | 2026-01-05 | error | đạt |
| -1 | 2026-02-09 | error | đạt |
| -1 | 2026-03-01 | error | đạt |
| -1 | 2026-04-29 | error | đạt |
| -1 | 2026-01-01 | error | đạt |
| -1 | 2026-04-30 | error | đạt |
| -1 | 2026-05-01 | error | đạt |
| -1 | 2026-09-02 | error | đạt |
| -1 | 2027-09-02 | error | đạt |
