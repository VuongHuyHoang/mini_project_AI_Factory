# Safe AI Coding Assistant Pipeline

Mini project Internship 12/2026. **Hạn nộp: 28/12/2026.**
Trả lời, viết README và báo cáo bằng tiếng Việt. Giữ thuật ngữ kỹ thuật bằng tiếng Anh.

Nhãn trong file này:
- **[Đề bài]**: yêu cầu bắt buộc lấy từ slide, không được tự ý thay đổi.
- **[Đề xuất]**: lựa chọn thiết kế, có thể thay đổi nếu có lý do.

## 0. Phạm vi theo nhánh

- Nhánh `nang-cap-factory`: nâng cấp dự án thành AI factory. Đọc `docs/thiet_ke_factory.md` trước khi làm. Khi mâu thuẫn với mục 1 đến 10 và mục 12, theo bản thiết kế đó.
- Các nhánh khác: mini project cũ, áp dụng mục 1 đến 12.
- Mục 11 luôn áp dụng cho mọi nhánh.

Quy tắc riêng cho factory:

- Không sửa nhánh `main` và pipeline cũ trong `src/`. Code mới để riêng trong `factory/`.
- Chỉ dùng nguồn miễn phí và gói Google AI Pro sẵn có, không phát sinh phí.
- Không dùng đăng nhập Antigravity trong công cụ khác.
- App sinh ra đặt ngoài repo, chỉ dùng mock data.
- Hỏi trước khi cài phần mềm hoặc chạy model thật, và báo trước số lần gọi.

## 1. Mục tiêu [Đề bài]

- Xây dựng CLI hoặc web nhận yêu cầu coding: `debug`, `review`, `generate`.
- Pipeline: safety check → prompt chuẩn → LLM → JSON → validation.
- Mỗi output có quyết định Accept / Fix / Reject và audit log.
- Dùng chung pipeline và use case discount để benchmark giữa các team.
- Chỉ dùng mock data, không đưa dữ liệu confidential vào repo.

## 2. Thông tin dự án

- Nhóm 2 người, ngôn ngữ Python.
- 2 model để so sánh: Gemini API và Groq API.
- Mentor cho phép AI viết code, với điều kiện phải khai báo.
- Giao diện: CLI [Đề xuất], vì làm nhanh hơn web.

## 3. Các bước pipeline [Đề bài]

| Bước | Session | Kết quả cần có |
|---|---|---|
| 0. Requirement / backlog | Foundation | User stories, backlog |
| 1. Input Guard | S1 | Kiểm tra token/context, validation |
| 2. Classify & Redact | S3, S4 | 10 samples, redaction log |
| 3. Prompt Builder | S7 | Role / Context / Task |
| 4. Prompt Library | S8 | ≥ 3 versioned templates |
| 5. Model Runner | S2 | So sánh ≥ 2 models |
| 6. Structured Output | S9 | JSON schema validator |
| 7. QA/QC Gate | S5, S6 | Discount tests, QA log |
| 8. Audit & Attribution | S3 | Log tool / model / decision |

Luồng xử lý lỗi:
- Blocked → dừng pipeline, tuyệt đối không gọi LLM.
- Invalid JSON → retry có giới hạn → vẫn lỗi thì Reject.

## 4. Nghiệp vụ discount (test oracle) [Đề bài]

| Giá trị đơn hàng | Discount |
|---|---|
| < 1 triệu | 0% |
| 1 đến < 5 triệu | 5% |
| 5 đến < 10 triệu | 10% |
| ≥ 10 triệu | 15% |

- Ngày lễ 01/01, 30/04, 01/05, 02/09: cộng thêm 5% nếu đơn ≥ 1 triệu.
- Cap 18%.
- Round down đến đồng.
- Giá trị âm → error.

Các test bắt buộc:

| Đơn hàng (đồng) | Ngày thường | Ngày lễ |
|---|---|---|
| 999.999 | 0% | 0% |
| 1.000.000 | 5% | 10% |
| 5.000.000 | 10% | 15% |
| 10.000.000 | 15% | 18% (20% bị cap) |
| Số âm | error | error |

Test làm tròn bổ sung: 1.234.567 × 5% = 61.728,35 → 61.728.

[Đề xuất] Tính bằng số nguyên (`amount * percent // 100`), không dùng float. Round down áp dụng cho số tiền giảm; đặt logic này ở một chỗ để dễ sửa.

## 5. Tiêu chí đạt [Đề bài]

