Hãy thêm chức năng quản lý công việc, tên là `tasks`, vào app trong thư mục hiện tại.

Trước khi viết, đọc `HUONG_DAN_AGENT.md` và các file của chức năng mẫu `notes`. Làm theo cùng cách. Chỉ tạo hoặc sửa các file mà hướng dẫn cho phép. Không cài thêm gì, không truy cập mạng.

## Dữ liệu

Một công việc gồm `id`, `title`, `done` (true hoặc false), `createdAt`, `ownerId`.

## API

| Đường dẫn | Kết quả |
|---|---|
| `GET /api/tasks` | 200, danh sách công việc của người gọi, mới nhất trước |
| `GET /api/tasks?done=true` hoặc `?done=false` | 200, chỉ các công việc đã xong, hoặc chưa xong. Giá trị khác: 400 |
| `POST /api/tasks` với `{title, done}` | 201, trả công việc vừa tạo. `done` không bắt buộc, mặc định `false` |
| `GET /api/tasks/:id` | 200, một công việc |
| `PUT /api/tasks/:id` với `{title, done}` | 200, trả công việc sau khi sửa. Trường không gửi thì giữ nguyên |
| `DELETE /api/tasks/:id` | 204 |

- `title` bắt buộc, từ 1 đến 200 ký tự sau khi bỏ khoảng trắng hai đầu. `done` phải là `true` hoặc `false`. Sai: 400.
- **Khác với `notes`:** mỗi người chỉ thấy công việc của mình, kể cả admin. Công việc của người khác: 404.

## Giao diện

- Trang chính có thêm mục "Công việc", testID `nav-tasks`, dẫn tới `/tasks`.
- `/tasks`: danh sách. Mỗi dòng có testID `tasks-item-<id>`, hiện tiêu đề và dòng chữ "Đã xong" hoặc "Chưa xong". Nút thêm: `tasks-add`. Khi chưa có công việc nào: `tasks-empty`.
- `/tasks/new`: ô nhập tiêu đề `tasks-title`, nút lưu `tasks-save`. Lưu xong thì về danh sách.
- `/tasks/<id>`: sửa công việc. Có `tasks-title`, `tasks-save`, và phần tử `tasks-done` mà mỗi lần bấm sẽ đổi giữa đã xong và chưa xong. Chỉ ghi lại khi bấm lưu. Nút xóa `tasks-delete`, xác nhận `tasks-delete-confirm`. Xóa xong thì về danh sách.
- Lưu lỗi thì ở lại màn hình, hiện lỗi và giữ nguyên nội dung đang viết.

## Test

Viết `api/test/tasks.test.ts` kiểm tra các quy định của API ở trên. Chạy `node api/test/all.ts` và sửa đến khi mọi test đạt.

Xong thì trả lời ngắn gọn các file đã tạo hoặc sửa.
