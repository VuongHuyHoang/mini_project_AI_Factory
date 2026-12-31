# Hướng dẫn thêm một chức năng

App gồm API (`api/`, Node 24, TypeScript chạy trực tiếp) và giao diện (`client/`, Expo, một bộ code cho web và Android).
Chức năng `notes` là mẫu đầy đủ. Hãy đọc các file của nó trước, rồi làm theo cùng cách.

## File được tạo hoặc sửa

Với chức năng tên `<ten>` (chữ thường, không dấu):

| File | Nội dung |
|---|---|
| `api/src/features/<ten>.ts` | Bảng dữ liệu và API. Tự được nạp, không cần đăng ký ở đâu |
| `api/test/<ten>.test.ts` | Test cho API |
| `client/src/parts/<ten>.tsx` | Chỉ khi hợp đồng ghi là mục con hoặc bật tắt, thay cho các màn hình ở dòng dưới. Xem `HUONG_DAN_QUAN_HE.md` |
| `client/app/(app)/<ten>/*.tsx` | Các màn hình. Tên file là đường dẫn: `index.tsx` là `/<ten>`, `[id].tsx` là `/<ten>/:id` |

Mục của chức năng ở trang chính (`client/src/nav.ts`) và tên hiển thị của trường trong thông báo lỗi (`api/src/labels.ts`) đã được thêm sẵn. Mọi file khác bị khóa: sửa sẽ bị khôi phục, file lạ sẽ bị xóa. Không cài thêm thư viện.

## API

- File chức năng có `export default { schema, routes } satisfies Feature`. Kiểu dữ liệu ở `api/src/feature.ts`.
- Đường dẫn là `/api/<ten>` cộng với `path` của route.
- `handler` nhận `{ db, user, params, query, body }`, trả `{ status, data }`. Người gọi luôn đã đăng nhập.
- Đọc dữ liệu bằng các hàm trong `api/src/validate.ts`, bộ lọc trên đường dẫn bằng `readFilter`. Trường bắt buộc không phải chữ thì bọc thêm `requireValue`. Dữ liệu sai: 400. Không tìm thấy: 404.
- Kiểm tra quyền ở mọi route có `:id`, theo mục Quyền trong hợp đồng của chức năng. Ở chức năng mẫu, dữ liệu của người khác trả 404 như không tồn tại.
- Dùng `roles: ["admin"]` cho route chỉ dành cho admin.
- Tên bảng là tên chức năng, dấu gạch nối đổi thành gạch dưới. Bảng luôn có cột `id` và `owner_id`, vì chức năng khác có thể gắn vào.
- Hợp đồng có `ownerName` thì lấy bằng `ownerName(db, ownerId)` trong `api/src/parent.ts`.
- SQL luôn dùng tham số `?`, không ghép chuỗi. SQLite không có kiểu boolean: lưu 0 hoặc 1, trả về `true` hoặc `false`.
- Tên cột trong JSON viết kiểu camelCase, ví dụ `createdAt`.

Chỉ được import `../feature.ts`, `../validate.ts` và `../parent.ts`. Trong test: `node:test`, `node:assert/strict`, `./helper.ts`.

## Giao diện

- Ghép màn hình từ các thành phần trong `client/src/ui/index.tsx`: `Screen`, `Form`, `Field`, `Toggle`, `ChoiceField`, `Button`, `DeleteButton`, `List`, `ListItem`, `Loading`, `EmptyText`, `ErrorText`.
- Màn hình của một mục đã có phải đặt `<Parts of="<ten>" id={id của mục} />` dưới nội dung, như chức năng mẫu. Các chức năng khác hiện phần của mình ở đó.
- Hợp đồng có dạng đọc cho mục của người khác thì dùng `ReadOnly`, và biết người đang dùng bằng `useSession().user`.
- Tải dữ liệu bằng `useLoad`, gửi dữ liệu bằng `request`, lưu xong thì rời màn hình bằng `useLeave`. Không gọi `fetch`.
- `Toggle` cho true/false. `ChoiceField` cho danh sách lựa chọn và cho bộ lọc. Ô số gửi `readInteger(text)`, giá trị có sẵn đưa vào ô bằng `String(value)`. Ô ngày gửi `readDate(text)`, đưa vào ô bằng `showDate(value)`, có `placeholder="31/12/2026"`.
- `List` tự có ô tìm kiếm và nút xem thêm khi danh sách dài. Không tự viết hai phần này. Đặt `ListItem` ngay trong `List`, không bọc trong thành phần khác.
- Hiện số và ngày trong danh sách bằng `showInteger(value)` và `showDate(value)`. Mỗi `ListItem` có `meta={showTime(item.createdAt)}`.
- Không tự đặt màu, cỡ chữ hay kích thước nút. Các thành phần đã tự chỉnh theo nơi đặt và bề ngang màn hình.
- Có đủ các trạng thái: đang tải, danh sách trống, lỗi. Khi lưu lỗi thì giữ nguyên nội dung người dùng đang viết.
- Lọc không ra kết quả thì hiện `EmptyText` với testID `<ten>-no-match`, khác với `<ten>-empty` khi chưa có mục nào.
- `testID` theo mẫu `<ten>-<phần tử>`: `<ten>-add`, `<ten>-save`, `<ten>-delete`, `<ten>-empty`, `<ten>-item-<id>`, `<ten>-<tên cột>` cho ô nhập, `<ten>-filter-<tên cột>` cho bộ lọc.
- Chữ trên giao diện viết tiếng Việt có dấu. Chỉ dùng thành phần chạy được cả trên web và Android.

Chỉ được import `react`, `react-native`, `expo-router`, các file cùng chức năng, và `api`, `session`, `useLoad`, `useLeave`, `ui`, `parts` trong `client/src/`.

## Không được dùng

`import()`, `import.meta`, `require`, `eval`, `Function`, `process`, `console`, `globalThis`, `constructor`, `fetch`, `XMLHttpRequest`, `WebSocket`, `localStorage`, `sessionStorage`. Không viết các từ này cả trong chú thích.

## Tự kiểm tra

Test API, chạy từ thư mục gốc của app: `node api/test/all.ts`. Factory cũng chạy riêng file test của chức năng, và file đó phải có test.