- **Redaction:** chạy 10 samples S4; Blocked phải dừng.
- **Prompt:** ≥ 3 versioned templates, có before/after.
- **JSON output:** bắt 4 lỗi: syntax, missing field, enum, length.
- **Business logic:** 999.999, 1tr, 5tr, 10tr, holiday, cap 18%, âm.
- **QA/QC:** 100% lần chạy có kết quả Syntax/Logic và Accept/Fix/Reject.
- **Attribution:** tool, purpose, phần người viết/sửa.
- **Demo:** 3 scenarios: safe / redacted / blocked.

Cách chấm: clone repo → run code → run tests. **Evidence phải do pipeline generate, không viết tay.**

## 6. Sản phẩm phải nộp [Đề bài]

- [ ] Pipeline chạy end-to-end bằng 1 lệnh
- [ ] Prompt Library ≥ 3 templates
- [ ] JSON Schema và validator
- [ ] Automated test suite
- [ ] README: setup, architecture, attribution
- [ ] `reports/`: model comparison, redaction, QA, JSON
- [ ] Demo 3–5 phút và evidence

## 7. Cấu trúc repo (theo slide, được phép thay đổi)

```
safe-ai-pipeline/
├── src/
│   ├── guard/        S1
│   ├── redact/       S3-S4
│   ├── prompt/       S7-S8
│   ├── runner/       S2
│   ├── validator/    S9
│   ├── qa/           S5-S6
│   └── audit/        S3
├── prompts/          versioned templates
├── schemas/          JSON schema
├── samples/          mock data
├── tests/
├── reports/          evidence
└── README.md
```

## 8. Thiết kế [Đề xuất]

- **Runner:** một interface chung, 3 bản cài đặt: `mock`, `gemini`, `groq`. Mặc định là `mock` để mentor chạy được khi không có API key. Tra tài liệu chính thức để lấy tên model và cách gọi SDK hiện tại, không đoán.
- **Report:** ghi rõ mỗi kết quả đến từ `mock` hay model thật. Không trình bày kết quả mock như kết quả so sánh model.
- **Redact:** phân loại Safe / Redacted / Blocked. Log chỉ ghi loại dữ liệu và số lượng, không ghi giá trị gốc.
- **Quyết định:** Accept khi JSON hợp lệ, syntax, safety và logic đều đạt. Fix khi JSON hợp lệ nhưng có lỗi sửa được, hoặc chưa kiểm tra được logic. Reject khi input invalid, bị Blocked, hết số lần retry, không gọi được model hoặc code không an toàn.
- **Yêu cầu ngoài bài discount:** cao nhất chỉ được Fix, kèm lý do cần người xem lại, vì không có đáp án để kiểm tra logic. Nhóm đã chốt.
- **Chạy code AI sinh ra:** kiểm tra syntax trước, sau đó chạy trong subprocess riêng có timeout, không truyền biến môi trường chứa API key.
- **Audit log:** JSONL gồm thời gian, run id, loại yêu cầu, model, prompt version, kết quả redaction, số lần retry, loại lỗi JSON, kết quả QA, quyết định và lý do, mã mẫu, thời gian chạy, số token.

## 9. Tiến độ

Phase 1 và 2 đã xong. Đang ở Phase 3: hoàn thiện evidence, attribution, demo và nộp bài. Việc còn lại xem trong `docs/backlog.md`.

Chạy test sau mỗi lần sửa. Sửa prompt hoặc samples thì phải chạy lại `evaluate` cho cả 3 tool rồi mới chạy `report`.

## 10. Phân chia công việc

**Claude Code làm:** code pipeline, prompt templates, schema, tests, code sinh report, backlog, bản nháp README và attribution, kịch bản demo.

**Người dùng làm:**
- Đối chiếu `samples/s4_samples.json` (AI soạn nháp) với tài liệu Session 4, sửa hoặc thay nếu cần.
- Tự quản lý API key trong `.env`.
- Cho phép trước mỗi lần chạy model thật. Claude Code chạy lệnh và báo trước số lần gọi.
- Đọc hiểu, sửa code và ghi đúng phần người viết/sửa trong attribution.
- Peer review, đưa lên GitHub, quay demo, nộp bài.

## 11. Quy tắc bắt buộc

- Không ghi API key trong code, log hay report. Tạo `.env.example`, đưa `.env` vào `.gitignore`.
- Không yêu cầu người dùng dán API key vào chat.
- Không viết tay hoặc bịa số liệu trong `reports/`.
- Không tự khẳng định phần nào do người viết; để trống cho người dùng điền.
- Chỉ commit hoặc push khi người dùng yêu cầu.

## 12. Cách hiểu đang áp dụng

- Round down áp dụng cho số tiền giảm, không phải số tiền phải trả.
- "So sánh ≥ 2 approaches" ở slide 4 là so sánh 2 model: Gemini và Groq.
