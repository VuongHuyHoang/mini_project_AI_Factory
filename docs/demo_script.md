# Kịch bản demo (khoảng 4 phút 30 giây)

## Chuẩn bị

- Mở terminal ở thư mục repo, phóng to chữ. Mở sẵn README và 3 báo cáo ở các tab khác.
- **Đóng file `.env`**, không để lộ key khi quay.
- Chạy thử toàn bộ một lần trước khi quay, nhất là phần 3 vì cần mạng.
- Kiểm tra số liệu ở phần 5 còn khớp với `reports/model_comparison.md`.

## 1. Giới thiệu (0:00–0:30)

**Mở:** sơ đồ kiến trúc trong `README.md`.

> Đây là Safe AI Coding Assistant Pipeline. Công cụ nhận yêu cầu generate, debug hoặc review code. Trước khi gọi AI, pipeline kiểm tra input và che dữ liệu nhạy cảm. Sau khi AI trả lời, pipeline kiểm tra JSON, chạy test, rồi quyết định Accept, Fix hoặc Reject. Mọi lần chạy đều được ghi log.

## 2. Ba tình huống an toàn dữ liệu (0:30–1:30)

```powershell
python -m src.cli demo
```

> Phần này dùng mock, tức câu trả lời soạn sẵn, để ai clone repo cũng chạy được mà không cần API key.
>
> Safe: không có dữ liệu nhạy cảm, code đạt 120 trên 120 test nên Accept.
>
> Redacted: email và số điện thoại đã được che trước khi gửi cho model.
>
> Blocked: trong code có API key giả. Dòng "Gọi LLM" ghi KHÔNG, cho thấy pipeline dừng ngay, dữ liệu không được gửi đi.

## 3. Yêu cầu tự nhập với model thật (1:30–2:20)

```powershell
python -m src.cli generate --tool groq --request "Viết hàm tính discount cho đơn hàng, liên hệ minh@example.com"
```

> Bây giờ là model thật chạy trên Groq, với yêu cầu tôi tự nhập. Email đã bị che. Code do model viết được chạy trong tiến trình riêng với bộ test discount, và đây là kết quả.

**Nếu mất mạng hoặc quá tải:** đổi sang `--tool gemini`. Vẫn lỗi thì bỏ qua phần này và mở `reports/qa.md`, không dùng mock rồi nói là model thật.

## 4. Pipeline bắt lỗi của AI (2:20–3:10)

```powershell
python -m src.cli generate --request "Viết hàm tính discount" --scenario wrong_logic
```

> Đây là lỗi giả lập. Code quên giới hạn discount 18% nên chỉ đạt 110 trên 120 test. Quyết định là Fix, không phải Accept.

```powershell
python -m src.cli generate --request "Viết hàm tính discount" --scenario bad_json
```

> Còn ở đây model trả JSON lỗi. Pipeline retry 2 lần, vẫn lỗi nên Reject.

## 5. Test và báo cáo (3:10–4:00)

```powershell
python -m pytest
```

> Test tự động gồm các mốc 999.999, 1 triệu, 5 triệu, 10 triệu, ngày lễ, cap 18% và số âm.

**Mở:** `reports/model_comparison.md`, sau đó `reports/redaction.md`.

> Báo cáo được sinh từ log, không viết tay. Trên 7 yêu cầu có gọi model, Groq đạt logic 6, Gemini đạt 5. Gemini báo lỗi sai khi review một hàm đúng, và pipeline đã phát hiện. Một yêu cầu nằm ngoài bài discount nên không model nào được Accept. Mỗi mẫu chỉ chạy một lượt nên số liệu chỉ để tham khảo. Redaction phân loại đúng 10 trên 10 mẫu.

## 6. Attribution và kết luận (4:00–4:30)

**Mở:** `docs/ai_attribution.md` (phải điền xong trước khi quay).

> Dự án dùng Claude Code hỗ trợ viết code. Phần nhóm tự viết và chỉnh sửa được ghi ở cột cuối: ______ (nhóm tự điền).
>
> Hạn chế hiện tại: chỉ bài discount có đáp án để kiểm tra logic, và redaction dùng regex nên có thể bỏ sót. Cảm ơn mọi người đã theo dõi.

## Câu hỏi mentor có thể hỏi

| Câu hỏi | Trả lời ngắn |
|---|---|
| Vì sao yêu cầu khác không được Accept? | Chưa có đáp án để kiểm tra logic, nên cần người xem lại |
| Chạy code AI có nguy hiểm không? | Lọc lệnh nguy hiểm, chạy tiến trình riêng, timeout 5 giây, không truyền API key. Chưa phải sandbox hoàn chỉnh |
| Vì sao Groq chậm hơn? | Có thể gồm thời gian chờ do gói miễn phí giới hạn token mỗi phút |
| Làm tròn thế nào? | Round down số tiền giảm, dùng số nguyên. 1.234.567 × 5% = 61.728 |
