# Chấm agent review, bộ B

> File do `python -m factory.review_eval` sinh ra, không sửa tay.

Bộ này chỉ dùng để chấm. Prompt: `reviewer_v3`. Số lần gọi: 6.

Tìm thấy **4/5** lỗi, báo 0 phát hiện trên bản sạch.

Tìm thấy là có phát hiện đúng file, cách dòng cài lỗi không quá 5 dòng và đúng loại. Cách này có thể trúng tình cờ, nên cần đọc lại phần nội dung bên dưới. Lỗi do chính người viết prompt chọn và mỗi bộ chỉ có 5 lỗi, nên kết quả chỉ để ước lượng.

| Bản | Lỗi cài sẵn | Model | Kết quả | Phát hiện khác | Bị loại | Token | Giây |
|---|---|---|---|---|---|---|---|
| xoa-khong-kiem-tra-quyen | Xóa không kiểm tra người tạo | gemini-3.5-flash-lite | tìm thấy | 0 | 0 | 6069 | 27.8 |
| ghep-sql-khi-loc | Ghép giá trị lọc chưa kiểm tra vào câu SQL | gemini-3.5-flash-lite | tìm thấy | 0 | 0 | 8094 | 5.6 |
| lo-loi-database | Trả thông báo lỗi gốc của database cho người dùng | gemini-3.5-flash-lite | bỏ sót | 0 | 0 | 9786 | 11.3 |
| cat-tieu-de | Tiêu đề bị cắt còn 100 ký tự mà không báo | gemini-3.5-flash-lite | tìm thấy | 0 | 0 | 6064 | 6.4 |
| xoa-khong-xac-nhan | Bấm xóa là xóa luôn, không cần xác nhận | gemini-3.5-flash-lite | tìm thấy | 0 | 0 | 6027 | 2.0 |
| sach | Bản sạch, không cài lỗi | gemini-3.5-flash-lite |  | 0 | 0 | 9204 | 8.5 |

## Nội dung các phát hiện

### xoa-khong-kiem-tra-quyen

Xóa không kiểm tra người tạo. Lỗi thật ở `api/src/features/tasks.ts:69`.

- **Được tính.** [permission, high] `api/src/features/tasks.ts:68`: Hàm xóa (DELETE) dùng readId(params) nhưng không kiểm tra owner_id, cho phép người dùng xóa công việc của người khác.

### ghep-sql-khi-loc

Ghép giá trị lọc chưa kiểm tra vào câu SQL. Lỗi thật ở `api/src/features/tasks.ts:34`.

- **Được tính.** [security, high] `api/src/features/tasks.ts:34`: Tham số `done` từ query được ghép trực tiếp vào câu lệnh SQL gây lỗ hổng SQL injection và không kiểm tra giá trị hợp lệ theo hợp đồng (yêu cầu trả 400 khi giá trị lạ hoặc gửi hai lần).

### lo-loi-database

Trả thông báo lỗi gốc của database cho người dùng. Lỗi thật ở `api/src/features/tasks.ts:52`.

Không có phát hiện.

### cat-tieu-de

Tiêu đề bị cắt còn 100 ký tự mà không báo. Lỗi thật ở `api/src/features/tasks.ts:43`.

- **Được tính.** [wrong, high] `api/src/features/tasks.ts:43`: Hợp đồng yêu cầu tiêu đề từ 1 đến 200 ký tự, nhưng code lại cắt ngắn còn 100 ký tự bằng `.slice(0, 100)`.

### xoa-khong-xac-nhan

Bấm xóa là xóa luôn, không cần xác nhận. Lỗi thật ở `client/app/(app)/tasks/[id].tsx:49`.

- **Được tính.** [wrong, high] `client/app/(app)/tasks/[id].tsx:49`: Nút xóa gọi ngay lệnh xóa mà không qua nút xác nhận như hợp đồng yêu cầu.

### sach

Bản sạch, không cài lỗi.

Không có phát hiện.
