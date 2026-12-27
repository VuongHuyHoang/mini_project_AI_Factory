# Safe AI Coding Assistant Pipeline

CLI nhận yêu cầu coding (`generate`, `debug`, `review`), che dữ liệu nhạy cảm, gọi LLM, kiểm tra kết quả rồi ra quyết định **Accept / Fix / Reject**. Mỗi lần chạy ghi một dòng audit log.

Mini project NTU Internship 12/2026. Repo chỉ dùng mock data.

## Setup

Cần Python 3.10 trở lên. Lệnh dưới đây dùng cho PowerShell.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Trên macOS/Linux, thay dòng thứ hai bằng `source .venv/bin/activate`.

## Chạy nhanh, không cần API key

```powershell
python -m src.cli demo
python -m pytest
```

`demo` chạy 3 tình huống Safe / Redacted / Blocked bằng `mock`, tức là câu trả lời soạn sẵn, không phải model thật.

## Các lệnh

| Lệnh | Tác dụng |
|---|---|
| `python -m src.cli generate --request "Viết hàm tính discount"` | Xử lý một yêu cầu |
| `python -m src.cli review --request "Review hàm này" --code samples/buggy_discount.py` | `debug` và `review` phải kèm file code |
| `python -m src.cli demo` | Chạy 3 tình huống mẫu |
| `python -m src.cli evaluate --tool mock` | Chạy cả bộ samples, lưu log vào `reports/logs/` |
| `python -m src.cli report` | Sinh báo cáo trong `reports/` từ log |

Tùy chọn thường dùng: `--json` (in dạng JSON), `--tool mock|gemini|groq`, `--scenario` (lỗi giả lập của mock), `--usecase discount|none`, `--prompt-version generate_v1`. Xem đủ bằng `python -m src.cli --help`.

## Dùng model thật

1. Chép `.env.example` thành `.env` rồi điền `GEMINI_API_KEY` và `GROQ_API_KEY`. File `.env` đã nằm trong `.gitignore`.
2. Chạy:

```powershell
python -m src.cli evaluate --tool gemini
python -m src.cli evaluate --tool groq
python -m src.cli report
```

Model mặc định là `gemini-3.5-flash-lite` và `openai/gpt-oss-120b` (chạy trên Groq), đổi được trong `.env`. Cả hai có gói miễn phí nhưng giới hạn số lần gọi. Gói miễn phí của Groq khoảng 8.000 token mỗi phút, nên `evaluate --tool groq` có thể phải chờ giữa các mẫu; input quá dài sẽ bị từ chối. Thời gian trong báo cáo gồm cả lúc chờ này. Mỗi mẫu không bị Blocked gọi model 1 lần, tối đa 3 lần nếu JSON lỗi, chưa kể SDK tự gọi lại khi lỗi mạng hoặc quá tải.

Chỉ dùng mock data: Google dùng nội dung gửi qua gói miễn phí để cải thiện sản phẩm, còn Groq có thể lưu tạm tối đa 30 ngày khi xử lý sự cố.

## Kiến trúc

```mermaid
flowchart TD
    A[Yêu cầu + code] --> B[1. Input Guard]
    B -->|Invalid| R[Reject]
    B --> C[2. Classify & Redact]
    C -->|Blocked: không gọi LLM| R
    C --> D[3-4. Prompt Builder + Library]
    D --> E[5. Model Runner]
    E --> F[6. JSON Validator]
    F -->|JSON lỗi, retry tối đa 2 lần| E
    F -->|Hết số lần retry| R
    F --> G[7. QA Gate: syntax, safety, logic]
    G --> H[Accept / Fix / Reject]
    R --> L[8. Audit log]
    H --> L
```

| Đường dẫn | Nội dung |
|---|---|
| `src/pipeline.py` | Nối các bước, nên đọc đầu tiên |
| `src/guard/`, `src/redact/` | Kiểm tra input, phân loại và che dữ liệu |
| `src/prompt/`, `prompts/` | Ghép prompt Role / Context / Task, template `v1` và `v2` |
| `src/runner/` | `mock`, `gemini`, `groq` |
| `src/validator/`, `schemas/` | Kiểm tra JSON theo schema |
| `src/qa/` | Đáp án discount, chạy code sinh ra, ra quyết định |
| `src/audit/` | Ghi log JSONL |
| `src/cli.py`, `src/display.py` | Nhận lệnh và in kết quả ra terminal |
| `src/evaluation.py`, `src/reporting/` | Chạy bộ samples và sinh báo cáo |
| `samples/` | Mock data |
| `reports/` | Evidence do pipeline sinh ra |

## Quy tắc quyết định

| Quyết định | Khi nào |
|---|---|
| Accept | JSON hợp lệ, syntax và safety không lỗi, **logic đã được kiểm tra và đạt** |
| Fix | Code sai cú pháp, sai logic, hoặc chưa kiểm tra được logic |
| Reject | Input invalid hoặc Blocked, JSON vẫn lỗi sau 2 lần retry, code không an toàn, không gọi được model |

Chỉ bài discount có đáp án để kiểm tra logic. Yêu cầu khác nhận Fix kèm lý do cần người xem lại, không có nghĩa là code sai.

Với `review`, pipeline chạy test trên code đầu vào rồi so với kết luận của model: code có lỗi thì model phải báo, code đúng thì model không được báo lỗi `medium` hoặc `high`.

## Báo cáo

| File trong `reports/` | Nội dung |
|---|---|
| `model_comparison.md` | So sánh Gemini và Groq, không bao giờ dùng số liệu mock |
| `redaction.md` | Kết quả phân loại từng mẫu |
| `qa.md` | Syntax / Safety / Logic và quyết định của mọi lần chạy, bảng test discount |
| `json_validation.md` | 4 loại lỗi JSON và số lần retry |
| `prompt_before_after.md` | Khác biệt giữa template `v1` và `v2` |

## Giới hạn

- Redaction dùng regex nên có thể bỏ sót, ví dụ tên người không có nhãn "khách hàng:", địa chỉ, số tài khoản, mã nhân viên, hoặc mật khẩu toàn chữ không đặt trong nháy sau nhãn tiếng Anh. Ngược lại, có thể chặn nhầm một từ không dấu đứng ngay sau "mật khẩu là".
- Chạy code AI sinh ra được giảm rủi ro bằng cách lọc lệnh nguy hiểm, dùng tiến trình riêng, timeout 5 giây và không truyền API key. Đây không phải sandbox hoàn chỉnh.
- Khi review, model có thể báo sai chỗ mà vẫn đạt, vì pipeline chỉ kiểm tra có báo lỗi hay không.
- Round down đang áp dụng cho số tiền giảm. Muốn đổi thì sửa `discount_amount` trong `src/qa/discount_spec.py`, `prompts/context_discount.md` và code mẫu trong `src/runner/mock_client.py`.

## Attribution

Phần lớn code và tài liệu được AI hỗ trợ viết. Xem [docs/ai_attribution.md](docs/ai_attribution.md).
