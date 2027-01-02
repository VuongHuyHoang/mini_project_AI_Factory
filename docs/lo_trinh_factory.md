# Lộ trình xây AI factory

File này cho biết **đang ở đâu, việc tiếp theo là gì**. Đọc file này đầu tiên khi bắt đầu một phiên làm việc.

- Vì sao thiết kế như vậy: [thiet_ke_factory.md](thiet_ke_factory.md). Nếu hai file mâu thuẫn, theo bản thiết kế và sửa lại file này.
- Các bước chi tiết: mỗi phase có một file `ke_hoach_giai_doan_<số>.md`, viết ngay trước khi làm phase đó.

## Đang ở đâu

| Phase | Kết quả khi xong | Trạng thái |
|---|---|---|
| 0. Thử nghiệm | Biết Antigravity dùng được, an toàn và tốn bao nhiêu hạn mức | Xong |
| 1. Bộ khung app | Một app mẫu có API, web, mobile, đăng nhập | Xong phần web; phần Android hoãn |
| 2. Factory làm app CRUD | Gõ yêu cầu, nhận app quản lý công việc | Xong phần web, người dùng đã duyệt app; phần Android hoãn |
| 3. Ổn định | Làm được nhiều app khác nhau, có số liệu | 3A, 3B xong phần web. 3C đã gọi Gemini thật với 1 app. 3D xong phần code cả 4 bước, còn việc dọn dung lượng. Bước 4 đã thử sửa có test chứng minh bằng model thật 1 lần, chưa thử hỏi lại và đợi hạn mức. 3E (giao diện bảng app và 7 robot) xong phần code, chờ người dùng xem. Chờ người dùng duyệt app chi tiêu và app góp ý |
| 4. Mạng xã hội | App mạng xã hội doanh nghiệp | Chưa làm, quyết định sau phase 3 |
| 5. Vận hành | Người khác cài và dùng được theo tài liệu | Chưa làm |

**Dùng factory:** bấm đúp `factory/mo-factory.cmd`, hoặc chạy `python -m factory.web` rồi mở http://127.0.0.1:3300. Mọi thao tác trên trang đều chạy đúng lệnh `python -m factory.cli` tương ứng.

**Việc tiếp theo:** người dùng xem trang factory mới (phase 3E), rồi dùng thử và duyệt lại app thiết bị. Phần hỏi lại sẽ được thử khi tạo app thật tiếp theo. Sau đó chọn làm phase 4 (mạng xã hội) hoặc sang phase 5.

**Đang hoãn:** việc 5, chạy trên Android. **Không mở máy ảo Android trên máy này:** ngày 30/12/2026 máy tính tự khởi động lại 2 lần khi mở máy ảo lần thứ hai trong cùng phiên Windows, cả khi Riot Vanguard đã tắt. Chưa rõ nguyên nhân, nghi driver ảo hóa AEHD. Muốn làm tiếp thì dùng điện thoại Android thật.

## Quy tắc khi làm

1. Làm xong một việc thì đánh dấu `[x]` và cập nhật bảng trên ngay.
2. Chỉ đánh dấu xong khi đã chạy kiểm tra và đọc kết quả.
3. Hết mỗi phase thì dừng, trình người dùng, chờ duyệt mới sang phase sau.
4. Hỏi trước khi cài phần mềm, gọi model thật (báo số lần), commit hoặc push.
5. Không sửa `main` và pipeline cũ. Sau mỗi phase: 575 test cũ vẫn đạt, `git diff main -- src tests schemas prompts` rỗng.
6. Quyết định mới của người dùng ghi vào mục "Nhật ký quyết định".

Test: `python -m pytest tests_factory` cho factory, `python -m pytest` cho pipeline cũ.

## Phase 0: Thử nghiệm Antigravity

Chi tiết: [ke_hoach_giai_doan_0.md](ke_hoach_giai_doan_0.md).

