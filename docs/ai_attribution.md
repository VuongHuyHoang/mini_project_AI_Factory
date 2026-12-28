# AI Attribution

Cột cuối do nhóm tự điền: ghi tên, file và nội dung đã viết hoặc sửa. Nếu không sửa thì ghi "không sửa".

| Ngày | Phần việc | Tool, model | Mục đích | Phần người viết hoặc sửa |
|---|---|---|---|---|
| 27/12/2026 | `schemas/`, `tests/test_schemas.py` | Claude Code, Claude Opus 5.6 | Thiết kế 2 schema và test |Vương Huy Hoàng|
| 27/12/2026 | `src/guard/`, `src/redact/` | Claude Code, Claude Opus 5.6 | Viết Input Guard và redaction |Vương Huy Hoàng|
| 27/12/2026 | `src/prompt/`, `prompts/` | Claude Code, Claude Opus 5.6 | Viết Prompt Builder, template v1 và v2 |Vương Huy Hoàng|
| 27/12/2026 | `src/runner/`, `src/config.py` | Claude Code, Claude Opus 5.6 | Viết runner mock, Gemini, Groq |Vương Huy Hoàng|
| 27/12/2026 | `src/validator/`, `src/qa/`, `src/audit/` | Claude Code, Claude Opus 5.6 | Viết validator, QA Gate, audit log |Vương Huy Hoàng|
| 27/12/2026 | `src/pipeline.py`, `src/cli.py`, `src/display.py`, `src/evaluation.py`, `src/reporting/` | Claude Code, Claude Opus 5.6 | Nối pipeline, CLI, sinh báo cáo |Vương Huy Hoàng|
| 27/12/2026 | `samples/buggy_discount.py` | Claude Code, Claude Opus 5.6 | Tạo code mẫu có lỗi |Lê Thành Phát|
| 27/12/2026 | `samples/s4_samples.json` | Claude Code, Claude Opus 5.6 | Soạn bản nháp 10 samples |Lê Thành Phát|
| 27/12/2026 | `tests/` | Claude Code, Claude Opus 5.6 | Viết test tự động |Lê Thành Phát|
| 27/12/2026 | `README.md`, `docs/` | Claude Code, Claude Opus 5.6 | Soạn bản nháp tài liệu |Lê Thành Phát|

## Quyết định của nhóm

| Quyết định | Người quyết định |
|---|---|
| Làm lại từ đầu, không dùng bản khung cũ |Vương Huy Hoàng|
| Dùng Gemini và Groq thay cho Claude, vì Claude API tính phí |Vương Huy Hoàng|
| Yêu cầu ngoài bài discount chỉ nhận Fix, vì chưa kiểm tra được logic |Vương Huy Hoàng|
