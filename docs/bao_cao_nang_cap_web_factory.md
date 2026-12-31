# Báo cáo Nâng cấp Giao diện & Chức năng Web Factory

> Ngày thực hiện: 31/12/2026 · Nhánh: `nang-cap-factory` · Không cài thêm thư viện ngoài · Không gọi model thật · Không sửa nhánh `main` và pipeline cũ (`src/`, `tests/`, `schemas/`, `prompts/`).

---

## 1. Tóm tắt kết quả đạt được

Toàn bộ các hạng mục đề xuất ở **Đợt 1 (Thị giác & Vi tương tác)**, **Đợt 2 (Quản trị, Hiệu năng & Tiện ích)** và **Đợt 3 (Sửa đặc tả 0 lượt AI & Lịch sử phiên bản)** đã được triển khai hoàn chỉnh, giữ nguyên toàn bộ cơ chế an toàn (CSP `default-src 'self'`, `Host`/`Origin`, `X-Factory: 1`, `seal()`, không dùng `innerHTML`, không lộ API key).

### Kết quả kiểm thử & xác minh thực tế

| Hạng mục kiểm tra | Kết quả | Chi tiết |
|---|---|---|
| Kiểm tra cú pháp ES Modules (`node --check`) | **5 / 5 đạt** | `app.js`, `dom.js`, `dialogs.js`, `pages.js`, `run.js` |
| Kiểm thử pipeline cũ (`python -m pytest`) | **575 / 575 passed** | 19,93 giây — không có bất kỳ hồi quy nào |
| Kiểm thử AI Factory (`python -m pytest tests_factory`) | **603 / 603 passed** | 212,51 giây (tăng +12 test mới cho toàn bộ tính năng mới) |
| **Tổng số test tự động** | **1.178 / 1.178 đạt (100%)** | 0 lỗi, 0 bỏ qua |
| Kiểm thử trực tiếp trên trình duyệt Microsoft Edge (Playwright) | **Đạt — 0 lỗi console / 0 lỗi CSP** | Kiểm tra thực tế Trang chính, Dark Mode, thu gọn sidebar, `Ctrl+K`, `#new` (chip mẫu + cảnh báo nhạy cảm), `#stats`, `#system` (Doctor tải 820 ms, Storage 16 runs), `#guide`, chi tiết app, 3 sub-tab Dùng thử, Copy chips và màn hình mobile `390×844` |
| Cô lập pipeline cũ (`git diff main -- src tests schemas prompts`) | **Rỗng hoàn toàn** | Tuân thủ đúng quy tắc dự án |

---

## 2. Chi tiết các hạng mục đã triển khai

### Đợt 1 — Lột xác thị giác, bố cục & vi tương tác
- **Hệ thống thiết kế 3 tầng bề mặt + Light / Dark / System Mode:**
  - Nền vùng đọc xám lạnh dịu (`#f5f6fa`), nội dung nhóm thành các card trắng (`#ffffff`, viền `#e2e5f0`, bo góc `16px`), cột trái và Hero `.stage` dùng nền chàm sâu dịu hơn (`#121433`).
  - Bổ sung trọn bộ màu trạng thái có pill nền mềm (`--run/--run-bg`, `--wait/--wait-bg`, `--ok/--ok-bg`, `--bad/--bad-bg`), hỗ trợ đầy đủ chế độ **Sáng / Tối / Theo máy** lưu trong `localStorage`.
  - Tinh chỉnh phông chữ ưu tiên dấu tiếng Việt (`"Be Vietnam Pro", "Inter", "Segoe UI Variable Display/Text"`), nâng `line-height` tiêu đề lên `1.28`, thêm nhãn `.eyebrow` và `tabular-nums` cho toàn bộ số liệu.
- **Nâng cấp bố cục & điều hướng:**
  - **Cột trái thu gọn được (`268px ↔ 72px`)**, bổ sung nút mở nhanh **Tìm nhanh (`Ctrl+K`)**, thanh hạn mức tuần mini và nút đổi chế độ Sáng/Tối ở chân cột.
  - **Sticky Action Bar:** Tự động hiện trên đỉnh vùng đọc khi cuộn qua khung Hero `.stage`, giữ nút hành động chính luôn trong tầm tay.
  - **Hero `.stage` & Stepper 4 bước:** Thêm viền màu nhấn theo trạng thái ở mép trên, pill trạng thái mềm, tách rõ biểu tượng tiến độ (`✓` đã xong / `●` đang ở) khỏi dấu nhấn tab đang mở (`aria-current="step"`).
  - **Chia Bước 3 (*Dùng thử*) thành 3 Sub-tab gọn có badge số lượng:** `Việc cần thử` · `Ảnh màn hình` · `AI góp ý & Sửa`.
