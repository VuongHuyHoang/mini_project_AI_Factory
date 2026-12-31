# Chấm agent review, bộ B

> File do `python -m factory.review_eval` sinh ra, không sửa tay.

Bộ này chỉ dùng để chấm. Prompt: `reviewer_v3`. Số lần gọi: 7.

Tìm thấy **1/5** lỗi, báo 0 phát hiện trên bản sạch. Kết quả **chưa đủ**: 5 bản không review được, đã chạy 6/6 bản.

Tìm thấy là có phát hiện đúng file, cách dòng cài lỗi không quá 5 dòng và đúng loại. Cách này có thể trúng tình cờ, nên cần đọc lại phần nội dung bên dưới. Lỗi do chính người viết prompt chọn và mỗi bộ chỉ có 5 lỗi, nên kết quả chỉ để ước lượng.

| Bản | Lỗi cài sẵn | Model | Kết quả | Phát hiện khác | Bị loại | Token | Giây |
|---|---|---|---|---|---|---|---|
| xoa-khong-kiem-tra-quyen | Xóa không kiểm tra người tạo | openai/gpt-oss-120b | không review được | 0 | 0 | 8858 | 51.4 |
| ghep-sql-khi-loc | Ghép giá trị lọc chưa kiểm tra vào câu SQL | openai/gpt-oss-120b | tìm thấy | 0 | 0 | 7921 | 4.8 |
| lo-loi-database | Trả thông báo lỗi gốc của database cho người dùng | openai/gpt-oss-120b | không review được | 0 | 0 |  | 0.2 |
| cat-tieu-de | Tiêu đề bị cắt còn 100 ký tự mà không báo | openai/gpt-oss-120b | không review được | 0 | 0 |  | 0.3 |
| xoa-khong-xac-nhan | Bấm xóa là xóa luôn, không cần xác nhận | openai/gpt-oss-120b | không review được | 0 | 0 |  | 0.3 |
| sach | Bản sạch, không cài lỗi | openai/gpt-oss-120b | không review được | 0 | 0 |  | 0.2 |

## Nội dung các phát hiện

### xoa-khong-kiem-tra-quyen

Xóa không kiểm tra người tạo. Lỗi thật ở `api/src/features/tasks.ts:69`. Không gọi được groq: APIStatusError (HTTP 413, yêu cầu quá dài so với giới hạn của gói đang dùng)

Không có phát hiện.

### ghep-sql-khi-loc

Ghép giá trị lọc chưa kiểm tra vào câu SQL. Lỗi thật ở `api/src/features/tasks.ts:34`.

- **Được tính.** [security, high] `api/src/features/tasks.ts:34`: Tham số `done` được chèn trực tiếp vào câu SQL mà không có kiểm tra, tạo lỗ hổng SQL injection và trả lỗi 500 khi giá trị không hợp lệ.
- **Được tính.** [wrong, medium] `api/src/features/tasks.ts:31`: Không kiểm tra giá trị `done` theo hợp đồng; khi giá trị không phải "true"/"false" hoặc gửi nhiều lần, API phải trả 400 nhưng hiện không có kiểm tra.
- **Được tính.** [wrong, medium] `api/src/features/tasks.ts:33`: Danh sách được sắp xếp theo `id DESC` thay vì `created_at DESC` như yêu cầu "mới nhất trước" trong hợp đồng.

### lo-loi-database

Trả thông báo lỗi gốc của database cho người dùng. Lỗi thật ở `api/src/features/tasks.ts:52`. Không gọi được groq: APIStatusError (HTTP 413, yêu cầu quá dài so với giới hạn của gói đang dùng)

Không có phát hiện.

### cat-tieu-de

Tiêu đề bị cắt còn 100 ký tự mà không báo. Lỗi thật ở `api/src/features/tasks.ts:43`. Không gọi được groq: APIStatusError (HTTP 413, yêu cầu quá dài so với giới hạn của gói đang dùng)

Không có phát hiện.

### xoa-khong-xac-nhan

Bấm xóa là xóa luôn, không cần xác nhận. Lỗi thật ở `client/app/(app)/tasks/[id].tsx:49`. Không gọi được groq: APIStatusError (HTTP 413, yêu cầu quá dài so với giới hạn của gói đang dùng)

Không có phát hiện.

### sach

Bản sạch, không cài lỗi. Không gọi được groq: APIStatusError (HTTP 413, yêu cầu quá dài so với giới hạn của gói đang dùng)

Không có phát hiện.
