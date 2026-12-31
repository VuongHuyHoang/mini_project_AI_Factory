# Lộ trình Nâng cấp & Mở rộng Tiếp theo cho AI Factory

> Thời điểm cập nhật: 31/12/2026 · Nhánh: `nang-cap-factory`

---

## 1. Mốc hiện tại (Sau 2 đợt nâng cấp lớn)

Hệ thống AI Factory hiện đã hoàn thiện cả **giao diện vận hành** lẫn **giao diện đầu ra của app sinh ra**:

- **Web Factory Control Panel (`factory/web/`):** Giao diện 3 tầng bề mặt + Light/Dark/System, chia 5 ES modules chuẩn CSP, SSE thời gian thực (`/api/events`), trang Thống kê (`#stats`), trang Hệ thống (`#system`: Doctor chạy song song & Quản lý dung lượng `clean`/`delete` có xác nhận `seal_system`), tải ZIP mã nguồn sạch (`/api/export/<id>`), mở thư mục, Command Palette (`Ctrl+K`), sửa nhanh tên & nhãn 0 lượt AI (`tweak`), nhân bản yêu cầu và lịch sử phiên bản đặc tả.
- **Giao diện app đầu ra (`factory/template/client/`):** Tích hợp `react-native-svg@15.16.0` và `lucide-react-native@1.98.0`, 8 bộ màu Sáng/Tối đạt chuẩn tương phản WCAG AA ($\ge 4.5$), 3 phong cách hình khối (`soft`, `compact`, `crisp`), Desktop Top Nav, Dashboard Trang chính 2 cột, nút Dark Mode ngay trong app sinh ra, `Avatar`, `Badge`/`tags`, `SummaryBar`, `BarChart`, `SplitView` 2 cột, `Tabs`, `FilterBar`, `ActionRow`, Skeleton Loading và Empty State minh họa SVG.
- **Trạng thái kiểm chứng:** **1.180 / 1.180 test đạt (100%)** (`575` test pipeline cũ + `605` test factory), kiểm tra trọn luồng bộ khung app mới tạo đạt **10/10 bước** (`files` → `e2e`), `git diff main -- src tests schemas prompts` trống hoàn toàn.

Điểm nghẽn tiếp theo không còn nằm ở giao diện, mà tập trung vào **4 mặt trận chiến lược** dưới đây.

---

## 2. Mặt trận 1 — Tối ưu tốc độ, chi phí & kiểm chứng thực tế (Ưu tiên ngay)

Effort thấp, rủi ro thấp, mang lại lợi ích trực tiếp cho mọi lần chạy sau này.

| # | Hạng mục | Nguyên nhân & Lợi ích | File liên quan |
|---|---|---|---|
| 1.1 | **Bỏ chạy lại `npm ci` thừa trong vòng kiểm tra** | Hiện `_run_all()` vẫn chạy lại `npm ci` (~20–30s/lần) ở mọi feature và ở bước `release` dù `package-lock.json` bị khóa. Bỏ qua khi `installed(app)` đạt và hash lockfile không đổi giúp **tiết kiệm 60–120 giây mỗi app**. | [`factory/checks.py`](../factory/checks.py) |
| 1.2 | **Đưa `HOP_DONG.md` ra file cho Coder Agent đọc** | Hiện `coder` vẫn nhúng toàn bộ hợp đồng vào tham số `-p` dòng lệnh (nguy cơ chạm trần 32.000 ký tự trên Windows với app nhiều chức năng). Ghi ra file bị khóa như `tester` giúp xóa triệt để trần này. | [`factory/orchestrator.py`](../factory/orchestrator.py), [`factory/prompts/coder_v4.md`](../factory/prompts/coder_v4.md) |
| 1.3 | **Tách `@pytest.mark.slow` & hoàn thiện cấu hình dev** | (a) Gắn `@pytest.mark.slow` cho test cài `npm ci`/Playwright để chạy test hằng ngày chỉ mất ~15s thay vì ~4 phút; (b) Cho [`mo-factory.cmd`](../factory/mo-factory.cmd) ưu tiên `.venv\Scripts\python.exe`; (c) Thêm `.gitattributes` chuẩn hóa `LF` / `CRLF` (`*.cmd`). | [`tests_factory/test_tester.py`](../tests_factory/test_tester.py), [`factory/mo-factory.cmd`](../factory/mo-factory.cmd), `.gitattributes` |
| 1.4 | **Kiểm chứng thật bằng model (khép Phase 3C)** | (a) Chạy thử `ui_reviewer_v1` (`SeeingGemini`) bằng Gemini thật (tối đa 2 lượt) để xác nhận model đọc ảnh tốt; (b) Tạo thử 1 app mới bằng model thật trên **bộ khung UI mới** để đo mức độ Coder Agent khai thác `SummaryBar`, `Badge/tags`, `BarChart`, `SplitView`, `ActionRow`, rồi cập nhật nhật ký prompt. | [`factory/vision.py`](../factory/vision.py), [`docs/nhat_ky_prompt.md`](nhat_ky_prompt.md) |
| 1.5 | **Dọn dung lượng cũ & chốt commit gọn** | Dùng trang **Hệ thống** mới tạo để dọn bộ nhớ đệm (~5,8 GB trong `ai-factory-runs`) và chia commit sạch trên nhánh `nang-cap-factory`. | Web Factory (`#system`) |

