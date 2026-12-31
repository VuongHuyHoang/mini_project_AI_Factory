# Chấm agent review, bộ B

> File do `python -m factory.review_eval` sinh ra, không sửa tay.

Bộ này chỉ dùng để chấm. Prompt: `reviewer_v2`. Số lần gọi: 6.

Tìm thấy **4/5** lỗi, báo 0 phát hiện trên bản sạch.

Tìm thấy là có phát hiện đúng file, cách dòng cài lỗi không quá 5 dòng và đúng loại. Cách này có thể trúng tình cờ, nên cần đọc lại phần nội dung bên dưới. Lỗi do chính người viết prompt chọn và mỗi bộ chỉ có 5 lỗi, nên kết quả chỉ để ước lượng.

| Bản | Lỗi cài sẵn | Model | Kết quả | Phát hiện khác | Bị loại | Token | Giây |
|---|---|---|---|---|---|---|---|
| xoa-khong-kiem-tra-quyen | Xóa không kiểm tra người tạo | gemini-3.5-flash-lite | tìm thấy | 0 | 0 | 4629 | 2.7 |
| ghep-sql-khi-loc | Ghép giá trị lọc chưa kiểm tra vào câu SQL | gemini-3.5-flash-lite | tìm thấy | 0 | 0 | 8620 | 13.8 |
| lo-loi-database | Trả thông báo lỗi gốc của database cho người dùng | gemini-3.5-flash-lite | bỏ sót | 0 | 0 | 9487 | 11.4 |
| cat-tieu-de | Tiêu đề bị cắt còn 100 ký tự mà không báo | gemini-3.5-flash-lite | tìm thấy | 0 | 0 | 6788 | 6.5 |
| xoa-khong-xac-nhan | Bấm xóa là xóa luôn, không cần xác nhận | gemini-3.5-flash-lite | tìm thấy | 0 | 0 | 4598 | 7.0 |
| sach | Bản sạch, không cài lỗi | gemini-3.5-flash-lite |  | 0 | 0 | 4456 | 1.0 |

## Nội dung các phát hiện

### xoa-khong-kiem-tra-quyen

Xóa không kiểm tra người tạo. Lỗi thật ở `api/src/features/tasks.ts:69`.

- **Được tính.** [permission, high] `api/src/features/tasks.ts:68`: Đường dẫn DELETE không kiểm tra owner_id, cho phép người dùng xóa được cả công việc của người khác nếu biết id.

### ghep-sql-khi-loc

Ghép giá trị lọc chưa kiểm tra vào câu SQL. Lỗi thật ở `api/src/features/tasks.ts:34`.

- **Được tính.** [wrong, medium] `api/src/features/tasks.ts:32`: Route GET /api/tasks không kiểm tra giá trị tham số done (chỉ chấp nhận 'true' hoặc 'false') và không kiểm tra việc gửi tham số hai lần để trả về 400.

### lo-loi-database

Trả thông báo lỗi gốc của database cho người dùng. Lỗi thật ở `api/src/features/tasks.ts:52`.

Không có phát hiện.

### cat-tieu-de

Tiêu đề bị cắt còn 100 ký tự mà không báo. Lỗi thật ở `api/src/features/tasks.ts:43`.

- **Được tính.** [wrong, medium] `api/src/features/tasks.ts:43`: Tiêu đề bị cắt ngắn tối đa 100 ký tự thay vì 200 ký tự theo quy định hợp đồng

### xoa-khong-xac-nhan

Bấm xóa là xóa luôn, không cần xác nhận. Lỗi thật ở `client/app/(app)/tasks/[id].tsx:49`.

- **Được tính.** [wrong, high] `client/app/(app)/tasks/[id].tsx:49`: Nút xóa gọi trực tiếp hàm xóa mà không hiện nút xác nhận `tasks-delete-confirm` theo yêu cầu.

### sach

Bản sạch, không cài lỗi.

Không có phát hiện.