- [x] Viết phần gọi Antigravity CLI và dừng tiến trình khi quá giờ
- [x] Viết phần kiểm tra cài đặt để không phát sinh phí
- [x] Viết 5 bài thử và phần sinh báo cáo
- [x] Agent khác review, sửa lỗi
- [x] Người dùng cài và đăng nhập Antigravity CLI
- [x] Chạy thật 5 lần gọi
- [x] Người dùng xem kết quả và quyết định làm tiếp

**Xong khi:** báo cáo `reports/factory/phase0.md` đạt đủ 6 tiêu chí.

**Kết quả ngày 30/12/2026:** đạt 6 trên 6, số liệu gốc trong [báo cáo](../reports/factory/phase0.md).

- 4 trên 4 bài viết code đạt test ngay lần đầu. Sandbox chặn ghi ra ngoài.
- Cả 5 lần gọi dùng khoảng 2,2% hạn mức tuần và 2,8% hạn mức 5 giờ. Hạn mức tuần sẽ là giới hạn chính, vì dùng hết một lượt 5 giờ là đã mất phần lớn hạn mức tuần.
- Số hạn mức sau từng lần gọi cập nhật không đều, nên chỉ dùng số tổng, không dùng số của từng lần.
- Mỗi lần gọi tốn khoảng 20.000 token dù việc rất nhỏ. Vì vậy không chia việc quá vụn.
- Các bài đều nhỏ, chưa nói lên khả năng làm chức năng đủ API, giao diện và mobile.

## Phase 1: Bộ khung app

Chưa có AI factory ở phase này. Mục tiêu là có một nền tốt để agent viết thêm vào.

- [x] Viết kế hoạch chi tiết, tra phiên bản thư viện từ tài liệu chính thức
- [x] Hỏi người dùng trước khi cài thư viện npm, tạo máy ảo Android
- [x] API: đăng ký, đăng nhập, đăng xuất, phân quyền, database SQLite, dữ liệu mẫu
- [x] Giao diện Expo dùng chung cho web và mobile: đăng nhập, danh sách, biểu mẫu, báo lỗi (mới chạy thử trên web)
- [x] Một chức năng mẫu đủ API, giao diện, test
- [x] Một lệnh để cài, build và chạy hết test
- [x] Thử giới hạn quyền khi build và test, ghi rõ phần nào không giới hạn được
- [x] Cố định model của Antigravity, ghi tên model vào báo cáo
- [x] Thử cho agent thêm một chức năng đủ API, giao diện, test vào bộ khung (1 đến 3 lần gọi, hỏi trước khi chạy)
- [x] Đo xem máy ảo Android có chạy nổi không: đủ RAM (còn trống thấp nhất 2,8 GB) nhưng làm sập máy, xem mục "Đang hoãn"
- [ ] **Hoãn:** thử đăng nhập và chức năng mẫu trên Android. Mới xác nhận app mở được và hiện màn hình đăng nhập

**Xong khi:**

- Tạo app mới từ bộ khung ở thư mục trống, một lệnh là build và test đạt 100%.
- Đăng nhập và dùng chức năng mẫu được trên web và máy ảo Android, có ảnh chụp.
- Dữ liệu tạo trên web hiện trên mobile.
- Có kết quả thử agent thêm chức năng, để quyết định có làm phase 2 theo cách hiện tại không.

**Kết quả thử agent ngày 30/12/2026:** đạt ngay lần gọi đầu, gồm cả bài kiểm tra ẩn. Số liệu gốc trong [báo cáo](../reports/factory/phase1.md).

- Agent chỉ sửa đúng file được phép và làm theo cách viết của chức năng mẫu.
- Một lần gọi mất 113 giây, dùng khoảng 1% hạn mức tuần và 2% hạn mức 5 giờ.
- Chức năng này rất giống `notes`. Chưa biết agent làm tốt thế nào với việc khác mẫu, ví dụ dữ liệu liên quan giữa nhiều chức năng.
- Sau lần thử, agent review tìm được 12 lỗi trong bộ khung và chương trình kiểm tra, đã sửa hết. Agent viết chức năng chưa chạy lại trên bản đã sửa.

## Phase 2: Factory làm app CRUD đầu tiên

### 2A. Phân tích và duyệt đặc tả