---

## 3. Mặt trận 2 — Mở rộng năng lực nghiệp vụ của app sinh ra (Mở khóa Phase 4: Mạng xã hội)

Bộ khung UI đã có sẵn thành phần cho app phức tạp, nhưng tầng **Đặc tả – Kiến trúc – Backend** mới hỗ trợ CRUD 1–5 bảng + quan hệ 1 tầng (`child`/`toggle`) + 2 quyền `private`/`shared`. Để xây được **Phase 4 (Mạng xã hội doanh nghiệp)** và các app nội bộ thực tế hơn:

1. **Quan hệ Nhóm & Phân quyền theo thành viên (`group` + `membership` + `visibility: "group"`):**
   - Bổ sung bảng `memberships` chuẩn trong bộ khung và helper `requireGroupMember(context, groupId)` tại [`factory/template/api/src/parent.ts`](../factory/template/api/src/parent.ts).
   - Quyền xem bài viết và bình luận trong nhóm được khóa cứng bởi code khung (người ngoài nhóm luôn nhận `404`), đáp ứng đúng tiêu chí khó nhất của Phase 4.
2. **Hồ sơ 1–1 theo người dùng (`profile` / `singleton`) & Tham chiếu thực thể (`user_ref` / `ref`):**
   - Mở khóa chức năng *Hồ sơ nhân viên* (mục 1 Phase 4) mà không cần mở khóa bảng `users`.
   - Cho phép gán người phụ trách (`assigneeId`) hoặc liên kết động giữa 2 bảng (ví dụ *Dự án → Công việc*, *Nhóm → Bài viết*).
3. **Mở rộng kiểu dữ liệu & quy mô đặc tả ([`factory/schemas/spec.schema.json`](../factory/schemas/spec.schema.json)):**
   - Bổ sung kiểu `decimal` (số lẻ / tiền tệ), `datetime` (lịch họp / hạn chót có giờ), `email` / `url`.
   - Nâng trần số chức năng từ 5 lên 8–10 chức năng cho các app cỡ mạng xã hội / quản trị nội bộ.
4. **Hỗ trợ Upload Ảnh / Tệp đính kèm cục bộ (`/api/uploads`):**
   - Thêm 1 route khung kiểm soát chặt định dạng (JPG/PNG/WEBP ≤ 2 MB), lưu vào `data/uploads/`, tự dọn khi xóa mục cha → mở khóa ngay *Avatar thật*, *Ảnh bài viết*, *Ảnh hóa đơn chi tiêu*.
5. **Nâng cấp Backend lên chuẩn dữ liệu thực tế ([`db.ts`](../factory/template/api/src/db.ts), [`feature.ts`](../factory/template/api/src/feature.ts), [`app.ts`](../factory/template/api/src/app.ts)):**
   - Bật `PRAGMA journal_mode = WAL;` để giảm tranh chấp khóa SQLite.
   - Chuẩn hóa **phân trang & tìm kiếm phía server** (`?limit=&offset=&q=`) cho các danh sách lớn.
   - Thêm cơ chế **schema migration nhẹ** (`schema_version`) để sửa/nâng cấp app mà giữ nguyên dữ liệu người dùng thay vì tạo database rỗng mới.
   - Cho phép `Route.handler` hỗ trợ `Promise<Reply> | Reply` (async) và bổ sung rate limiting cho `/api/auth/login` & `/register`.

---

## 4. Mặt trận 3 — Nâng cấp lõi AI & Kỹ thuật Multi-Agent

1. **Thay regex lọc import bằng TypeScript Compiler API ([`factory/checks.py`](../factory/checks.py)):**
   - Dùng chính `typescript` sẵn có trong `client/node_modules` để duyệt AST: không báo nhầm từ khóa như `process`, `fetch`, `console` nằm trong chú thích/chuỗi, đồng thời phát hiện chính xác hơn mã nguy hiểm bị che giấu.
2. **Đa nhà cung cấp Coding Agent & Smart Model Routing ([`factory/agents/base.py`](../factory/agents/base.py)):**
   - Bổ sung adapter dự phòng (OpenCode / Gemini CLI / hoặc tool-calling agent riêng) để không bị lệ thuộc đơn điểm vào hạn mức tuần của Antigravity.
   - **Định tuyến model theo độ khó / lần sửa:** Lần đầu dùng model nhanh/rẻ (`gemini-4-neon-medium`); chỉ tự động nâng cấp model mạnh hơn khi coder thất bại sang lần thử thứ 2–3 nhằm tăng tỷ lệ tự cứu mà vẫn tiết kiệm quota.
3. **Chia sẻ store gói npm (`pnpm` hoặc local shared cache):**
   - Giảm 80–90% dung lượng ổ đĩa của `ai-factory-runs` (hiện ~5,86 GB cho 16 lần chạy) và rút thời gian chuẩn bị `prepare` từ ~30s xuống vài giây.