- **Vi tương tác giảm ma sát:**
  - **Tạo app mới (`#new`):** 4 chip mẫu bấm điền nhanh, bộ đếm ký tự trực tiếp (`N / 4000`), cảnh báo sớm nếu phát hiện chuỗi giống mật khẩu/API key, lưu toàn bộ nháp vào **`sessionStorage`** (không mất nội dung khi F5).
  - **Duyệt đặc tả (`spec`):** Thêm **Mini Live Color Preview** mô phỏng app thật theo đúng 6 token màu của bộ màu đang chọn; gắn badge trực quan cho từng chức năng (`Màn hình riêng` / `Mục con` / `Bật tắt`, `Riêng tư` / `Dùng chung`, `Admin quản lý được`).
  - **Viết app (`line`):** Thêm **Live Activity Ticker** (3 dòng log mới nhất) ngay trong Hero và nút nhảy nhanh xuống log lỗi khi một chức năng chưa đạt.
  - **Dùng thử (`try`):** Thêm thẻ tài khoản mẫu với **nút sao chép 1 chạm** (`member@example.com`, `admin@example.com`, `mat-khau-mau`); lớp mờ chỉ dấu ở ảnh bị cắt theo chiều cao + chế độ **So sánh 2 cỡ (Điện thoại | Máy tính)** trong lightbox; cho phép **tick gộp cả góp ý giao diện lẫn góp ý code của cùng 1 chức năng** vào 1 lần sửa duy nhất.

### Đợt 2 — Tính năng quản trị, hiệu năng & tiện ích
- **Server-Sent Events (`GET /api/events`) + Cache đọc đĩa:**
  - Đẩy trạng thái và log thời gian thực qua SSE (tự quay về polling nếu mất kết nối, đóng sạch khi tắt máy chủ).
  - Cache nhẹ `trang-web.json` và `audit.jsonl` theo `(st_ino, st_mtime_ns, st_size)` trong `factory/web/view.py`.
- **Trang Thống kê & Theo dõi Hạn mức (`#stats`, `GET /api/stats`):**
  - Tổng hợp số liệu **chỉ từ các app chạy model thật** (không trộn với mock): tỷ lệ đạt ngay lần đầu, thời gian trung vị, token trung vị, mức tiêu thụ hạn mức mỗi chức năng, ước tính số chức năng còn tạo thêm được, biểu đồ thanh so sánh Token & Thời gian theo app và bảng chi tiết từng chức năng.
- **Trang Hệ thống — Doctor & Quản lý Dung lượng (`#system`, `GET /api/system/doctor`, `GET /api/system/storage`, `POST /api/system/*`, `python -m factory.cli doctor`):**
  - **Doctor:** Kiểm tra song song Python, Node.js, npm, Microsoft Edge / Playwright, Antigravity CLI (phiên bản & đăng nhập), cài đặt chống phát sinh phí (`useG1Credits`), sự hiện diện của `GEMINI_API_KEY` & `GROQ_API_KEY` (tuyệt đối không lộ giá trị) trong < 1 giây.
  - **Quản lý dung lượng:** Quét song song một lượt bằng `os.scandir` có cache, tách rõ dung lượng mã nguồn và bộ nhớ đệm tái tạo được (`node_modules`, `dist`, `.expo`, `.test-data`).
  - Hỗ trợ **Dọn bộ nhớ đệm (`clean`)** (giữ nguyên mã nguồn, dữ liệu và nhật ký) và **Xóa vĩnh viễn (`delete`)** (chỉ cho phép với bản `mock` hoặc `stopped`, chặn tuyệt đối xóa app thật hoặc app đang chạy), mọi thao tác đều có bước xem trước và xác nhận bằng mã `seal_system()`.
- **Tiện ích bàn giao & tìm kiếm nhanh:**
  - **Tải gói mã nguồn sạch (`.zip`)** qua `GET /api/export/<run_id>` (lọc sạch `node_modules`/file tạm/database test, kèm sẵn file hướng dẫn `CHAY_APP.md`).
  - **Mở thư mục app** trong Windows Explorer (`POST /api/open-folder`) và **Sao chép đường dẫn** 1 chạm.
  - **Command Palette (`Ctrl + K`):** Tìm xuyên suốt mọi app (kể cả bản chạy thử, đã ẩn) bằng tiếng Việt không dấu và gọi nhanh mọi lệnh; hỗ trợ phím tắt **`1–4`** để chuyển bước khi đang xem app.

