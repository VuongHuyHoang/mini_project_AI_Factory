# AI Attribution

Cột cuối do nhóm tự điền: ghi tên, file và nội dung đã viết hoặc sửa. Nếu không sửa thì ghi "không sửa".

Các đoạn code do mô hình AI hỗ trợ viết, các thành viên trong nhóm quyết định nêu ý tưởng cho mô hình và thực hiện kiểm tra các đoạn code của mô hình viết.

| Ngày | Phần việc | Tool, model | Mục đích | Phần người viết hoặc sửa |
|---|---|---|---|---|
| 27/12/2026 | `schemas/`, `tests/test_schemas.py` | Claude Code, Claude Opus 5.6 | Thiết kế 2 schema và test | **Vương Huy Hoàng:** sửa `audit_log.schema.json`, thêm 7 loại dữ liệu nhạy cảm |
| 27/12/2026 | `src/guard/`, `src/redact/` | Claude Code, Claude Opus 5.6 | Viết Input Guard và redaction | **Vương Huy Hoàng:** sửa `src/redact/`: thêm CCCD 12 số, tên người và các loại dữ liệu khác, sửa các câu bị lọt, tránh che nhầm điều kiện nghiệp vụ. `src/guard/`: không sửa |
| 27/12/2026 | `src/prompt/`, `prompts/` | Claude Code, Claude Opus 5.6 | Viết Prompt Builder, template v1 và v2 | **Lê Thành Phát:** viết lại `generate_v2.md`, `debug_v2.md`, `review_v2.md`; sửa `builder.py` để vô hiệu hóa thẻ đóng như `</request>`. Prompt `v1`: không sửa |
| 27/12/2026 | `src/runner/`, `src/config.py` | Claude Code, Claude Opus 5.6 | Viết runner mock, Gemini, Groq | **Vương Huy Hoàng:** chọn Groq và model `gemini-3.5-flash-lite`; chạy Gemini và Groq trên bộ samples để lấy log.|
| 27/12/2026 | `src/validator/`, `src/qa/`, `src/audit/` | Claude Code, Claude Opus 5.6 | Viết validator, QA Gate, audit log | **Vương Huy Hoàng:** sửa `src/qa/code_runner.py`, chặn lỗ hổng `enum.bltns`. `src/validator/`, `src/audit/`: không sửa |
| 27/12/2026 | `src/pipeline.py`, `src/cli.py`, `src/display.py`, `src/evaluation.py`, `src/reporting/` | Claude Code, Claude Opus 5.6 | Nối pipeline, CLI, sinh báo cáo | **Vương Huy Hoàng:** sửa `pipeline.py`, `cli.py`, `display.py`: hiện nội dung đã che trước khi gửi, thêm `--show-prompt`; hiện tiến trình từng bước, hiển thị lịch sử log theo giờ Việt Nam |
| 27/12/2026 | `samples/buggy_discount.py` | Claude Code, Claude Opus 5.6 | Tạo code mẫu có lỗi | **Lê Thành Phát:** được phân công phụ trách|
| 27/12/2026 | `samples/s4_samples.json` | Claude Code, Claude Opus 5.6 | Soạn bản nháp 10 samples | **Lê Thành Phát:** được phân công phụ trách |
| 27/12/2026 | `tests/` | Claude Code, Claude Opus 5.6 | Viết test tự động | **Lê Thành Phát:** thêm test che dữ liệu, hiển thị, thẻ đóng và `enum.bltns` vào 4 file test |
| 27/12/2026 | `README.md`, `docs/` | Claude Code, Claude Opus 5.6 | Soạn bản nháp tài liệu | **Lê Thành Phát:** viết lại `README.md`, cập nhật `backlog.md`, xóa `demo_script.md`, thêm hướng dẫn `.venv`,`ai_attribution.md` |

## Quyết định của nhóm

| Quyết định | Người quyết định |
|---|---|
| Làm lại từ đầu, không dùng bản khung cũ | Vương Huy Hoàng |
| Dùng Gemini và Groq thay cho Claude, vì Claude API tính phí | Vương Huy Hoàng |
| Yêu cầu ngoài bài discount chỉ nhận Fix, vì chưa kiểm tra được logic | Vương Huy Hoàng |
