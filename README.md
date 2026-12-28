# Safe AI Coding Assistant Pipeline

CLI nhận yêu cầu coding (`generate`, `debug`, `review`), che dữ liệu nhạy cảm, gọi LLM, kiểm tra kết quả rồi ra quyết định **Accept / Fix / Reject**. Mỗi lần chạy ghi một dòng audit log.

> Mini project Internship 12/2026. Repo chỉ dùng mock data.

**Điểm chính**

- **An toàn trước:** input bị Blocked thì dừng ngay, không gọi LLM.
- **Kiểm tra bằng cách chạy thật:** code cho bài discount phải đạt đủ 120 trường hợp test mới được Accept.
- **Chạy được ngay:** mặc định dùng `mock`, không cần API key.

**Mục lục:** [Cài đặt](#cài-đặt) · [Chạy nhanh](#chạy-nhanh) · [Các lệnh](#các-lệnh) · [Dùng model thật](#dùng-model-thật) · [Kiến trúc](#kiến-trúc) · [Quy tắc](#quy-tắc) · [Báo cáo](#báo-cáo) · [Giới hạn](#giới-hạn) · [Attribution](#attribution)

## Cài đặt

Cần Python 3.10 trở lên. Mở PowerShell tại thư mục dự án rồi chạy lần lượt:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

| Lệnh | Tác dụng |
|---|---|
| `python -m venv .venv` | Tạo bản Python riêng cho dự án trong thư mục `.venv`, chỉ cần làm một lần |
| `.venv\Scripts\Activate.ps1` | Kích hoạt `.venv`, để lệnh `python` dùng bản Python riêng này |
| `python -m pip install -r requirements.txt` | Cài thư viện vào `.venv`, chỉ cần làm một lần |

Kích hoạt thành công thì đầu dòng lệnh có chữ `(.venv)`. **Mỗi lần mở cửa sổ terminal mới phải kích hoạt lại.** Gõ `deactivate` để tắt.

Lệnh kích hoạt tùy theo terminal:

| Terminal | Lệnh |
|---|---|
| PowerShell | `.venv\Scripts\Activate.ps1` |
| Command Prompt | `.venv\Scripts\activate.bat` |
| Git Bash trên Windows | `source .venv/Scripts/activate` |
| macOS/Linux | `source .venv/bin/activate` |

**Lỗi thường gặp**

| Lỗi | Cách xử lý |
|---|---|
| `No module named 'jsonschema'` hoặc tên thư viện khác | Chưa kích hoạt `.venv` hoặc chưa cài thư viện. Kích hoạt rồi chạy lại lệnh cài |
| `running scripts is disabled on this system` | Chạy `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned`, rồi kích hoạt lại. Lệnh này chỉ có tác dụng trong cửa sổ đang mở |

Không muốn kích hoạt thì thay `python` bằng đường dẫn đầy đủ, ví dụ `.venv\Scripts\python.exe -m src.cli demo`.

## Chạy nhanh

Không cần API key.

```powershell
python -m src.cli demo
python -m pytest
```

`demo` chạy 3 tình huống Safe, Redacted và Blocked bằng `mock`, tức là câu trả lời soạn sẵn, không phải model thật. Ví dụ tình huống Blocked:

```text
── YÊU CẦU GỬI TỚI MODEL ──────────────────────────────────────────────
Không gửi gì tới model

── TÌNH HUỐNG BLOCKED (s4_08) ─────────────────────────────────────────
Model       mock-ok (tool: mock)
Prompt      chưa tạo
Dữ liệu     BLOCKED - phát hiện: api_key x1
Gọi LLM     KHÔNG
QA          - syntax (không chạy)   - safety (không chạy)   - logic (không chạy)
Quyết định  REJECT - Input bị Blocked, không gọi LLM
```

## Các lệnh

Mọi lệnh đều bắt đầu bằng `python -m src.cli`.

| Lệnh | Tác dụng |
|---|---|
| `generate --request "Viết hàm tính discount"` | Viết code mới |
| `debug --request "Sửa hàm này" --code samples/buggy_discount.py` | Tìm và sửa lỗi, phải kèm file code |
| `review --request "Review hàm này" --code samples/buggy_discount.py` | Nhận xét code, phải kèm file code |
| `demo` | Chạy 3 tình huống mẫu |
| `evaluate --tool mock` | Chạy cả bộ samples, lưu log vào `reports/logs/` |
| `report` | Sinh báo cáo trong `reports/` từ log |

| Tùy chọn | Ý nghĩa |
|---|---|
| `--tool mock\|gemini\|groq` | Chọn nơi xử lý, mặc định là `mock` |
| `--show-prompt` | In thêm toàn bộ prompt gửi tới model, với dữ liệu đã che |
| `--json` | In kết quả dạng JSON |
| `--usecase discount\|none` | Tự chỉ định loại bài thay vì để pipeline nhận diện |
| `--prompt-version generate_v1` | Chọn phiên bản prompt cho một yêu cầu, mặc định là bản mới nhất |
| `--prompt 1` | Chọn phiên bản prompt cho `evaluate` |
| `--scenario wrong_logic` | Giả lập lỗi khi dùng `mock` |

Mỗi lần chạy, mục **YÊU CẦU GỬI TỚI MODEL** cho thấy yêu cầu sau khi che, ví dụ `khách hàng: [CUSTOMER_NAME]`. Nội dung này chỉ hiện trên màn hình, không ghi vào audit log.

Xem đủ tùy chọn bằng `python -m src.cli --help`. Audit log của các lệnh chạy lẻ và `demo` nằm trong `logs/audit.jsonl`.

## Dùng model thật

| Tool | Model mặc định | API key | Biến để đổi model |
|---|---|---|---|
| `gemini` | `gemini-3.5-flash-lite` | `GEMINI_API_KEY` | `GEMINI_MODEL` |
| `groq` | `openai/gpt-oss-120b` | `GROQ_API_KEY` | `GROQ_MODEL` |

1. Chép `.env.example` thành `.env`, rồi điền `GEMINI_API_KEY` và `GROQ_API_KEY`. File `.env` đã nằm trong `.gitignore`.
2. Chạy bộ samples và sinh báo cáo:

```powershell
python -m src.cli evaluate --tool gemini
python -m src.cli evaluate --tool groq
python -m src.cli report
```

Để có số liệu so sánh prompt before/after, chạy thêm `evaluate --tool gemini --prompt 1` trước khi chạy `report`.

- **Đổi model:** điền tên model vào `GEMINI_MODEL` hoặc `GROQ_MODEL` trong `.env`. Để trống thì dùng model mặc định.
- **Số lần gọi:** mỗi mẫu không bị Blocked gọi model 1 lần, tối đa 3 lần nếu JSON lỗi, chưa kể SDK tự gọi lại khi lỗi mạng hoặc quá tải.
- **Thời gian chờ:** gói miễn phí có giới hạn. Với `groq` là khoảng 8.000 token mỗi phút, nên có thể phải chờ giữa các mẫu. Thời gian trong báo cáo gồm cả lúc chờ này.
- **Dữ liệu:** chỉ gửi mock data, vì nhà cung cấp model có thể lưu hoặc sử dụng nội dung gửi qua gói miễn phí.

## Kiến trúc

```mermaid
flowchart TD
    A[Yêu cầu + code] --> B[1. Input Guard]
    B -->|Invalid| R[Reject]
    B --> C[2. Classify & Redact]
    C -->|Blocked: không gọi LLM| R
    C --> D[3-4. Prompt Builder + Library]
    D --> E[5. Model Runner]
    E -->|Không gọi được model| R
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
| `src/runner/` | Gọi `mock`, `gemini`, `groq` qua một interface chung |
| `src/validator/`, `schemas/` | Kiểm tra JSON theo schema |
| `src/qa/` | Đáp án discount, chạy code được sinh ra, ra quyết định |
| `src/audit/` | Ghi log JSONL |
| `src/cli.py`, `src/display.py` | Nhận lệnh và in kết quả ra terminal |
| `src/evaluation.py`, `src/reporting/` | Chạy bộ samples và sinh báo cáo |
| `samples/` | Mock data: 10 samples và một file code có lỗi |
| `tests/` | Test tự động |
| `reports/` | Evidence do pipeline sinh ra |
| `docs/` | User stories, backlog và attribution |

## Quy tắc

### Phân loại dữ liệu

| Loại | Dữ liệu | Xử lý |
|---|---|---|
| Safe | Không phát hiện dữ liệu nhạy cảm | Đi tiếp |
| Redacted | Email, số điện thoại, CCCD 12 số, CMND 9 số, hộ chiếu, visa, mã số thuế, số bảo hiểm, bằng lái, biển số xe, ngày sinh, số thẻ, số tài khoản, mã nhân viên, tên người, địa chỉ | Thay bằng nhãn như `[EMAIL]` rồi đi tiếp |
| Blocked | API key và token, mật khẩu, mã PIN/OTP/CVV, private key, tài liệu mật | Dừng, không gọi LLM |

Log chỉ ghi loại dữ liệu và số lượng, không ghi giá trị gốc.

### Quyết định

| Quyết định | Khi nào |
|---|---|
| **Accept** | JSON hợp lệ, syntax và safety không lỗi, logic đã được kiểm tra và đạt |
| **Fix** | Code sai cú pháp, sai logic, hoặc chưa kiểm tra được logic |
| **Reject** | Input invalid hoặc Blocked, JSON vẫn lỗi sau 2 lần retry, code không an toàn, không gọi được model |

- Chỉ bài discount có đáp án để kiểm tra logic. Yêu cầu khác cao nhất chỉ nhận Fix vì cần người xem lại, không có nghĩa là code sai.
- Với `review`, pipeline chạy test trên code đầu vào rồi so với kết luận của model. Code có lỗi thì model phải báo; code đúng thì model không được báo lỗi `medium` hoặc `high`.

### Bài discount

| Giá trị đơn hàng (đồng) | Ngày thường | Ngày lễ |
|---|---|---|
| Dưới 1.000.000 | 0% | 0% |
| Từ 1.000.000 đến dưới 5.000.000 | 5% | 10% |
| Từ 5.000.000 đến dưới 10.000.000 | 10% | 15% |
| Từ 10.000.000 | 15% | 18% (20% bị giới hạn) |

Ngày lễ gồm 01/01, 30/04, 01/05 và 02/09. Số tiền giảm được làm tròn xuống đến đồng. Giá trị âm phải báo lỗi.

## Báo cáo

| File | Nội dung |
|---|---|
| [model_comparison.md](reports/model_comparison.md) | So sánh Gemini và Groq, không dùng số liệu mock |
| [prompt_before_after.md](reports/prompt_before_after.md) | Khác biệt và kết quả giữa prompt `v1` và `v2` |
| [redaction.md](reports/redaction.md) | Kết quả phân loại 10 samples |
| [qa.md](reports/qa.md) | Syntax / Safety / Logic và quyết định của mọi lần chạy, bảng test discount |
| [json_validation.md](reports/json_validation.md) | 4 loại lỗi JSON và số lần retry |

Các báo cáo được sinh từ log trong `reports/logs/`, không sửa tay.

## Giới hạn

- **Redaction dùng regex nên có thể bỏ sót,** ví dụ: tên viết thường hoặc họ ít gặp khi câu không nói rõ là người; CMND, hộ chiếu, số tài khoản, ngày sinh không có nhãn đứng trước; mật khẩu chỉ có chữ hoặc có dấu cách; username, link mạng xã hội, IP nội bộ, lương, bệnh lý; dữ liệu mã hóa Base64 hoặc viết bằng chữ.
- **Một số giá trị cố ý được giữ nguyên để model không hiểu sai yêu cầu:** hạng khách hàng ("khách hàng Kim Cương"), khu vực ("ship đến TP HCM"), số tiền chuyển khoản, và email mẫu như `user@example.com`.
- **Redaction cũng có thể bắt nhầm,** ví dụ tên đường giống tên người, hoặc từ không dấu đứng ngay sau "mật khẩu là" và "password:".
- **Không phải sandbox hoàn chỉnh.** Code do model trả về được lọc lệnh nguy hiểm, chạy trong tiến trình riêng, giới hạn 5 giây và không có API key. Cách này giảm rủi ro, không loại bỏ hết.
- **Review chỉ kiểm tra có báo lỗi hay không,** nên model báo sai chỗ vẫn có thể đạt.
- **Số liệu so sánh chỉ để tham khảo,** vì mỗi mẫu chạy một lần.
- **Cách làm tròn** đang áp dụng cho số tiền giảm. Muốn đổi, sửa `discount_amount` trong `src/qa/discount_spec.py`, `prompts/context_discount.md` và code mẫu trong `src/runner/mock_client.py`.

## Attribution

Công cụ, mục đích sử dụng và phần đóng góp của nhóm cho từng phần việc được ghi trong [docs/ai_attribution.md](docs/ai_attribution.md).
