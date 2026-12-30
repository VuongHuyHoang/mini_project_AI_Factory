# Hướng dẫn thêm một chức năng

App gồm API (`api/`, Node 24, TypeScript chạy trực tiếp) và giao diện (`client/`, Expo, một bộ code cho web và Android).
Chức năng `notes` là mẫu đầy đủ. Hãy đọc các file của nó trước, rồi làm theo cùng cách.

## File được tạo hoặc sửa

Với chức năng tên `<ten>` (chữ thường, không dấu):

| File | Nội dung |
|---|---|
| `api/src/features/<ten>.ts` | Bảng dữ liệu và API. Tự được nạp, không cần đăng ký ở đâu |
| `api/test/<ten>.test.ts` | Test cho API |
| `client/app/(app)/<ten>/*.tsx` | Các màn hình. Tên file là đường dẫn: `index.tsx` là `/<ten>`, `[id].tsx` là `/<ten>/:id` |
| `client/src/nav.ts` | Thêm một dòng để chức năng hiện ở trang chính |

Mọi file khác bị khóa: sửa sẽ bị khôi phục, file lạ sẽ bị xóa. Không cài thêm thư viện.

## API

- File chức năng có `export default { schema, routes } satisfies Feature`. Kiểu dữ liệu ở `api/src/feature.ts`.
- Đường dẫn là `/api/<ten>` cộng với `path` của route.
- `handler` nhận `{ db, user, params, query, body }`, trả `{ status, data }`. Người gọi luôn đã đăng nhập.
- Đọc dữ liệu bằng các hàm trong `api/src/validate.ts`. Dữ liệu sai: 400. Không tìm thấy: 404.
- Dữ liệu của người khác phải trả 404, giống như không tồn tại. Kiểm tra ở mọi route có `:id`.
- Dùng `roles: ["admin"]` cho route chỉ dành cho admin.
- SQL luôn dùng tham số `?`, không ghép chuỗi. SQLite không có kiểu boolean: lưu 0 hoặc 1, trả về `true` hoặc `false`.
- Tên cột trong JSON viết kiểu camelCase, ví dụ `createdAt`.

Chỉ được import `../feature.ts` và `../validate.ts`. Trong test: `node:test`, `node:assert/strict`, `./helper.ts`.

## Giao diện

- Ghép màn hình từ các thành phần trong `client/src/ui/index.tsx`: `Screen`, `Form`, `Field`, `Button`, `DeleteButton`, `List`, `ListItem`, `Loading`, `EmptyText`, `ErrorText`.
- Tải dữ liệu bằng `useLoad`, gửi dữ liệu bằng `request`, lưu xong thì rời màn hình bằng `useLeave`. Không gọi `fetch`.
- Có đủ các trạng thái: đang tải, danh sách trống, lỗi. Khi lưu lỗi thì giữ nguyên nội dung người dùng đang viết.
- `testID` theo mẫu `<ten>-<phần tử>`: `<ten>-add`, `<ten>-save`, `<ten>-delete`, `<ten>-empty`, `<ten>-item-<id>`, và `<ten>-<tên cột>` cho ô nhập. Trong `nav.ts` là `nav-<ten>`.
- Chữ trên giao diện viết tiếng Việt có dấu. Chỉ dùng thành phần chạy được cả trên web và Android.

Chỉ được import `react`, `react-native`, `expo-router`, các file cùng chức năng, và `api`, `session`, `useLoad`, `useLeave`, `ui` trong `client/src/`.

## Không được dùng

`import()`, `import.meta`, `require`, `eval`, `Function`, `process`, `globalThis`, `constructor`, `fetch`, `XMLHttpRequest`, `WebSocket`, `localStorage`, `sessionStorage`. Không viết các từ này cả trong chú thích.

## Tự kiểm tra

Test API, chạy từ thư mục gốc của app: `node api/test/all.ts`. Factory cũng chạy riêng file test của chức năng, và file đó phải có test.