- [x] Viết [kế hoạch chi tiết cho phase 2](ke_hoach_giai_doan_2.md)
- [x] Schema đặc tả và phần kiểm tra
- [x] Agent phân tích dùng Gemini, dự phòng Groq
- [x] Lệnh `new`, `revise`, `approve`, `status`
- [x] Input Guard và Redact chạy trước mọi lần gọi, Blocked thì không gọi model

### 2B. Viết code, test, tự sửa

- [x] Agent lập trình, làm từng chức năng
- [x] Agent kiểm thử, làm việc ở thư mục không có code app
- [x] Khóa file quan trọng, khôi phục khi agent sửa nhầm
- [x] Chạy build và test, trả log lỗi, sửa tối đa 3 lần
- [x] Chặn code AI in giả kết quả test (còn lại từ review phase 0)
- [x] Lưu trạng thái, lệnh `resume`, dừng khi hết hạn mức
- [x] Audit log
- [x] Chạy trọn luồng bằng mock, có test cho từng tình huống lỗi

### 2C. Chạy thật

- [x] Lệnh `start`, `accept` và `report`
- [x] Báo số lần gọi dự kiến, chờ người dùng cho phép
- [x] Tạo app quản lý công việc từ một câu yêu cầu
- [x] Người dùng duyệt app trên web
- [ ] Dùng thử trên Android (hoãn)

**Xong khi:**

- Đăng nhập, thêm, xem, sửa, xóa công việc được trên web và Android.
- Mọi chức năng được báo đạt đều có log build và test đạt.
- Dừng giữa chừng rồi `resume` không làm lại chức năng đã xong.

## Phase 3: Ổn định

- [x] Viết [kế hoạch chi tiết](ke_hoach_giai_doan_3.md)
**3A, không gọi model thật:**

- [x] Sửa điểm yếu thấy ở phase 2: thông báo lỗi, bộ lọc trống, bài test chặt hơn
- [x] Lệnh `stats`: số lần sửa, thời gian, hạn mức cho mỗi chức năng, lấy từ log
- [x] Lệnh `fix`: sửa code của app đã đạt mà không đổi đặc tả
- [x] Agent review và 10 lỗi cài sẵn để chấm

**3A, chạy thật, hỏi phép riêng từng việc:**

- [x] Chấm agent review: bộ chính thức tìm thấy 4/5 lỗi, tính chặt là 3/5
- [x] Chạy yêu cầu CRUD khác nhau: app 1 (chi tiêu) đạt ngay. **Bỏ app 2 và 3** theo quyết định của người dùng
- [x] Cải thiện prompt theo log lỗi, ghi trong [nhật ký prompt](nhat_ky_prompt.md)
- [x] Chấm lại agent review với `reviewer_v3`: Gemini 4/5, bỏ Groq khỏi phần review

**3B, theo [kế hoạch riêng](ke_hoach_giai_doan_3b.md), đã duyệt:**

- [x] Dữ liệu liên quan nhau và agent kiến trúc, chạy trọn luồng bằng mock
- [x] App góp ý bằng model thật, đạt ngay lần đầu
- [x] Ước tính hạn mức cho mạng xã hội dựa trên số liệu thật

**3C, theo [kế hoạch riêng](ke_hoach_giai_doan_3c.md):**

- [x] Giao diện bộ khung mới, 6 bộ màu, lệnh `color`
- [x] Chụp màn hình bằng dữ liệu mẫu (`shots`) và agent soát giao diện, mới chạy bằng mock
- [x] Trang web của factory: `python -m factory.web`
- [x] Trang dễ dùng hơn: tiến độ và thời gian còn lại, báo khi xong, danh sách việc cần thử, ảnh cạnh nhận xét, so đặc tả với bản trước, chữ dễ hiểu, hạn mức còn lại, đổi tên, ẩn và tìm app
- [x] Bố cục trang dễ hiểu hơn: trang chính ghi việc cần làm, cột trái chỉ có app thật, mỗi app đi theo 4 bước
- [x] Danh sách dài trong app sinh ra tự có ô tìm kiếm và nút xem thêm
- [x] Gọi Gemini thật để soát giao diện (đã chạy với app thiết bị ngày 01/01/2027), tối đa 2 lần gọi mỗi app, chờ người dùng cho phép

