# User stories và backlog

| Mã | User story | Tiêu chí nghiệm thu | Kiểm tra bằng | Trạng thái |
|---|---|---|---|---|
| US1 | Là developer, tôi muốn input sai được báo ngay để không tốn lượt gọi LLM | Sai loại yêu cầu, rỗng, thiếu code hoặc quá 4.000 token thì Reject | `tests/test_guard_redact.py` | Xong |
| US2 | Là người phụ trách bảo mật, tôi muốn dữ liệu nhạy cảm được che hoặc chặn | Blocked không gọi LLM; log không chứa giá trị gốc | `tests/test_guard_redact.py`, `tests/test_pipeline.py`, `reports/redaction.md` | Code xong (16 loại dữ liệu)|
| US3 | Là developer, tôi muốn prompt theo mẫu chuẩn có phiên bản | Ít nhất 3 template Role / Context / Task, có before/after | `prompts/`, `reports/prompt_before_after.md` | Xong, đã chạy Gemini với cả v1 và v2 |
| US4 | Là trưởng nhóm, tôi muốn so sánh 2 model trên cùng bộ mẫu | Có số liệu Gemini và Groq | `reports/model_comparison.md` | Xong, đã chạy Gemini và Groq trên 10 samples |
| US5 | Là developer, tôi muốn output luôn đúng JSON schema | Bắt syntax, missing field, enum, length; retry tối đa 2 lần | `tests/test_prompt_validator.py`, `reports/json_validation.md` | Xong |
| US6 | Là reviewer, tôi muốn code AI được kiểm tra trước khi dùng | Mọi lần chạy có Syntax / Safety / Logic và quyết định | `tests/test_discount_qa.py`, `reports/qa.md` | Xong |
| US7 | Là người kiểm toán, tôi muốn tra lại mọi lần chạy | Mỗi lần chạy có một dòng log đúng schema | `tests/test_schemas.py`, `reports/logs/` | Xong |
| US8 | Là mentor, tôi muốn chạy thử mà không cần API key | Clone, cài đặt, chạy `demo` và test theo README | `README.md` | Xong |
| US9 | Là developer, tôi muốn thấy nội dung thật sự gửi tới model | CLI hiện yêu cầu đã che, có `--show-prompt`; log không lưu nội dung này | `tests/test_display.py` | Xong |


## Công Việc cần thực hiện

- [x] Chạy Gemini và Groq thật, sinh báo cáo
- [x] Chạy Gemini với prompt v1 để có số liệu before/after
- [x] Cải thiện 3 prompt v2, chạy lại Gemini và Groq, sinh lại báo cáo
- [x] Mở rộng phần che dữ liệu, chặn lỗ hổng `enum.bltns`
- [x] Thêm hướng dẫn `.venv` vào README
- [x] Điền attribution
- [x] Đưa code, prompt và báo cáo lên GitHub
- [x] Bảo vệ nhánh `main`: mọi thay đổi phải qua Pull Request
