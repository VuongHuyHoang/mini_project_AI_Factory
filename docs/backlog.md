# User stories và backlog

| Mã | User story | Tiêu chí nghiệm thu | Kiểm tra bằng | Trạng thái |
|---|---|---|---|---|
| US1 | Là developer, tôi muốn input sai được báo ngay để không tốn lượt gọi LLM | Sai loại yêu cầu, rỗng, thiếu code hoặc quá 4.000 token thì Reject | `tests/test_guard_redact.py` | Xong |
| US2 | Là người phụ trách bảo mật, tôi muốn dữ liệu nhạy cảm được che hoặc chặn | Blocked không gọi LLM; log không chứa giá trị gốc | `tests/test_pipeline.py`, `reports/redaction.md` | Code xong, chờ nhóm duyệt 10 samples |
| US3 | Là developer, tôi muốn prompt theo mẫu chuẩn có phiên bản | Ít nhất 3 template Role / Context / Task, có before/after | `prompts/`, `reports/prompt_before_after.md` | Có v1 và v2, chưa chạy model thật với v1 |
| US4 | Là trưởng nhóm, tôi muốn so sánh 2 model trên cùng bộ mẫu | Có số liệu Gemini và Groq | `reports/model_comparison.md` | Xong, đã chạy Gemini và Groq trên 10 samples |
| US5 | Là developer, tôi muốn output luôn đúng JSON schema | Bắt syntax, missing field, enum, length; retry tối đa 2 lần | `tests/test_prompt_validator.py`, `reports/json_validation.md` | Xong |
| US6 | Là reviewer, tôi muốn code AI được kiểm tra trước khi dùng | Mọi lần chạy có Syntax / Safety / Logic và quyết định | `tests/test_discount_qa.py`, `reports/qa.md` | Xong |
| US7 | Là người kiểm toán, tôi muốn tra lại mọi lần chạy | Mỗi lần chạy có một dòng log đúng schema | `tests/test_schemas.py`, `reports/logs/` | Xong |
| US8 | Là mentor, tôi muốn chạy thử mà không cần API key | Clone, cài đặt, chạy `demo` và test theo README | `README.md` | Xong |

## Việc còn lại

- [ ] Đối chiếu `samples/s4_samples.json` với tài liệu Session 4
- [x] Chạy Gemini và Groq thật, sinh lại báo cáo (chạy lại nếu sửa samples hoặc prompt)
- [ ] Tùy chọn: chạy một model thật với prompt v1 để có số liệu before/after
- [ ] Hỏi mentor: round down áp dụng cho số tiền giảm hay số tiền phải trả
- [ ] Hỏi mentor: "≥ 2 approaches" là 2 model hay 2 cách làm
- [ ] Nhóm đọc, sửa code và hoàn thiện attribution
- [ ] Quay demo và nộp bài