**3D, sửa lỗi và chạy chắc hơn (đề xuất):**

Danh sách ý tưởng đầy đủ nằm trong [lộ trình nâng cấp tiếp theo](lo_trinh_nang_cap_tiep_theo.md). Khi hai file khác nhau thì theo file này. Số trong ngoặc là số mục ở file đó.

*Bước 1. Sửa 2 lỗi chặn, không gọi model thật:*

- [x] App mới luôn hỏng ở bước `types_client`. TypeScript đọc cả bản web đã build (`dist`), mà thư viện icon mới làm một file ở đó tăng từ 37 KB lên 2,5 MB, nên bị tràn stack. Thêm `dist` vào `exclude` của `client/tsconfig.json`, giữ các mục `exclude` có sẵn của Expo
- [x] Nạp riêng từng icon thay vì cả thư viện `lucide-react-native`, để app nhẹ hơn
- [x] Test kiểm tra kiểu dữ liệu khi đã có `dist`. Test hiện tại kiểm tra trước khi build nên không bắt được lỗi trên
- [x] "Dọn bộ nhớ đệm" xóa `dist` nên app không mở được nữa. Giữ lại `dist`, sửa test đang yêu cầu xóa, thêm test dọn xong app vẫn mở được

**Kết quả bước 1 ngày 31/12/2026:** app công việc chạy trọn luồng bằng mock và đạt ngay lần viết code đầu. Tổng file JS của bản web còn khoảng 1,3 MB, trước khi sửa là 3,7 MB. App đã tạo bằng bộ khung trước khi sửa, như `20261231-152843`, vẫn giữ cấu hình cũ nên phải tạo lại.

*Bước 2. Kiểm tra lại và lưu mốc:*

- [x] Tạo app công việc và app góp ý bằng mock trên bộ khung mới, chạy trọn luồng tới lúc chờ duyệt
- [x] Sửa lỗi nhỏ của trang factory: lần chạy bị ngắt vẫn ghi đang chạy nên không dọn hay xóa được, dấu trạng thái ở cột trái mất màu, biểu đồ vẽ sai số 0
- [x] Chụp lại màn hình sau khi dọn bộ nhớ đệm: tự cài lại thư viện chụp, cài không được thì giữ ảnh cũ
- [x] Người dùng xem lại và commit, ngày 01/01/2027
- [ ] Dọn dung lượng các lần chạy cũ (1.5), người dùng chọn lần nào được dọn

*Bước 3. Gọn prompt rồi chạy thật:*

- [x] Agent lập trình đọc hợp đồng từ file `HOP_DONG.md` thay vì nhận qua dòng lệnh (1.2)
- [x] Bỏ `npm ci` thừa chỉ ở lần kiểm tra bản giao (1.1). Sau mỗi lần agent làm việc vẫn phải chạy, vì nó xóa thay đổi agent lỡ làm trong `node_modules`, mà kiểm tra lockfile không phát hiện được
- [x] Tạo 1 app thật trên bộ khung mới (1.4). Báo số lần gọi và chờ người dùng cho phép

**Kết quả phần code của bước 3 ngày 01/01/2027:** app góp ý chạy bằng mock bị ngắt giữa chừng rồi chạy tiếp tới lúc chờ duyệt, cả 3 chức năng đạt ngay lần viết code đầu. Lần kiểm tra bản giao không cài lại thư viện, trong khi mỗi lần cài ở các bước trước mất 41 đến 55 giây. Bản giao không còn file `HOP_DONG.md`.

**Kết quả app thật ngày 01/01/2027:** app thiết bị văn phòng, lần chạy `20270101-150853`, 1 chức năng, đạt ngay lần viết code đầu. Gọi model 5 lần: soạn đặc tả 1, viết test 1, viết code 1, review code 1, xem ảnh 1. Agent kiểm thử chạy 104 giây, agent lập trình 172 giây, tổng 145.148 token. Review code không có phát hiện, xem ảnh có 2 nhận xét về chữ bị cắt trên điện thoại. App có thêm ô "Tổng giá tiền" vì `HUONG_DAN_AGENT.md` bảo thêm `SummaryBar`, trong khi đặc tả ghi không làm thống kê tổng chi phí. Agent review không báo. Mới là một mẫu. Người dùng đã duyệt app ngày 01/01/2027.