4. **Mở rộng bộ chấm Prompt tự động (Eval Harness):**
   - Nhân rộng cách làm của [`factory/review_eval.py`](../factory/review_eval.py) cho `analyst` (chấm chất lượng đặc tả trên 10 yêu cầu mẫu đa ngành) và `ui_reviewer` (chấm phát hiện lỗi bố cục cài sẵn trên bộ ảnh mẫu).

---

## 5. Mặt trận 4 — Đóng gói Sản phẩm, Mobile thật & Cách ly Bảo mật (Phase 5 & Production)

1. **Hoàn thiện Phase 5 (Dễ bàn giao & người khác tự cài dùng được):**
   - Cập nhật [`README.md`](../README.md) đầy đủ cho cả 2 phân hệ (`src/` + `factory/` + Web Factory), đồng bộ [`docs/thiet_ke_factory.md`](thiet_ke_factory.md), hoàn thiện [`docs/ai_attribution.md`](ai_attribution.md) và kịch bản demo 3–5 phút.
   - Tích hợp sẵn `Dockerfile` và `docker-compose.yml` trong gói ZIP xuất ra từ `/api/export/<id>` ([`factory/system.py`](../factory/system.py)) để app sinh ra triển khai ngay lên server/VPS chỉ bằng 1 lệnh.
2. **Hoàn tất kiểm thử Mobile trên thiết bị Android thật ([`factory/android.py`](../factory/android.py)):**
   - Ưu tiên chạy trên điện thoại Android thật cắm USB (`adb devices` + `adb reverse`), tránh hoàn toàn sự cố driver máy ảo AEHD làm khởi động lại Windows.
3. **Hỗ trợ đa nền tảng (Cross-platform) & Sandbox cách ly thực sự:**
   - Tách tầng hệ điều hành (`msvcrt`/`kernel32` trên Windows ↔ `fcntl`/POSIX process group trên Linux/macOS) trong [`factory/state.py`](../factory/state.py) và [`factory/process.py`](../factory/process.py).
   - Bổ sung tùy chọn chạy bước `build + test` trong **WSL2 hoặc Docker container** (không mount `$HOME`, tắt mạng sau bước cài gói) để đóng hoàn toàn rủi ro thực thi code AI sinh ra trên máy cá nhân.

---

## 6. Bảng chọn nhanh hướng đi theo mục tiêu

| Mục tiêu ưu tiên của bạn | Lộ trình đề xuất |
|---|---|
| **Hoàn thiện sản phẩm gọn, dễ demo / nộp / bàn giao** | **Mặt trận 1** (bỏ `npm ci` thừa, tách `HOP_DONG.md`, kiểm chứng thật 3C) → **Mặt trận 4** (Phase 5: README, Dockerize ZIP, kịch bản demo, chốt commit). |
| **Đẩy giới hạn Factory làm được app lớn thực sự (Phase 4)** | **Mặt trận 1** (1.1 + 1.2) → **Mặt trận 2** (Nhóm/Membership, Hồ sơ 1–1, Tham chiếu, Upload ảnh, SQLite WAL + Pagination). |
| **Đào sâu kỹ thuật AI Engineering & độ bền hệ thống** | **Mặt trận 3** (TS AST Guard, Multi-agent fallback & Model Routing, pnpm store, Eval Harness) → **Mặt trận 4.3** (Container Sandbox & Cross-platform). |

---

## 7. Checklist theo dõi nhanh

- [ ] **1.1** Bỏ chạy lại `npm ci` thừa trong `factory/checks.py`
- [ ] **1.2** Ghi `HOP_DONG.md` ra file cho Coder Agent
- [ ] **1.3** Tách `@pytest.mark.slow`, sửa `mo-factory.cmd` ưu tiên `.venv`, thêm `.gitattributes`
- [ ] **1.4** Chạy kiểm chứng model thật cho `ui_reviewer_v1` và 1 app trên bộ khung UI mới
- [ ] **2.1** Quan hệ Nhóm (`group`/`membership`) + `visibility: "group"`
- [ ] **2.2** Hồ sơ 1–1 (`profile`) + tham chiếu thực thể (`user_ref`/`ref`)
- [ ] **2.3** Mở rộng kiểu dữ liệu (`decimal`, `datetime`, `email`/`url`) và nâng trần feature
- [ ] **2.4** Route khung upload ảnh cục bộ `/api/uploads`
- [ ] **2.5** Bật SQLite WAL, phân trang server-side và schema migration nhẹ
- [ ] **3.1** Thay regex `check_imports` bằng TypeScript Compiler API AST
- [ ] **3.2** Adapter coding agent dự phòng & Model Routing theo lần retry
- [ ] **3.3** Chia sẻ store gói npm (`pnpm` / shared cache)
- [ ] **4.1** Cập nhật `README.md`, `thiet_ke_factory.md`, `ai_attribution.md` và kèm `Dockerfile` trong ZIP xuất
- [ ] **4.2** Chạy kiểm thử `factory/android.py` trên điện thoại Android thật
- [ ] **4.3** Hỗ trợ đa nền tảng (Windows/Linux/macOS) & tùy chọn sandbox Docker/WSL2
