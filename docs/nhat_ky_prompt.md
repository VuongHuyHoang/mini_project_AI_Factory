# Nhật ký sửa prompt

Mỗi lần model thật làm không đạt ghi một mục: chuyện gì xảy ra, nguyên nhân, sửa gì. Lần chạy nằm trong `~/ai-factory-runs/`.

| Ngày | Lần chạy | Chuyện gì xảy ra | Nguyên nhân | Đã sửa |
|---|---|---|---|---|
| 31/12/2026 | [review bộ A](../reports/factory/review-bo-a.md) | Agent review bỏ sót 2 trên 5 lỗi | Prompt không nhắc so kết quả API trả về với hợp đồng | `reviewer_v2`: thêm yêu cầu so các trường và số mục trả về |
| 31/12/2026 | `20261231-095300`, app 1 | Gemini trả đặc tả sai quy định cả 3 lần, chưa gọi Antigravity | **Chưa chắc chắn**, vì factory không lưu câu trả lời sai. Khả năng cao là mã của nhóm chi tiêu: factory chỉ nhận dạng `an-uong`, nhưng prompt và câu báo lỗi không nói rõ | Xem bên dưới |
| 31/12/2026 | `20261231-095536`, app 1 | Gemini mất kết nối nên Groq review, báo 5 phát hiện. AI đối chiếu với bộ khung và bài test: cả 5 đều sai | Agent review không được thấy các hàm và thành phần của bộ khung như `requireText`, `readFilter`, `DeleteButton`. Phần chấm trước đó chỉ chạy bằng Gemini, chưa chấm Groq | Chưa sửa. Giữ `reviewer_v2` cho cả 3 app để so được với nhau, xử lý ở việc 7 |

## `analyst_v1` thành `analyst_v2`

- **Trước:** "`value` là chữ thường không dấu, khác "all"."
- **Sau:** "`value` chỉ gồm chữ thường không dấu, số và dấu gạch nối, dài tối đa 30, ví dụ `an-uong`, khác "all". Chữ hiển thị để ở `label`."
- **Bằng code:** mã như `an_uong` hay `Ăn uống` được tự đổi thành `an-uong`. Câu báo lỗi gửi lại cho model cũng nói rõ như prompt.
- **Để lần sau biết chắc:** audit log ghi loại lỗi, câu trả lời bị từ chối được lưu trong `dac-ta-loi/` của lần chạy.

## Sửa sau app chi tiêu, ngày 31/12/2026

| Prompt | Trước | Sau |
|---|---|---|
| `reviewer_v2` thành `v3` | Chỉ nói file ngoài phần `code` là của bộ khung, coi như đúng | Có thẻ `framework` ghi từng hàm và thành phần của bộ khung làm gì, lấy tự động từ code. Nhắc xem thẻ này trước khi báo thiếu |
| `coder_v2` thành `v3`, `tester_v2` thành `v3` | Ngày gõ dạng `YYYY-MM-DD`, số tiền phải gõ liền | Lời prompt giữ nguyên, hướng dẫn và hợp đồng đổi: ngày gõ `DD/MM/YYYY`, số gõ được `1.250.000`, danh sách hiện theo kiểu Việt Nam |
| `analyst_v2` thành `v3` | Không đặt được giới hạn cho số | Có `min`, ví dụ 0 cho số không thể âm |

Phần đọc và hiện số, ngày nằm trong bộ khung và có test riêng, agent chỉ gọi hàm có sẵn.

## Chấm lại với `reviewer_v3`, ngày 31/12/2026

Gọi 14 lần. Bộ B đã dùng một lần nên kết quả này chỉ để so trước và sau.

| Model | Chạy trên | Kết quả |
|---|---|---|
| Gemini | [Bộ B](../reports/factory/review-bo-b-v3-gemini.md) | 4/5, không báo sai trên bản sạch. Bản ghép câu SQL lần này nêu đúng nguy cơ chèn câu SQL |
| Groq | [Bộ B](../reports/factory/review-bo-b-v3-groq.md) | 5 trên 6 bản không chạy được, vì prompt vượt giới hạn gói miễn phí (HTTP 413) |
| Groq | App chi tiêu | 6 phát hiện. 2 cái ghi "nặng" là sai: nói `optionalInteger` nhận chuỗi, trong khi nó từ chối. 1 cái tự mâu thuẫn về testID bộ lọc. 2 cái về dạng ngày chỉ đúng với hợp đồng mới, app được làm theo hợp đồng cũ. 1 cái là góp ý về giao diện |

**Quyết định:** agent review chỉ dùng Gemini, lỗi thì thử lại một lần, vẫn lỗi thì ghi "chưa review". Agent phân tích vẫn có Groq dự phòng.

