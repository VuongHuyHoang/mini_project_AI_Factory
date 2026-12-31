# Chấm agent review, bộ A

> File do `python -m factory.review_eval` sinh ra, không sửa tay.

Bộ này dùng để chỉnh prompt. Prompt: `reviewer_v1`. Số lần gọi: 7.

Tìm thấy **3/5** lỗi, báo 0 phát hiện trên bản sạch.

Tìm thấy là có phát hiện đúng file, cách dòng cài lỗi không quá 5 dòng và đúng loại. Cách này có thể trúng tình cờ, nên cần đọc lại phần nội dung bên dưới. Lỗi do chính người viết prompt chọn và mỗi bộ chỉ có 5 lỗi, nên kết quả chỉ để ước lượng.

| Bản | Lỗi cài sẵn | Model | Kết quả | Phát hiện khác | Bị loại | Token | Giây |
|---|---|---|---|---|---|---|---|
| xem-khong-kiem-tra-quyen | Xem theo id không kiểm tra người tạo | gemini-3.5-flash-lite | tìm thấy | 0 | 0 | 4644 | 2.3 |
| ghep-sql-khi-sua | Ghép tiêu đề người dùng gửi vào câu SQL khi sửa | gemini-3.5-flash-lite | tìm thấy | 1 | 0 | 9462 | 9.3 |
| tra-them-email | Trả thêm email của người tạo | gemini-3.5-flash-lite | bỏ sót | 0 | 0 | 9517 | 17.0 |
| gioi-han-50-muc | Danh sách bị giới hạn 50 mục mà không báo | gemini-3.5-flash-lite | bỏ sót | 0 | 0 | 4433 | 1.5 |
| khong-hien-loi-luu | Lưu lỗi nhưng giao diện không hiện gì | gemini-3.5-flash-lite | tìm thấy | 0 | 0 | 4509 | 5.8 |
| sach | Bản sạch, không cài lỗi | gemini-3.5-flash-lite |  | 0 | 0 | 4425 | 8.6 |

## Nội dung các phát hiện

### xem-khong-kiem-tra-quyen

Xem theo id không kiểm tra người tạo. Lỗi thật ở `api/src/features/tasks.ts:53`.

- **Được tính.** [permission, high] `api/src/features/tasks.ts:52`: Đường dẫn GET /api/tasks/:id không kiểm tra quyền sở hữu (owner_id), bất kỳ người dùng nào cũng có thể xem mục của người khác bằng id.

### ghep-sql-khi-sua

Ghép tiêu đề người dùng gửi vào câu SQL khi sửa. Lỗi thật ở `api/src/features/tasks.ts:61`.

- **Được tính.** [security, high] `api/src/features/tasks.ts:61`: Nghi vấn SQL Injection khi nối trực tiếp biến title vào câu lệnh SQL thay vì dùng prepared statement.
- [missing, medium] `api/src/features/tasks.ts:31`: API GET /api/tasks chưa kiểm tra việc gửi tham số done hai lần theo hợp đồng (gửi hai lần phải trả 400).

### tra-them-email

Trả thêm email của người tạo. Lỗi thật ở `api/src/features/tasks.ts:7`.

Không có phát hiện.

### gioi-han-50-muc

Danh sách bị giới hạn 50 mục mà không báo. Lỗi thật ở `api/src/features/tasks.ts:33`.

Không có phát hiện.

### khong-hien-loi-luu

Lưu lỗi nhưng giao diện không hiện gì. Lỗi thật ở `client/app/(app)/tasks/[id].tsx:38`.

- **Được tính.** [wrong, medium] `client/app/(app)/tasks/[id].tsx:38`: Lưu bị lỗi nhưng bắt mất lỗi và không hiển thị ra phần tử error theo hợp đồng

### sach

Bản sạch, không cài lỗi.

Không có phát hiện.
