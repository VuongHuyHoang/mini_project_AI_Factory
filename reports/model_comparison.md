# So sánh model

> Sinh tự động lúc 27/12/2026 17:49 (giờ Việt Nam) bằng `python -m src.cli report`. Không sửa tay.

| Log | Model | Số yêu cầu có trả lời | Lỗi API | JSON đúng ngay lần đầu | Logic đạt | Accept / Fix / Reject | Thời gian TB (ms) | Token vào TB | Token ra TB |
|---|---|---|---|---|---|---|---|---|---|
| gemini-v2 | gemini-3.5-flash-lite | 7 | 0 | 6/7 (85%) | 4/7 (57%) | 4 / 3 / 0 | 3044 | 1363 | 1023 |
| groq-v2 | openai/gpt-oss-120b | 7 | 0 | 7/7 (100%) | 6/7 (85%) | 6 / 1 / 0 | 9061 | 1133 | 1163 |

Mỗi yêu cầu chạy một lần nên số liệu chỉ có tính tham khảo. Thời gian và token gồm cả các lần retry; token ra gồm cả token suy nghĩ.

## Chi tiết từng yêu cầu

| Mẫu | Loại | Log | Quyết định | Lý do |
|---|---|---|---|---|
| s4_01 | generate | gemini-v2 | Accept | Đạt 120/120 test discount |
| s4_01 | generate | groq-v2 | Accept | Đạt 120/120 test discount |
| s4_02 | debug | gemini-v2 | Fix | Logic discount sai: đạt 66/120 test |
| s4_02 | debug | groq-v2 | Accept | Đạt 120/120 test discount |
| s4_03 | review | gemini-v2 | Fix | Review báo lỗi nhưng code đầu vào đạt mọi test |
| s4_03 | review | groq-v2 | Accept | Kết luận review khớp với kết quả chạy test trên code đầu vào |
| s4_04 | generate | gemini-v2 | Fix | Chưa kiểm tra được logic, cần người xem lại |
| s4_04 | generate | groq-v2 | Fix | Chưa kiểm tra được logic, cần người xem lại |
| s4_05 | generate | gemini-v2 | Accept | Đạt 120/120 test discount |
| s4_05 | generate | groq-v2 | Accept | Đạt 120/120 test discount |
| s4_06 | generate | gemini-v2 | Accept | Đạt 120/120 test discount |
| s4_06 | generate | groq-v2 | Accept | Đạt 120/120 test discount |
| s4_07 | review | gemini-v2 | Accept | Kết luận review khớp với kết quả chạy test trên code đầu vào |
| s4_07 | review | groq-v2 | Accept | Kết luận review khớp với kết quả chạy test trên code đầu vào |
