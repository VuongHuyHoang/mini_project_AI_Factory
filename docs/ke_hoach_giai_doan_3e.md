# Kế hoạch phase 3E: làm lại giao diện factory

Trạng thái: **xong phần code cả 3 đợt ngày 02/01/2027**, chờ người dùng xem và góp ý. Kết quả ở mục 11.

Mục tiêu: trang factory trở thành một bảng theo dõi app, có 7 robot là 7 agent. Mở ra là biết việc nào đang chờ mình, agent nào đang làm gì, và đủ đẹp để demo.

Nguồn: hỏi đáp 3 vòng với người dùng ngày 02/01/2027, [video mẫu](https://www.facebook.com/reel/1178862135131803) (bản demo sản phẩm Zoes) và skill `ui-ux-pro-max`. Mẫu robot cử động: mở file [mau_robot.html](mau_robot.html) bằng trình duyệt.

## 1. Đã chốt với người dùng

| Việc | Lựa chọn |
|---|---|
| Mục tiêu | Dễ hiểu, đẹp để demo, thấy rõ từng agent làm gì |
| Người dùng | Người dùng chính, mentor xem khi demo |
| Bố cục | Giống mẫu: cột trái là agent, bên phải là bảng 4 cột |
| Một thẻ | Một app, có dòng "Xong 2/3 chức năng" |
| Linh vật | Robot nhà máy, tên đặt theo việc, mỗi robot có động tác riêng |
| Chuyển động | Mượt và sống động, nhưng chỉ chạy khi có việc thật |
| Nền | Sáng mặc định, có nút đổi sáng/tối |
| Mở một app | Khung trượt từ bên phải, rộng khoảng 60%, có nút Mở rộng, nút việc chính cố định ở đáy |
| Tạo app | Nút ở góc trên và dấu "+" ở cột Mô tả, mở cùng khung trượt |
| Bản chạy thử | Mặc định ẩn khỏi bảng, có nút lọc. App đã dừng hoặc đã ẩn nằm trong menu |
| Chức năng ít dùng | Gom vào menu, không xóa chức năng nào |
| Xem lại | Tua nhanh một lần chạy cũ từ nhật ký thật |
| Cách làm | 3 đợt, xem và duyệt sau mỗi đợt. Trang cũ vẫn dùng được trong lúc làm |

## 2. Không đổi

- Cách factory chạy, các lệnh CLI, số lần gọi model và các bước xin phép. Trang chỉ hiển thị khác đi.
- Các chốt chặn của trang: chỉ mở trên máy này, CSP `default-src 'self'`, xem trước số lần gọi rồi mới chạy, không dùng `innerHTML`.
- HTML, CSS, JS thuần. Không cài thêm thư viện, không tải font.
- Không động tới `main`, pipeline cũ và các app đã tạo.
- **Cả phase này không gọi model thật.** Kiểm tra bằng bản chạy thử và nhật ký có sẵn.

## 3. Trang mới trông thế nào

```
+----------------+---------------------------------------------------------------+
| AI Factory     |  Bảng app     [Tìm app]      Hạn mức 86%  [Tạo app] [☀/☾] [⋯] |
|                +---------------+---------------+---------------+---------------+
| AGENT          | ○ Mô tả  1  + | ◐ Viết app  1 | ◉ Dùng thử  2 | ✓ Đã duyệt  1 |
| [r] Hỏi lại    | +-----------+ | +-----------+ | +-----------+ | +-----------+ |
| [r] Viết mô tả | |Sổ khách   | | |Đặt phòng  | | |Thiết bị   | | |Công việc  | |
| [r] Kiến trúc  | |Chờ bạn    | | |Viết code  | | |Đã thử 0/6 | | |Mở app     | |
| [r] Viết test  | |duyệt      | | |2/3 ====[r]| | |Chờ bạn thử| | |           | |
| [r] Viết code  | +-----------+ | +-----------+ | +-----------+ | +-----------+ |
| [r] Xem code   |               |               |               |               |
| [r] Xem g.diện |               |               |               |               |
| Trạm kiểm tra  |               |               |               |               |
+----------------+---------------+---------------+---------------+---------------+
```

### Cột trái: agent

Mỗi dòng có robot, tên và việc đang làm, ví dụ "Đặt phòng họp: viết code, 2 phút". Robot rảnh thì ghi "Đang nghỉ".

| Robot | Bước trong nhật ký | Động tác khi làm |
|---|---|---|
| Hỏi lại | `ask` | Nghiêng đầu, dấu hỏi bật lên |
| Viết mô tả | `analyst` | Cầm bút viết |
| Kiến trúc | `architect` | Xoay thước đo |
| Viết test | `tester` | Lắc ống nghiệm |
| Viết code | `coder` | Gõ máy tính |
| Xem code | `review` | Soi kính lúp |
| Xem giao diện | `review_ui` | Quét cọ |

**Trạm kiểm tra** là dòng thứ 8, vẽ như một cái máy, không phải robot. Nó lo các bước `test_checks`, `checks`, `release`, `shots`. Các bước này là code của factory chứ không phải AI, mà lại chiếm nhiều thời gian, nên phải hiện riêng cho đúng sự thật.

### Bốn cột và cách xếp thẻ

| Cột | Trạng thái của app |
|---|---|
| Mô tả | đang soạn mô tả, chờ trả lời câu hỏi, chờ duyệt mô tả |
| Viết app | đang làm, đang sửa, tạm dừng, chưa đạt, bị ngắt |
| Dùng thử | chờ dùng thử và duyệt |
| Đã duyệt | đã duyệt |

- Trong mỗi cột, thẻ đang chạy lên đầu để luôn thấy robot, rồi tới thẻ **chờ bạn**, có nhãn chữ rõ ràng, không chỉ dùng màu.
- Thẻ tự chuyển cột. Không kéo bằng tay, vì vị trí là kết quả thật của factory.
- Thẻ đang làm có thanh tiến độ, tên bước và thời gian còn lại ước tính.
- Cột trống có một dòng chỉ dẫn, ví dụ "Chưa có app. Bấm + để tạo".

### Khung trượt của một app

- **Đầu khung:** tên app, trạng thái, nút Mở rộng, nút Đóng và nút "⋯" (đổi tên, mở thư mục, tải ZIP, nhân bản, ẩn, xem lại).
- **Dải 4 bước:** Mô tả, Viết app, Dùng thử, Duyệt. Mở ra đúng bước đang làm.
- **Nội dung:** đủ mọi thứ trang cũ đang có ở từng bước. Ba tab con của bước Dùng thử gộp thành một trang cuộn: việc cần thử, ảnh, góp ý và yêu cầu sửa. Chi tiết kỹ thuật nằm cuối, đóng sẵn.
- **Đáy khung:** một nút việc chính, ví dụ "Mở app", "Duyệt và viết app", và tối đa một nút phụ.
- Đóng bằng Esc, nút Đóng hoặc bấm ra ngoài. Chữ đang viết dở được giữ lại.

### Menu "⋯" của trang

Thống kê, Kiểm tra hệ thống và dung lượng, App đã dừng và đã ẩn, Hướng dẫn. Lọc bản chạy thử nằm cạnh ô tìm. Ctrl+K vẫn dùng được.

### Chữ trên trang

Mock → "Chạy thử", Doctor → "Kiểm tra máy", tok → "token". Bỏ chữ SSE. Từ kỹ thuật chỉ còn trong Chi tiết kỹ thuật.

## 4. Màu và chữ

Theo mẫu: bề mặt trung tính, màu chỉ dùng cho cột, robot và trạng thái. Giữ màu chàm cho nút chính.

| Vai trò | Sáng | Tối |
|---|---|---|
| Nền trang / cột / thẻ | `#FFFFFF` / `#F4F4F6` / `#FFFFFF` | `#0F0F11` / `#17171A` / `#1F1F23` |
| Chữ chính / phụ | `#17181C` / `#5C5F6B` | `#F2F2F4` / `#A3A5B0` |
| Nút chính | `#4F5BD5`, chữ trắng | `#8B95FF`, chữ `#0F0F11` |
| Cột Viết app / Dùng thử / Đã duyệt | `#C2410C` / `#1D4ED8` / `#6D28D9` | `#FB923C` / `#7CB7FF` / `#B9A5FF` |
| Chờ bạn | `#92400E` trên `#FEF3C7` | `#FBBF24` trên `#33270A` |
| Lỗi | `#BE123C` | `#FB7185` |

Đã tính độ tương phản của từng màu chữ trên cả ba nền: thấp nhất là 4,71, đạt mức tối thiểu 4,5. Cột Mô tả dùng màu chữ phụ.

- Font giữ như hiện tại: Be Vietnam Pro nếu máy có, không thì Segoe UI. Chữ nhỏ nhất 12px.
- Bo góc: nút 8px, thẻ 10px, khung trượt 16px. Chỉ thẻ đang bay và khung trượt có bóng đổ.

Gợi ý của `ui-ux-pro-max` không dùng: nền tối làm mặc định (trái lựa chọn của người dùng), font chữ kiểu lập trình (chưa kiểm tra dấu tiếng Việt) và thư viện GSAP (phải cài thêm).

## 5. Chuyển động

| Lúc nào | Robot và thẻ làm gì | Thời gian |
|---|---|---|
| Không có việc | Robot đứng, chớp mắt, thở nhẹ. Rảnh 5 phút thì ngủ | Lặp chậm |
| Nhận việc | Robot chạy từ cột trái tới thẻ | 0,9 giây |
| Đang làm | Động tác riêng của robot đó, đứng ở góc thẻ | Lặp |
| Đổi agent | Robot cũ về chỗ, robot mới chạy ra | 0,9 giây |
| Sang cột mới | Thẻ bay sang cột, robot chạy theo | 0,7 giây |
| Đạt | Robot nhảy mừng | 1,6 giây |
| Chưa đạt | Robot gãi đầu, thẻ hiện lý do | 1,2 giây |
| Người dùng duyệt app | Vài ngôi sao nhỏ quanh thẻ | 0,8 giây |
| Mở / đóng khung trượt | Trượt từ phải | 0,26 / 0,18 giây |

- Chỉ đổi `transform` và `opacity` để không giật.
- Có việc mới giữa chừng thì chuyển động cũ dừng ngay, thẻ về đúng chỗ. Vị trí thật luôn lấy từ dữ liệu, không lấy từ chuyển động.
- Trang đang ẩn hoặc vừa mở lại thì đặt thẳng vào chỗ đúng, không chạy bù.
- Máy bật chế độ giảm chuyển động thì robot đứng yên, thẻ hiện ngay ở cột mới.

`ui-ux-pro-max` khuyên không lặp chuyển động để trang trí. Vì người dùng muốn robot sống động, robot rảnh vẫn cử động nhưng rất nhẹ, chỉ robot đang làm mới động mạnh.

## 6. Xem lại một lần chạy

- Lấy từ `audit.jsonl`: agent nào, bắt đầu lúc nào, mất bao lâu, đạt hay không.
- Bỏ khoảng chờ người dùng và chờ hạn mức. Mỗi bước dài ít nhất 1,5 giây, cả lần chạy khoảng 30 đến 60 giây.
- Có nút dừng, chạy tiếp, tốc độ 1x và 2x. Luôn hiện dải chữ **"Đang xem lại lần chạy ngày …, không phải đang chạy thật"** và thời gian thật của từng bước.
- Không gọi model, không ghi gì vào thư mục app. Có việc thật bắt đầu thì tự thoát.

## 7. Cách làm

Người dùng cho làm liền cả 3 đợt nên bỏ bước `/moi`: trang mới nằm ngay ở `/`, trang cũ ở `/cu`. Chỉ xóa trang cũ khi người dùng đồng ý.

| File | Việc |
|---|---|
| `factory/web/crew.py` (mới) | `column(state, run)`: thẻ nằm cột nào. `actor(run, log, state, job)`: agent nào đang làm, từ nhật ký |
| `factory/web/replay.py` (mới) | `events(run, log)`: danh sách bước để xem lại |
| `factory/web/view.py` | `runs()` trả thêm `column`, `actor`, `done`, `total`, `waiting` (chữ "Chờ bạn…") |
| `factory/web/server.py` | Phục vụ file mới, thêm `GET /api/replay/<id>` |
| `static/index.html`, `static/board.css` (mới) | Khung trang, màu, kiểu chữ |
| `static/cu.html`, `static/app.js`, `static/app.css` | Trang cũ, mở ở `/cu` |
| `static/core.js`, `static/parts.css` (mới) | Phần hai trang dùng chung: gọi lệnh, nhận dữ liệu, nút, ô nhập, hộp thoại |
| `static/main.js` (mới) | Nhận dữ liệu, điều hướng, phím tắt |
| `static/board.js` (mới) | Cột và thẻ. Cập nhật từng thẻ, không vẽ lại cả trang |
| `static/robot.js`, `static/robot.css` (mới) | Vẽ 7 robot, trạm kiểm tra và các trạng thái |
| `static/motion.js` (mới) | Robot chạy, thẻ bay, sao khi duyệt |
| `static/player.js` (mới) | Thanh xem lại |
| `static/drawer.js` (mới) | Khung trượt, dùng `<dialog>` có sẵn của trình duyệt |
| `static/run.js`, `pages.js`, `dialogs.js`, `dom.js` | Dùng lại phần nội dung từng bước, chỉ tách ra để cả hai trang cùng gọi |

Điểm kỹ thuật khó nhất: trang cũ vẽ lại toàn bộ mỗi lần có dữ liệu mới, làm chuyển động bị ngắt. Trang mới giữ nguyên từng thẻ và robot, chỉ đổi phần thay đổi.

### Đợt 1. Bảng và robot đứng đúng trạng thái

- [x] Test trước: mỗi trạng thái của app vào đúng cột, kể cả đang sửa, bị ngắt, đợi hạn mức
- [x] Test trước: `actor` trả đúng agent ở từng bước, gồm lúc vừa tạo app khi chưa có mã lần chạy. Không xác định được thì trả rỗng, không đoán
- [x] `crew.py`, dữ liệu mới trong `view.py`
- [x] Trang mới: cột agent, 4 cột, thẻ, tìm, lọc bản chạy thử, đổi sáng/tối
- [x] 7 robot và trạm kiểm tra, có cử động tại chỗ
- [x] ~~Bấm thẻ tạm thời mở trang cũ của app đó~~ Bỏ, vì đợt 2 làm liền

Xong khi: mở trang thấy đúng app thật, chạy một app bằng bản chạy thử thì đúng robot sáng lên ở từng bước.

### Đợt 2. Khung trượt và đủ chức năng

- [x] Khung trượt: 4 bước, nút chính ở đáy, Mở rộng, Esc, trả con trỏ về thẻ cũ
- [x] Tạo app, trả lời câu hỏi, sửa và duyệt mô tả
- [x] Dùng thử, ảnh, góp ý, yêu cầu sửa, duyệt
- [x] Menu: thống kê, hệ thống, app đã dừng, hướng dẫn, Ctrl+K
- [x] Đối chiếu từng nút của trang cũ với trang mới, ghi bảng để chắc không mất chức năng
- [x] Chuyển `/` sang trang mới

Xong khi: làm trọn một app chạy thử từ tạo tới duyệt mà không cần mở trang cũ.

### Đợt 3. Chuyển động, xem lại, nền tối, điện thoại

- [x] Robot chạy tới thẻ, thẻ bay sang cột, nhảy mừng, gãi đầu, sao khi duyệt
- [x] Test trước: `replay.py` bỏ khoảng chờ, giữ đúng thứ tự, không ghi file
- [x] Nút Xem lại với lần chạy thật của app thiết bị
- [x] Nền tối đủ mọi màn hình
- [x] Điện thoại: 4 cột thành 4 tab có số lượng, cột agent thu thành một dải chỉ hiện robot đang làm, khung trượt đầy màn hình
- [x] Soát theo danh sách của `ui-ux-pro-max`
- [ ] Xóa trang cũ nếu người dùng đồng ý

Xong khi: xem lại app thiết bị chạy trọn từ đầu tới cuối không giật, và trang dùng được ở cỡ 390px.

## 8. Kiểm tra mỗi đợt

- Toàn bộ test của `tests_factory` và test pipeline cũ.
- Mở trình duyệt thật: 1440px, 1024px, 390px, nền sáng và tối, không tràn ngang, không lỗi console hay CSP.
- Dùng được bằng bàn phím, viền chọn luôn thấy rõ. Trình đọc màn hình chỉ nghe một câu khi đổi bước, không đọc từng cử động.
- Chế độ giảm chuyển động.
- Chạy bảng với 30 thẻ để chắc không giật.

## 9. Điểm cần biết trước

- **Thường chỉ một robot làm việc.** Factory làm lần lượt, khác với mẫu có 4 agent cùng lúc. Cho nhiều agent chạy song song là việc khác, tốn hạn mức nhanh hơn, không nằm trong phase này.
- **Lúc AI đang viết, trang không biết nó đang sửa file nào.** Thẻ chỉ ghi tên bước, không bịa "đang sửa file X" như mẫu.
- **Khung trượt 60% vẫn có thể chật** với mô tả app dài. Nút Mở rộng là cách xử lý.
- **Không sao chép Zoes:** không dùng tên, logo, hình linh vật của họ. Chỉ lấy ý tưởng bảng có linh vật.

## 10. Chưa làm

Chạy nhiều app cùng lúc, kéo thẻ bằng tay, âm thanh, sửa giao diện của app sinh ra (4 điểm của bộ khung để riêng).

## 11. Kết quả ngày 02/01/2027

Không gọi model thật, không cài thêm phần mềm.

**Đối chiếu nút.** Một đoạn script mở 15 màn hình ở cả hai trang và so tên mọi nút, liên kết, ô nhập. Không chức năng nào bị mất. Những chỗ đổi nơi đứng hoặc đổi tên:

| Trang cũ | Trang mới |
|---|---|
| Trang chính, danh sách app bên trái | Bảng 4 cột, bấm vào thẻ |
| Nút "Dùng thử: tên app" ở trang chính | Bấm thẻ ở cột Dùng thử |
| ZIP ở trang chính | Menu "⋯" của app, Tải ZIP |
| Nhân bản, Đổi tên, Ẩn | Menu "⋯" của app |
| Thống kê, Hệ thống, Hướng dẫn, Đã dừng/đã ẩn | Menu "⋯" của trang |
| Kiểm tra hệ thống | Menu "⋯" của trang, Máy và dung lượng |
| Bản chạy thử (trang riêng) | Nút lọc "Bản chạy thử (n)" trên bảng |
| Ba thẻ con trong Dùng thử | Một trang cuộn |
| Giao diện Sáng/Tối/Theo máy | Nút mặt trăng, và "Nền theo máy" trong menu |
| Thu gọn cột trái | Thu gọn cột agent |

**Kiểm tra trên trình duyệt:**

| Việc | Kết quả |
|---|---|
| 1440, 1024, 390px, nền sáng và tối | Không tràn ngang, chữ từ 12px, độ tương phản từ 4,5, nút trên điện thoại từ 44px |
| Bàn phím | Tab, Enter, Esc, Ctrl+K, phím 1 đến 4 đều chạy. Đóng khung thì con trỏ về đúng thẻ |
| Bản nháp | Đóng khung rồi mở lại vẫn còn |
| Bảng 36 thẻ, robot đang đi | 95% khung hình dưới 9 ms trên Edge |
| Giảm chuyển động | Không có chuyển động nào, robot hiện thẳng ở thẻ |
| Bấm Dừng giữa chừng | Robot về hết chỗ |
| Xem lại app thiết bị | Chạy trọn. Có việc thật thì tự thoát |
| Lỗi console, CSP | Không có |
| Một app chạy thử, từ tạo tới duyệt, chỉ dùng trang mới | Đạt. Lệnh thật của factory, build và test thật, agent giả. Lần đầu tạm dừng vì cách giả lập thư mục thử làm Edge không mở được, sửa chỗ giả lập rồi bấm Chạy tiếp thì xong |

**Test tự động:** `tests_factory` 695 đạt, pipeline cũ 575 đạt.

**Khác so với kế hoạch:**

- Không qua `/moi`, vì người dùng cho làm liền cả 3 đợt.
- Thẻ đang chạy đứng đầu cột, trước thẻ chờ bạn. Nếu không, robot dễ làm việc ở chỗ phải cuộn mới thấy.
- Ở khoảng 821 đến 1180px, cột agent tự thu lại còn robot và tên để đủ chỗ cho 4 cột.

**Chưa kiểm tra:** chưa thấy robot chạy với model thật, lúc đó mỗi bước kéo dài vài phút. Với agent giả, các bước của agent xong gần như ngay nên robot trên trang chủ yếu là trạm kiểm tra; đủ 7 robot đã xem bằng một lần chạy diễn lại các bước và phần Xem lại. Chưa thử trên điện thoại thật và trình đọc màn hình thật.