**Chưa kiểm chứng bằng model thật:** Gemini với `reviewer_v3` trên một app thật, và agent lập trình có dùng đúng các hàm đọc số, ngày mới không.

## Phase 3B: dữ liệu có quan hệ, ngày 31/12/2026

| Prompt | Trước | Sau |
|---|---|---|
| `architect_v1` | Chưa có | Chọn `standalone`, `child` hoặc `toggle` cho từng chức năng. Không chắc thì để đứng riêng |
| `analyst_v3` thành `v4` | Bình luận, lượt thích bị ghi vào phần không làm | Tách thành chức năng riêng, lượt thích có `fields` rỗng. Không tự ghi quan hệ |
| `coder_v3` thành `v4` | | Đọc thêm `HUONG_DAN_QUAN_HE.md` khi là mục con hoặc bật tắt |
| `tester_v3` thành `v4` | | Mỗi test tự tạo mục cha theo hợp đồng |

Đã chạy bằng model thật với một app góp ý, lần chạy `20261231-111214`: quan hệ đúng cả 3, cả 3 chức năng đạt ngay lần đầu. Mới là một mẫu.

## Phase 3C: giao diện, ngày 31/12/2026

| Prompt | Trước | Sau |
|---|---|---|
| `analyst_v4` thành `v5` | Không nói về màu | Chọn một trong 6 bộ màu có sẵn cho app |
| `ui_reviewer_v1` | Chưa có | Xem ảnh chụp cỡ máy tính và điện thoại, chỉ báo điều thấy được trong ảnh, mỗi phát hiện trỏ tới một ảnh |

**Chưa kiểm chứng bằng model thật:** cả hai prompt, và việc `gemini-3.5-flash-lite` có nhận ảnh hay không.

## Phase 3D: gọn prompt của agent lập trình, ngày 31/12/2026

| Prompt | Trước | Sau |
|---|---|---|
| `coder_v4` thành `v5` | Hợp đồng nằm trong dòng lệnh, chức năng lớn có thể vượt giới hạn 32.000 ký tự của Windows | Hợp đồng nằm trong file `HOP_DONG.md` ở thư mục app, prompt nhắc đọc hết file này. File bị khóa, agent sửa thì factory khôi phục và yêu cầu làm lại. Bản giao không có file này |

**Chạy bằng model thật ngày 01/01/2027**, app thiết bị, lần chạy `20270101-150853`. Mới là một mẫu:

- `coder_v5`: đạt ngay lần đầu. Tên trường và quy định chỉ có trong `HOP_DONG.md`, code làm đúng nên agent đã đọc file này.
- `analyst_v5`: có chọn màu. Tự đặt 3 loại thiết bị mà không ghi vào phần giả định.
- `reviewer_v3`: không có phát hiện. Không báo ô "Tổng giá tiền" nằm ngoài đặc tả. Ô này do `HUONG_DAN_AGENT.md` bảo thêm `SummaryBar`.
- `ui_reviewer_v1`: `gemini-3.5-flash-lite` nhận được ảnh. 2 nhận xét đều thấy được trong ảnh: tên dài bị cắt trong ô nhập và tên app bị cắt trên điện thoại. Cả hai thuộc bộ khung chung.

## Phase 3D: sửa có chứng minh và hỏi lại, ngày 01/01/2027

| Prompt | Trước | Sau |
|---|---|---|
| `proof_v1` | Chưa có. Yêu cầu sửa gửi thẳng cho agent lập trình | Agent kiểm thử viết 1 đến 3 test `S1:` cho điều người dùng yêu cầu. Test phải hỏng với code hiện tại. Không đo được hoặc trái hợp đồng thì không tạo file và nêu lý do |
| `questioner_v1` | Chưa có. Thiếu thông tin thì agent phân tích tự giả định | Hỏi 0 đến 3 câu, chỉ hỏi điều làm đổi dữ liệu hoặc quyền, mỗi câu có 2 đến 4 gợi ý trả lời |

`coder_v5` không đổi. Khi sửa, phần yêu cầu có thêm tên các test chứng minh đang báo lỗi.

**Chạy `proof_v1` bằng model thật ngày 01/01/2027**, app thiết bị, lần chạy `20270101-150853`. Mới là một mẫu: viết đúng 1 test, chỉ tạo file cần dùng, tên test nói rõ kết quả cần có, test hỏng với bản cũ ngay lần viết đầu. Chưa thử trường hợp agent phải từ chối viết test.

**Chưa kiểm chứng bằng model thật:** `questioner_v1`.