### Đợt 3 — Sửa đặc tả không tốn lượt AI, Nhân bản & Lịch sử phiên bản
- **Sửa nhanh tên & nhãn hiển thị (0 lượt gọi AI):**
  - Thêm lệnh `python -m factory.cli tweak <run_id> --patch-json <json>` và hộp thoại chỉnh sửa trực tiếp ngay ở Bước 1 khi app đang ở trạng thái `needs_approval`.
  - Cho sửa `app_name`, `summary`, tên & mô tả chức năng, nhãn hiển thị (`label`) của từng trường; tự kiểm định lại qua Input Guard + Redact + `parse_spec()` và ghi audit log bước `"tweak"`.
- **Lịch sử các phiên bản đặc tả (`spec_history`):**
  - Lưu lại lịch sử các phiên bản đặc tả trước đó trong `state.json` (tương thích ngược với các lần chạy cũ chỉ có `previous_spec`) và thêm bộ chọn so sánh với bất kỳ bản `v1..vn` nào ngay trên Bước 1.
- **Nhân bản yêu cầu:** Nút **"Nhân bản"** trên khung Hero sao chép yêu cầu sang trang `#new` để tạo nhanh biến thể mới.
- **Tái cấu trúc Frontend theo ES Modules:** Tách tệp `app.js` đơn khối thành 5 module rõ trách nhiệm (`app.js`, `dom.js`, `dialogs.js`, `pages.js`, `run.js`) với `h()` hỗ trợ CSSOM style object an toàn tuyệt đối dưới CSP chặt.

---

## 3. Danh sách file đã chỉnh sửa và thêm mới

### 3.1 Các file đã chỉnh sửa (11 file)

| File | Vai trò & Thay đổi chính |
|---|---|
| [`factory/schemas/audit.schema.json`](../factory/schemas/audit.schema.json) | Bổ sung giá trị `"tweak"` vào danh sách `step` hợp lệ của audit log. |
| [`factory/spec.py`](../factory/spec.py) | Thêm hàm `apply_tweak(spec, patch)` kiểm định chặt chỉnh sửa chữ hiển thị không đổi hợp đồng kỹ thuật. |
| [`factory/state.py`](../factory/state.py) | Lưu thêm danh sách `spec_history` (tối đa 20 bản gần nhất) trong `Run.set_spec()` để hỗ trợ so sánh nhiều phiên bản. |
| [`factory/cli.py`](../factory/cli.py) | Thêm 2 lệnh CLI mới: `tweak` (chỉnh sửa tên/nhãn không gọi model, qua Guard/Redact) và `doctor` (kiểm tra môi trường). |
| [`factory/web/plain.py`](../factory/web/plain.py) | Bổ sung chuyển ngữ thân thiện cho thông báo chỉnh sửa nhanh (`tweak`). |
| [`factory/web/view.py`](../factory/web/view.py) | Thêm cache đọc đĩa theo `(st_ino, st_mtime_ns, st_size)`, hàm `dashboard_stats()` cho `#stats`, `_spec_history()`, trường `name` của field trong `_spec()` và trọn bộ 6 token màu trong `palettes()`. |
| [`factory/web/server.py`](../factory/web/server.py) | Phục vụ 5 ES modules trong `FILES`; bổ sung SSE `/api/events` + cơ chế đóng sạch khi shutdown; thêm các endpoint `/api/stats`, `/api/system`, `/api/system/doctor`, `/api/system/storage`, `/api/system/preview`, `/api/system/clean`, `/api/system/delete`, `/api/export/<id>`, `/api/open-folder`, lệnh `tweak` và hàm xác nhận `seal_system()`. |
| [`factory/web/static/index.html`](../factory/web/static/index.html) | Bổ sung `<dialog id="palette">` cho hộp tìm nhanh `Ctrl+K` và cập nhật nhãn accessibility cho sidebar. |
| [`factory/web/static/app.css`](../factory/web/static/app.css) | Viết lại hệ thống design tokens (3 tầng bề mặt, Light/Dark/System, semantic pills, typography tiếng Việt, collapsible sidebar, sticky bar, sub-tabs, mini color preview, live ticker, charts, lightbox compare, command palette). |
| [`factory/web/static/app.js`](../factory/web/static/app.js) | Chuyển thành bộ điều phối gọn nhẹ: kết nối SSE + fallback polling, quản lý sidebar thu gọn/hạn mức/theme, phím tắt `Ctrl+K` & `1–4`, Sticky Bar, và gọi các module giao diện. |
| [`tests_factory/test_web.py`](../tests_factory/test_web.py) | Thêm 7 test mới kiểm tra phục vụ ES modules, bảng màu đầy đủ & lịch sử đặc tả, `/api/stats`, `/api/system` + `clean`/`delete` có `seal_system()`, `/api/export` ZIP & `/api/open-folder`, SSE `/api/events` và lệnh `tweak`. |

