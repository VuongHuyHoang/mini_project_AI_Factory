Trong thư mục hiện tại có file `server.mjs`, một API nhỏ đã có sẵn `/notes`. Hãy thêm `/tasks` để quản lý công việc, làm theo đúng cách của `/notes`.

Một công việc có dạng `{ "id": 1, "title": "Viết báo cáo", "done": false }`.

- `GET /tasks`: trả 200 và danh sách công việc.
- `POST /tasks` với `{ "title": "..." }`: trả 201 và công việc vừa tạo, `done` là `false`.
- `GET /tasks/:id`: trả 200 và công việc đó.
- `PUT /tasks/:id` với `title`, `done`, hoặc cả hai: chỉ đổi trường được gửi, trả 200 và công việc sau khi sửa.
- `DELETE /tasks/:id`: trả 204, không có nội dung.
- `title` thiếu khi tạo, hoặc rỗng, hoặc chỉ có khoảng trắng: trả 400.
- `done` được gửi nhưng không phải `true` hoặc `false`: trả 400.
- `id` không tồn tại: trả 404.

`/notes` phải hoạt động như cũ. Chỉ sửa `server.mjs`, giữ nguyên `createApp()`, không thêm thư viện, không tạo file mới, không chạy lệnh.