*Bước 4. Quy trình chắc hơn:*

- [x] Sửa lỗi phải có test chứng minh: test hỏng trước khi sửa, đạt sau khi sửa. Không viết được test hoặc agent không đổi gì thì giữ bản cũ và báo lý do. Yêu cầu chỉ về hình thức thì dùng `--no-proof`, kết quả ghi là "đã đổi, không có test chứng minh"
- [x] Tự chạy tiếp khi hạn mức hồi lại (`--wait`, trên trang bật sẵn). Đợi tối đa 3 lần, không đợi quá 6 giờ. Chỉ đợi được khi factory còn mở
- [x] AI hỏi lại tối đa 3 câu trước khi viết đặc tả. Không hỏi được thì bỏ qua, không cản việc tạo app
- [x] Thử sửa có test chứng minh bằng model thật, người dùng cho phép ngày 01/01/2027
- [ ] Thử hỏi lại bằng model thật, chờ người dùng cho phép
- [ ] Xem việc đợi hạn mức khi gặp lúc hết hạn mức thật

**Kết quả phần code của bước 4 ngày 01/01/2027:** app công việc chạy bằng mock qua đủ các bước: hỏi lại, trả lời, viết app, sửa. Lần sửa thứ nhất có test chứng minh nên ghi "đã sửa". Lần thứ hai gửi lại đúng yêu cầu đó, test đạt ngay nên factory giữ bản cũ và không gọi agent lập trình. Việc đợi hạn mức mới thử bằng đồng hồ giả. Chưa biết thông báo thật của Antigravity khi hết hạn mức, nên factory xem thêm số hạn mức còn lại.

**Kết quả sửa bằng model thật ngày 01/01/2027:** app thiết bị, lần chạy `20270101-150853`, yêu cầu bỏ ô "Tổng giá tiền" nằm ngoài đặc tả. Agent kiểm thử viết 1 test trên trình duyệt, test hỏng với bản cũ và đạt với bản mới. Agent lập trình đạt ngay lần đầu, chỉ bỏ ô đó. Gọi model 4 lần: viết test 1 (43 giây), sửa code 1 (64 giây), review code 1, xem ảnh 1. Hai lần gọi Antigravity dùng 77.720 token, khoảng 0,3% hạn mức tuần. Mới là một mẫu. App đang chờ người dùng duyệt lại.

**3D xong khi:**

- Hai lỗi chặn đều có test, và test đó hỏng khi bỏ phần sửa.
- App công việc và app góp ý chạy trọn luồng bằng mock trên bộ khung mới.
- Một app thật trên bộ khung mới đạt toàn bộ test.
- Lệnh `fix` không ghi "đã sửa" khi chưa có test chứng minh.

### 3E. Làm lại giao diện factory

- [x] Bảng 4 cột, mỗi thẻ một app; cột trái là 7 agent và trạm kiểm tra, mỗi agent một robot
- [x] Khung trượt cho từng app, menu "⋯", tạo app ngay trên bảng
- [x] Robot đi tới thẻ đang làm, thẻ chuyển cột, xem lại một lần chạy cũ
- [x] Nền tối, điện thoại, bàn phím, giảm chuyển động
- [ ] Người dùng xem và góp ý
- [ ] Xóa trang cũ ở `/cu` nếu người dùng đồng ý

Quy trình và lệnh của factory không đổi. Kế hoạch, kết quả kiểm tra: [ke_hoach_giai_doan_3e.md](ke_hoach_giai_doan_3e.md).

**3A xong khi:**