> **Lưu ý về trạng thái Git:** Các file `docs/ke_hoach_giai_doan_3c.md`, `docs/lo_trinh_factory.md` và `factory/web/progress.py` đã có sửa đổi cục bộ từ phiên trước đó và **không bị tác động** trong đợt nâng cấp này.

### 3.2 Các file đã thêm mới (7 file)

| File | Quy mô | Vai trò |
|---|---:|---|
| [`factory/system.py`](../factory/system.py) | 315 dòng | Mô-đun vận hành: `doctor()` (chạy song song), `storage_summary()` (quét song song một lượt bằng `os.scandir` có cache), `clean_cache()`, `delete_runs()`, `export_app_zip()` và `open_folder()`. |
| [`factory/web/static/dom.js`](../factory/web/static/dom.js) | 222 dòng | Tiện ích DOM an toàn (`h()` hỗ trợ CSSOM object chuẩn CSP), bộ icon SVG, định dạng số/thời gian/byte, quản lý Light/Dark/System, trạng thái thu gọn cột trái, `sessionStorage` drafts, Copy 1 chạm và cảnh báo sớm dữ liệu nhạy cảm. |
| [`factory/web/static/dialogs.js`](../factory/web/static/dialogs.js) | 176 dòng | Các hộp thoại tương tác: xác nhận (`confirmDialog`), đổi tên (`renameDialog`), sửa nhanh đặc tả 0 lượt AI (`tweakDialog`), lightbox xem ảnh có so sánh 2 cỡ (`photoDialog`) và Command Palette `Ctrl+K` (`paletteDialog`). |
| [`factory/web/static/pages.js`](../factory/web/static/pages.js) | 394 dòng | Giao diện các trang: Trang chính (`drawHome`), Tạo app mới có chip mẫu & cảnh báo sớm (`drawNew`), Thống kê & biểu đồ (`drawStats`), Hệ thống Doctor & Lưu trữ (`drawSystem`), Danh sách phụ (`drawList`) và Hướng dẫn + phím tắt (`drawGuide`). |
| [`factory/web/static/run.js`](../factory/web/static/run.js) | 630 dòng | Giao diện chi tiết app: Sticky Bar, Hero `.stage` & Stepper 4 bước, Bước 1 (lịch sử phiên bản, sửa nhanh 0 lượt, Mini Live Preview màu), Bước 2 (live ticker & nhảy tới log lỗi), Bước 3 (3 sub-tab, Copy tài khoản mẫu, gộp sửa UI + code), Bước 4 (duyệt, ZIP, mở thư mục) và Chi tiết kỹ thuật. |
| [`tests_factory/test_system.py`](../tests_factory/test_system.py) | 126 dòng | 5 test tự động kiểm tra `doctor` không lộ API key, `storage_summary`/`clean_cache`/`delete_runs` an toàn, `export_app_zip`, `apply_tweak` & CLI `tweak`/`doctor`. |
| [`docs/bao_cao_nang_cap_web_factory.md`](bao_cao_nang_cap_web_factory.md) | File này | Báo cáo tổng kết toàn bộ nâng cấp, danh sách file chỉnh sửa/thêm mới và kết quả kiểm thử. |

---

## 4. Cách chạy và trải nghiệm ngay

- Mở Web Factory bằng dòng lệnh: `python -m factory.web --open` (hoặc bấm đúp [`factory/mo-factory.cmd`](../factory/mo-factory.cmd)).
- Chạy kiểm tra môi trường nhanh qua CLI: `python -m factory.cli doctor`.
- Chưa thực hiện `git commit` hay `git push` — bạn có thể mở giao diện kiểm tra trực tiếp trước khi quyết định commit.
