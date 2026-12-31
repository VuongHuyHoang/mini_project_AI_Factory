# Kế hoạch phase 3C: giao diện

Mục tiêu: app do factory tạo ra đẹp và dễ dùng hơn, có agent soát giao diện, và có trang web để dùng factory thay cho dòng lệnh.

## Đã chốt với người dùng

| Việc | Lựa chọn |
|---|---|
| Bố cục trang factory | Danh sách app bên trái, chi tiết bên phải |
| Phong cách trang factory | Nền sáng, gọn, màu chủ yếu để báo trạng thái |
| Giao diện app sinh ra | Chung khung, mỗi app một bộ màu |
| Agent soát giao diện | Chỉ góp ý, người dùng quyết định có sửa hay không |

## Việc 1. Nâng giao diện bộ khung

- Bộ màu nằm trong `factory/palettes.py`, có test độ tương phản. Agent phân tích chọn một bộ, người dùng đổi được khi duyệt đặc tả mà không cần gọi model.
- Sửa các điểm yếu đã thấy ở app góp ý: ô bình luận quá to, nút Sửa và Xóa chiếm hết chiều ngang, không hiện thời gian.
- Không thêm thư viện. Giữ nguyên `testID` và cách gọi các thành phần cũ.
- App đã tạo trước đó giữ nguyên bộ khung cũ.

## Việc 2. Agent soát giao diện

- Sau khi app đạt mọi bài test, factory mở app bằng dữ liệu giả, chụp các màn hình ở cỡ máy tính và điện thoại.
- Đo bằng code: màn hình có bị tràn ngang không.
- Gửi ảnh cho Gemini, một lần gọi cho cả app, tối đa hai lần khi lỗi. Phát hiện trỏ tới màn hình không có thật thì bị loại.
- Người dùng chọn phát hiện để giao agent lập trình sửa, dùng lại lệnh `fix`.

## Việc 3. Trang web của factory

- Chạy bằng `python -m factory.web`, chỉ mở trên máy này. Dùng thư viện có sẵn của Python, không cài thêm.
- Mọi thao tác đi qua đúng các lệnh CLI đã có, nên giữ nguyên các chốt chặn: Guard, bản xem trước số lần gọi, mỗi lúc một lần chạy.
- Việc có gọi model thật luôn hiện số lần gọi tối đa và chờ bấm đồng ý.

## Việc 4. Kiểm tra

- Test tự động cho từng phần, chạy trọn luồng bằng mock, thử trên trình duyệt ở cỡ máy tính và điện thoại, một lượt soát độc lập.
- Gọi Gemini thật để soát giao diện: chỉ khi người dùng cho phép.

## Việc 5. Trang dễ dùng hơn

- **Theo dõi:** chức năng thứ mấy, đang ở bước nào, còn khoảng bao lâu. Thời gian còn lại là ước tính từ thời gian thật của 10 lần chạy gần nhất, app thật và app chạy thử tính riêng. Trình duyệt báo khi app xong, bị lỗi hoặc cần duyệt.
- **Quyết định:** danh sách việc cần thử lấy từ đặc tả, bản đặc tả mới khác bản cũ ở đâu, ảnh nằm cạnh từng nhận xét giao diện, hạn mức Antigravity còn lại trước khi chạy (chỉ đọc số còn lại, không gọi model).
- **Quản lý:** đổi tên, ẩn, tìm app. Tên và dấu ẩn lưu trong `trang-web.json` của từng lần chạy, không đổi gì trong app.
- **Bộ khung:** `List` tự có ô tìm kiếm khi hơn 10 mục và nút xem thêm khi hơn 50 mục. App vẫn tải cả danh sách một lần, nên chưa hợp với danh sách hàng nghìn mục.
- **Phong cách:** lấy từ [template trên Refero](https://styles.refero.design/style/faec4b0c-cf93-4150-97de-0a8e7eed1840): nền chàm đậm, nút xanh tím, nút phụ trắng, bo góc lớn, tiêu đề rất đậm, khung bày ảnh. Không lấy logo, nhân vật 3D, font riêng và nền tối cho phần đọc.

## Việc 6. Bố cục dễ hiểu hơn

Lý do: cột trái liệt kê từng lần chạy (15 dòng, chỉ 3 app thật), và mỗi app có 6 tab không cho biết nên xem gì trước.

- **Cột trái:** Trang chính, App của tôi, Bản chạy thử, Đã dừng đã ẩn, Hướng dẫn. Mỗi app một dòng và một dấu trạng thái. App trùng tên thì thêm giờ tạo.
- **Trang chính:** việc cần người dùng làm, việc đang chạy, app đã dùng được, hạn mức. Hạn mức lấy từ nhật ký gần nhất, bấm Đọc lại thì hỏi Antigravity CLI, không gọi model.
- **Trang app:** 4 bước Mô tả app, Viết app, Dùng thử, Duyệt. Trang tự mở bước đang làm. Ảnh, góp ý và yêu cầu sửa nằm chung ở bước Dùng thử. Bảng từng bước, nhật ký, số lần gọi nằm trong Chi tiết kỹ thuật.
- **Chữ:** trên trang gọi đặc tả là "mô tả app", review là "kiểm tra lại". Lệnh CLI và code giữ tên cũ.

## Chưa làm

Chạy nhiều app cùng lúc, tự duyệt thay người dùng, giao diện tối, mở trang factory cho máy khác truy cập.

## Kết quả, ngày 31/12/2026

- Chạy trọn luồng bằng mock ngay trên trang web: tạo app, đổi màu, duyệt đặc tả, viết app, chụp 12 ảnh, giao sửa, dừng, bỏ việc sửa, dùng thử, duyệt app.
- Lượt soát độc lập tìm được 11 lỗi, đã sửa hết. Nặng nhất: chuyển sang app khác trong lúc hộp xác nhận mở thì lệnh có thể chạy trên app kia. Giờ mỗi lần xem trước có một mã gắn với đúng lệnh, đúng app và trạng thái của nó, không khớp thì không chạy.
- Chưa chạy bằng model thật: agent soát giao diện và `analyst_v5`. Agent lập trình thật cũng chưa làm app nào trên bộ khung mới.