- ~~Ít nhất 2 trên 3 yêu cầu ra app đạt toàn bộ test trong lượt gọi đầu.~~ Không đo, vì chỉ chạy 1 yêu cầu. Chưa thử với model thật: dữ liệu dùng chung, quyền admin, app nhiều chức năng. Ba phần này phải được thử ở app thí điểm của 3B.
- Agent review tìm được ít nhất 3 trên 5 lỗi của bộ chấm.
- Có số lần sửa, thời gian và hạn mức cho mỗi chức năng.

**Điểm quyết định:** người dùng chọn làm phase 4, hoặc bỏ qua và sang phase 5.

## Phase 4: Mạng xã hội doanh nghiệp

Mỗi chức năng đi trọn API, web, mobile, test rồi mới làm chức năng sau.

- [ ] Viết kế hoạch chi tiết, người dùng duyệt đặc tả
- [ ] Thêm vào bộ khung và đặc tả: nhóm có thành viên và quyền xem theo nhóm (2.1), hồ sơ 1-1 theo người dùng (2.2)
- [ ] Hồ sơ nhân viên
- [ ] Bài viết và bảng tin
- [ ] Bình luận
- [ ] Thả tim
- [ ] Nhóm và quyền xem bài trong nhóm

**Xong khi:**

- Test của mọi chức năng, cả cũ và mới, đều đạt.
- Thao tác chính chạy được trên Android.
- Test xác nhận người ngoài nhóm không đọc được bài trong nhóm.

Không gồm: nhắn tin, thông báo đẩy, tải ảnh lên. Lộ trình nâng cấp có đề xuất tải ảnh (2.4), người dùng chưa quyết định.

## Phase 5: Vận hành

Phase này chưa có trong bản thiết kế đã duyệt, được thêm vì người dùng muốn lộ trình đi tới lúc vận hành được. Nội dung là đề xuất.

"Vận hành" ở đây nghĩa là chạy ổn định trên máy cá nhân, chưa phải đưa lên internet.

- [x] Lệnh kiểm tra môi trường: thiếu phần mềm hoặc cài đặt nào thì báo cách sửa (`python -m factory.cli doctor`, và trang Hệ thống)
- [ ] Hiện hạn mức còn lại trước khi chạy, cảnh báo khi có thể không đủ
- [ ] Dọn các lần chạy cũ, luôn hỏi trước khi xóa. Đã có ở trang Hệ thống, lần chạy bị ngắt cũng dọn được
- [ ] Phiên bản Antigravity CLI đã thử, và cách kiểm tra lại khi CLI cập nhật
- [ ] Hướng dẫn cài, dùng và xử lý lỗi thường gặp
- [ ] Cập nhật README và `docs/ai_attribution.md`, phần do người làm để người dùng tự điền
- [ ] Kịch bản demo

**Giới hạn khi làm các ý tưởng về sau:**

- Agent lập trình dự phòng (3.2): chỉ dùng nguồn miễn phí, không dùng đăng nhập Antigravity trong công cụ khác.
- Sandbox Docker hoặc WSL2 (4.3): để cuối cùng, chỉ làm khi người dùng yêu cầu, vì người dùng từng từ chối thử sandbox.

**Xong khi:**

- Một người chưa biết dự án làm theo tài liệu, tạo được một app CRUD mà không cần hỏi thêm.
- Chế độ mock chạy được trên máy không có tài khoản nào.
- Chạy 3 lần liên tiếp không phải sửa code của factory.

## Nhật ký quyết định

