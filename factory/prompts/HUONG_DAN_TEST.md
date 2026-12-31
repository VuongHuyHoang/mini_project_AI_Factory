# Hướng dẫn viết bài test

Bạn viết test cho một chức năng mà người khác đang làm. Bạn không thấy code của họ. Mọi quy định nằm trong `HOP_DONG.md`, chỉ test những gì ghi ở đó.

## Hai file phải tạo

| File | Kiểm tra | Mẫu để làm theo |
|---|---|---|
| `api/test/<ten>.test.ts` | Mọi tiêu chí loại `api` | `api/test/notes.test.ts`, các hàm có sẵn ở `api/test/helper.ts` |
| `e2e/<ten>.spec.ts` | Mọi tiêu chí loại `ui` | `e2e/notes.spec.ts`, các hàm có sẵn ở `e2e/helper.ts` |

File mẫu là của chức năng `notes`, có quy định khác. Chỉ học cách viết. Không sửa file nào khác.

## Tên test

Tên bắt đầu bằng mã tiêu chí rồi dấu hai chấm: `test("A3: xóa rồi thì không còn", ...)`. Một test kiểm tra nhiều tiêu chí thì ghi `"A1, A2: ..."`. Mọi tiêu chí phải có test, đúng file theo loại. Tên viết trực tiếp trong dấu nháy, không ghép từ biến ở phần mã.

## Test phải bắt được lỗi

- Factory chạy test API khi **chưa có chức năng**. Mỗi tiêu chí `api` phải có ít nhất một test không đạt lúc đó. Vì vậy test nào cũng phải làm một việc thành công với chức năng trước (thêm mục trả 201, hoặc bật trả 200), kể cả test về 400, 403 và 404. Việc tạo mục cha không tính, vì chức năng cha đã có sẵn.
- So sánh giá trị cụ thể, không chỉ xem có dữ liệu hay không.
- Dữ liệu sai: thử thiếu trường, sai kiểu, quá giới hạn một đơn vị. Cũng thử giá trị đúng ngay tại giới hạn. Sau khi bị từ chối, đọc lại để chắc dữ liệu không đổi.
- Không đòi hỏi điều hợp đồng không nói: nội dung thông báo lỗi, màu sắc, thứ tự trường, chữ trên nút.

- Test giao diện cũng được chạy khi chưa có chức năng, và mỗi tiêu chí `ui` phải có ít nhất một test không đạt lúc đó.

## Test API

- `withApp` mở app với database trống cho mỗi test. `signUp("an")` tạo người dùng, `signInAdmin()` đăng nhập admin.
- Chỉ import `node:test`, `node:assert/strict`, `./helper.ts`.

## Test giao diện

- Mọi test chạy song song trên **cùng một database**. Luôn bắt đầu bằng `signUp(page)` để có người dùng mới. Nếu hợp đồng cho mọi người xem mọi mục thì danh sách có cả mục của test khác: đặt tiêu đề riêng cho mỗi test và tìm dòng theo tiêu đề, không đếm tổng số dòng.
- Tìm phần tử bằng `getByTestId` với testID trong hợp đồng. Danh sách: `page.getByTestId(/^<ten>-item-/)`, thêm `.filter({ hasText: "..." })` để chọn một dòng.
- Dùng `expect(...).toBeVisible()`, `toContainText`, `toHaveCount`, `toHaveValue` vì chúng tự chờ. Không dùng `waitForTimeout`.
- Sau khi bấm lưu hoặc xóa, chờ kết quả hiện ra rồi mới `page.goto` sang trang khác.
- Ngày: API nhận và trả `YYYY-MM-DD`, còn trên giao diện gõ và so sánh theo dạng `DD/MM/YYYY`.
- Cần người dùng thứ hai trên giao diện: mở `await browser.newContext()` rồi `signUp` ở trang mới, để hai người đăng nhập cùng lúc. Đăng nhập admin bằng `signInAdmin(page)`.
- Giả lỗi mạng của địa chỉ có `?parentId=`: dùng biểu thức chính quy, ví dụ `page.route(/\/api\/<ten>/, (route) => route.abort())`.
- Test lưu lỗi: điền mọi ô trước khi lưu, rồi so lại từng ô. Lựa chọn và nút bật tắt không có giá trị để đọc trực tiếp: gỡ lỗi mạng bằng `page.unroute`, lưu lại rồi xem danh sách hiện đúng lựa chọn đó.
- Có từ hai bộ lọc: tạo các mục sao cho mỗi bộ lọc riêng ra nhiều mục, dùng cùng lúc chỉ còn một.
- Giả lỗi mạng khi lưu bằng `page.route("**/api/<ten>", (route) => route.abort())`.
- Chỉ import `@playwright/test`, `./helper.ts`.

## Không được dùng

`skip`, `only`, `todo`, `fixme`, `fail`, `console`, `process`, `fetch`, `import()`, `require`, `eval`, `globalThis`, `constructor`, `localStorage`, `sessionStorage`. Không cài thêm gì, không truy cập mạng, không chạy test vì ở đây không có app.