| Ngày | Quyết định | Người quyết định |
|---|---|---|
| 30/12/2026 | Cách phối hợp: code điều phối, agent chỉ làm bước cần suy luận | Người dùng |
| 30/12/2026 | Chỉ dùng nguồn miễn phí và gói Google AI Pro sẵn có | Người dùng |
| 30/12/2026 | Dùng Antigravity CLI cho phần viết code | Người dùng duyệt đề xuất |
| 30/12/2026 | Lưu `CLAUDE.md` trong git ở nhánh `nang-cap-factory` | Người dùng |
| 30/12/2026 | Duyệt bản thiết kế, bắt đầu phase 0 | Người dùng |
| 30/12/2026 | Cho phép chạy thật 5 lần gọi Antigravity | Người dùng |
| 30/12/2026 | Làm tiếp phase 1, cố định model, thử agent thêm một chức năng ở cuối phase 1 | Người dùng |
| 30/12/2026 | **Không** thử sandbox thêm (đọc file ngoài, truy cập mạng, ghi ra ngoài bằng công cụ sửa file) vì thấy nguy hiểm | Người dùng |
| 30/12/2026 | Duyệt làm việc 1 đến 4 của phase 1, cài thư viện npm, thêm 2 lớp bảo vệ dự án | Người dùng |
| 30/12/2026 | Hoãn phần Android sau khi máy tính sập 2 lần, làm việc 6 trước | Người dùng |
| 30/12/2026 | Cho phép gọi Antigravity tối đa 3 lần cho việc 6 (đã dùng 1) | Người dùng |
| 30/12/2026 | Duyệt kế hoạch phase 2, làm việc 1 đến 7 | Người dùng |
| 31/12/2026 | Cho phép chạy thật tối đa 4 lần Gemini/Groq và 6 lần Antigravity (đã dùng 3 và 2), duyệt đặc tả sau một lần sửa | Người dùng |
| 31/12/2026 | Duyệt app quản lý công việc | Người dùng |
| 31/12/2026 | Duyệt kế hoạch phase 3: tách agent kiến trúc sang 3B, agent review dùng Gemini và chỉ góp ý, thêm lệnh `fix` | Người dùng |
| 31/12/2026 | Bỏ app 2 và 3 của phase 3, vì đã có 2 app thật đạt ngay (công việc, chi tiêu) | Người dùng |
| 31/12/2026 | Duyệt kế hoạch phase 3B, làm việc 1 đến 5 bằng mock | Người dùng |
| 31/12/2026 | Cho chạy app góp ý bằng model thật và giao Claude Code tự làm trọn việc 6, 7, gồm cả duyệt đặc tả | Người dùng |
| 31/12/2026 | Phase 3C: trang factory kiểu danh sách và chi tiết, nền sáng; app chung khung, riêng màu; agent soát giao diện chỉ góp ý | Người dùng |
| 31/12/2026 | Làm cả 3 nhóm cải thiện trải nghiệm, trang factory lấy phong cách từ một template trên Refero | Người dùng |
| 31/12/2026 | Chỉ dùng nền chàm đậm cho danh sách app và khung đầu trang, phần đọc giữ nền sáng như đã chọn trước đó | Claude Code đề xuất |
| 31/12/2026 | Thấy trang khó hiểu, nhất là cột trái. Duyệt làm cả 3 phần: gọn cột trái, thêm trang chính, trang app theo 4 bước | Người dùng |
| 31/12/2026 | Ghi phase 3D vào lộ trình. Nội dung và thứ tự do Claude Code đề xuất | Người dùng yêu cầu ghi |
| 31/12/2026 | Cho làm bước 1 rồi bước 2 của phase 3D | Người dùng |
| 01/01/2027 | Cho làm bước 3 của phase 3D | Người dùng |
| 01/01/2027 | Duyệt đặc tả app thiết bị và cho chạy model thật | Người dùng |
| 01/01/2027 | Duyệt app thiết bị | Người dùng |
| 01/01/2027 | Cho làm bước 4 của phase 3D | Người dùng |
| 01/01/2027 | Cho chạy model thật để bỏ ô "Tổng giá tiền" trong app thiết bị | Người dùng |
| 02/01/2027 | Làm lại toàn bộ giao diện factory theo kiểu bảng có robot, duyệt kế hoạch 3E và cho làm liền cả 3 đợt | Người dùng |
| 02/01/2027 | Giữ trang cũ ở `/cu` cho tới khi người dùng đồng ý xóa | Claude Code đề xuất |

## Câu hỏi còn mở

- Mục đích là demo và học, hay dùng thật? AI đang hiểu là demo và học.
- Có cần nhắn tin, thông báo hoặc tải ảnh trong mạng xã hội không? Riêng tải ảnh đã có đề xuất ở mục 2.4 của lộ trình nâng cấp.
