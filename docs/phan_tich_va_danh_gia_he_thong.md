# Phân tích, Đánh giá Toàn diện và Đề xuất Nâng cấp Hệ thống `mini_project_AI_Factory`

> Thời điểm khảo sát: 31/12/2026 · Nhánh Git: `nang-cap-factory` · Thư mục gốc: `e:\mini_project_AI_Factory`

---

## 1. Tổng quan hệ thống & Hiện trạng

Dự án `mini_project_AI_Factory` được tổ chức theo mô hình **hai phân hệ độc lập trong cùng một repository**:

1. **Phân hệ nền — Safe AI Coding Assistant Pipeline (`src/`):** Dự án mini project gốc đã hoàn thiện trên nhánh `main`. Là công cụ CLI xử lý 3 tác vụ lập trình (`generate`, `debug`, `review`) đi qua chuỗi 8 bước: Input Guard → Classify & Redact (16 loại dữ liệu nhạy cảm) → Prompt Builder/Library có version → Model Runner (`mock`, `gemini`, `groq`) → JSON Schema Validator có retry → QA/QC Gate (AST whitelist + subprocess cô lập + 120 test bài discount) → Audit log JSONL và sinh báo cáo tự động.
2. **Phân hệ nâng cấp — AI Software Factory (`factory/`):** Phát triển riêng trên nhánh `nang-cap-factory`, tuân thủ chặt nguyên tắc phụ thuộc một chiều (`factory` gọi vào `src`, không sửa `src/`, `tests/`, `schemas/`, `prompts/` của `main`). Biến một câu yêu cầu ngôn ngữ tự nhiên thành ứng dụng full-stack **TypeScript (Node 24 + SQLite + Expo / React Native Web + Playwright E2E)** bằng kiến trúc đa agent điều phối theo dây chuyền cố định, có cả giao diện dòng lệnh (`python -m factory.cli`) và giao diện web cục bộ (`python -m factory.web`).

### Sức khỏe hệ thống đo trực tiếp tại thời điểm khảo sát

| Chỉ số | Kết quả thực tế | Ghi chú |
|---|---|---|
| Tổng file nguồn & tài liệu | **326 file** | Không tính `.git`, `node_modules`, `__pycache__`, `.pytest_cache` |
| Tổng dung lượng trên đĩa | **~394,8 MB** | Riêng `factory/` chiếm **390,56 MB** (chủ yếu do `node_modules` cục bộ trong `factory/template/`, đã có trong `.gitignore`) |
| Kiểm thử pipeline gốc (`tests/`) | **575 / 575 passed** (12,21s) | Chạy trên Python 3.13.9 toàn cục |
| Kiểm thử AI Factory (`tests_factory/`) | **591 / 591 passed** (235,92s) | Tổng cộng **1.166 / 1.166 test đạt (100%)** |
| Tính nguyên vẹn nhánh `main` | `git diff main -- src tests schemas prompts` **rỗng** | Tuân thủ đúng quy tắc cô lập pipeline cũ |
| Trạng thái Git working tree | **9 file chưa commit** (`+367 / -154`), ahead 5 commits | Thuộc Việc 6 Phase 3C (cải thiện bố cục Web UI) |
| Thư mục chạy bên ngoài repo | **28 thư mục con** trong `%USERPROFILE%\ai-factory-runs` | Nơi lưu trạng thái, log và mã nguồn các app sinh ra |

---

## 2. Bản đồ cấu trúc thư mục & Quy mô mã nguồn

### 2.1 Phân bổ theo thư mục cấp cao

| Thư mục / Tệp | Số file (clean) | Dung lượng thực tế | Vai trò chính |
|---|---:|---:|---|
| [`src/`](../src/) | 31 | 0,22 MB | Pipeline CLI gốc: guard, redact, prompt, runner, validator, qa, audit, reporting |
| [`tests/`](../tests/) | 8 | 0,23 MB | 575 test tự động bảo vệ pipeline gốc |
| [`prompts/`](../prompts/) | 7 | 0,02 MB | Template `v1` & `v2` cho `generate`, `debug`, `review` và `context_discount.md` |
| [`schemas/`](../schemas/) | 2 | 0,01 MB | JSON Schema cho `llm_output` và `audit_log` của pipeline gốc |
| [`samples/`](../samples/) | 2 | 0,004 MB | 10 mẫu mock data Session 4 (`s4_samples.json`) và `buggy_discount.py` |
| [`factory/`](../factory/) | 192 | **390,56 MB** | AI Factory: orchestrator, 5 vai trò agent, web UI, probe, mock, template full-stack |
| [`tests_factory/`](../tests_factory/) | 28 | 1,15 MB | 591 test tự động cho AI Factory, gồm cả `fake_agy.py` và bộ bài mẫu |
| [`docs/`](../docs/) | 11 | 0,15 MB | Thiết kế, lộ trình, kế hoạch giai đoạn 0–3C, nhật ký prompt, backlog, AI attribution |
| [`reports/`](../reports/) | 37 | 0,26 MB | Bằng chứng (evidence) do pipeline & factory sinh tự động (`.md`, `.json`, `.jsonl`) |
| [`logs/`](../logs/) | 1 | 0,13 MB | `audit.jsonl` từ các lần chạy cục bộ (đã nằm trong `.gitignore`) |
| Tệp gốc (root) | 7 | 0,02 MB | `README.md`, `CLAUDE.md`, `requirements.txt`, `pytest.ini`, `.env`, `.env.example`, `.gitignore` |

### 2.2 Quy mô mã nguồn theo nhóm

| Nhóm mã nguồn | Số file | Tổng số dòng |
|---|---:|---:|
| `factory` (Python core + agents + web + probe) | 37 | **4.326** |
| `tests_factory` (Python + MJS solutions) | 28 | **3.083** |
| `factory/template` (TypeScript / TSX — API + Expo + E2E) | 47 | **2.129** |
| `docs` (Tài liệu thiết kế & kế hoạch Markdown) | 11 | **1.582** |
| `src` (Python — Pipeline gốc) | 31 | **1.535** |
| `factory/mock` & `factory/probe` (TS/TSX/MJS fixture) | 31 | **1.246** |
| `tests` (Python — Test pipeline gốc) | 8 | **911** |
| `factory/web/static` (HTML/CSS/JS thuần, không framework) | 3 | **878** |
| `schemas` + `factory/schemas` (JSON Schema Draft 2020-12) | 7 | **775** |
| `prompts` + `factory/prompts` (Prompt templates có version) | 26 | **565** |

---

## 3. Phân tích kiến trúc hai phân hệ

### 3.1 Phân hệ 1: Safe AI Coding Assistant Pipeline (`src/`)

```mermaid
flowchart LR
    In["CLI Request + Code"] --> G["1. Input Guard\n(src/guard)"]
    G -->|Invalid| Rej["Reject"]
    G --> R["2. Classify & Redact\n(src/redact)"]
    R -->|Blocked| Rej
    R --> P["3-4. Prompt Builder\n(src/prompt + prompts/)"]
    P --> M["5. Model Runner\n(mock / gemini / groq)"]
    M --> V["6. JSON Validator\n(retry <= 2)"]
    V -->|Fail| M
    V -->|Max retries| Rej
    V --> Q["7. QA Gate\n(AST + Subprocess -I\n+ 120 discount tests)"]
    Q --> D["Accept / Fix / Reject"]
    Rej --> A["8. Audit JSONL\n+ Auto Reports"]
    D --> A
```

- **Các thành phần nổi bật:**
  - [`src/guard/input_guard.py`](../src/guard/input_guard.py): ước lượng token thận trọng (3 byte UTF-8 = 1 token, trần 4.000 token), kiểm tra loại yêu cầu và bắt buộc có code với `debug`/`review`.
  - [`src/redact/redactor.py`](../src/redact/redactor.py), [`rules.py`](../src/redact/rules.py), [`names.py`](../src/redact/names.py): chuẩn hóa Unicode NFC, loại ký tự vô hình (zero-width/bidi) và số toàn khổ; xác thực số thẻ bằng **Luhn**, **IBAN mod 97**, lọc số điện thoại không nằm trong UUID/hash; bảo toàn ngữ cảnh nghiệp vụ (hạng khách hàng, khu vực, email mẫu).
  - [`src/qa/code_runner.py`](../src/qa/code_runner.py): phân tích AST theo whitelist `ALLOWED_MODULES`, chặn dunder ngoài danh sách, chặn thuộc tính bắc cầu (`enum.bltns`, `string.Formatter`, `attrgetter`, `ast.MatchClass`); chạy code sinh ra trong subprocess `python -I` với biến môi trường sạch, timeout 5 giây, tách phần chấm đáp án về tiến trình cha.
- **Số liệu thực nghiệm đã ghi nhận trong `reports/`:**
  - Redaction: **10/10 (100%)** mẫu S4 phân loại đúng, 3 mẫu Blocked dừng trước khi gọi LLM ([`reports/redaction.md`](../reports/redaction.md)).
  - Prompt Before/After trên `gemini-3.5-flash-lite`: nâng từ `v1` lên `v2` giúp JSON hợp lệ ngay lần đầu tăng từ **57% (4/7) → 85% (6/7)** và thời gian trung bình giảm từ **7.549 ms → 4.204 ms** ([`reports/prompt_before_after.md`](../reports/prompt_before_after.md)).
  - So sánh model: `openai/gpt-oss-120b` (Groq) đạt Logic **85% (6/7)** so với **71% (5/7)** của `gemini-3.5-flash-lite`, nhưng chậm hơn ~4,5 lần do rate limit gói miễn phí (18.960 ms vs 4.204 ms) ([`reports/model_comparison.md`](../reports/model_comparison.md)).

### 3.2 Phân hệ 2: AI Software Factory (`factory/`)

```mermaid
flowchart TD
    Req["Yêu cầu người dùng\n(CLI hoặc Web :3300)"] --> Guard["Guard & Redact\n(tái sử dụng từ src/)"]
    Guard -->|Blocked| Stop["Dừng, ghi audit"]
    Guard --> Analyst["1. Analyst Agent (analyst_v5)\nGemini API / dự phòng Groq"]
    Analyst --> Arch["2. Architect Agent (architect_v1)\nChọn standalone / child / toggle\n(khi >= 2 features)"]
    Arch --> Approve{"3. Người dùng duyệt đặc tả\n+ chọn màu (color)"}
    Approve -->|revise| Analyst
    Approve -->|approve --yes| Contract["Sinh Hợp đồng (HOP_DONG.md)\nAPI, DB, testID, tiêu chí A1..An"]
    Contract --> Tester["4. Tester Agent (tester_v4)\nAntigravity CLI tại tests-work/\n(mù code app)"]
    Tester --> RedCheck["Kiểm tra tĩnh + TS + Red TDD\n(test PHẢI fail khi chưa có code)"]
    RedCheck -->|Lỗi, tối đa 2 lần| Tester
    RedCheck -->|Đạt| Coder["5. Coder Agent (coder_v4)\nAntigravity CLI tại app/\n(mù test ẩn, khóa file khung)"]
    Coder --> Gate["6. Build & Verification Gate\nfiles -> imports -> own_tests -> tsc\n-> api_tests (--permission) -> Expo build -> Playwright E2E"]
    Gate -->|Lỗi, tối đa 4 lần| Coder
    Gate -->|Đạt| Next{"Còn feature?"}
    Next -->|Có| Contract
    Next -->|Hết| Rel["Release: gỡ mẫu notes,\nnhúng test, kiểm tra toàn app"]
    Rel --> Rev["7. Advisory Reviews\nCode Reviewer (reviewer_v3, Gemini)\nUI Reviewer (shots + SeeingGemini)"]
    Rev --> Accept{"8. Người dùng dùng thử\nfix / accept"}
```

- **Bộ khung ứng dụng sinh ra ([`factory/template/`](../factory/template/)):**
  - **Backend:** Node 24 chạy trực tiếp TypeScript, `node:sqlite` (`DatabaseSync`), mật khẩu băm `scrypt` + `timingSafeEqual` + chống user enumeration ([`auth.ts`](../factory/template/api/src/auth.ts)), session token băm SHA-256, không cài thư viện npm ngoài.
  - **Frontend:** Expo 58 + Expo Router 58 + React 19.3 + React Native 0.88 + React Native Web 0.21; bộ UI kit dùng chung ([`client/src/ui/index.tsx`](../factory/template/client/src/ui/index.tsx)) kèm 6 bảng màu đã qua kiểm tra độ tương phản ([`palettes.py`](../factory/palettes.py)).
  - **Quan hệ dữ liệu:** Hỗ trợ 1 tầng (`child` và `toggle`) thông qua `<Parts of="<feature>" id={...} />`, `api/src/relations.ts` và [`api/src/parent.ts`](../factory/template/api/src/parent.ts) mà không phải sửa code chức năng cha.
- **Số liệu thực nghiệm của Factory (`reports/factory/`):**
  - Phase 0 đạt **6/6 tiêu chí** với Antigravity CLI 1.6.5 ([`phase0.md`](../reports/factory/phase0.md)).
  - Tạo thành công **3 app bằng model thật**: quản lý công việc ([`app-cong-viec.md`](../reports/factory/app-cong-viec.md)), ghi chép chi tiêu ([`app-chi-tieu.md`](../reports/factory/app-chi-tieu.md)) và góp ý nội bộ 3 chức năng có quan hệ ([`app-gop-y.md`](../reports/factory/app-gop-y.md)).
  - Trên 4 chức năng mới chạy thật (chi tiêu + 3 chức năng góp ý): **4/4 đạt ngay lần thử đầu**; trung vị mỗi chức năng là 2 lần gọi Antigravity, 236,7 giây agent, ~129.114 token, ~1,0% hạn mức tuần và ~3,0% hạn mức 5 giờ ([`phase3b-so-lieu.md`](../reports/factory/phase3b-so-lieu.md)).
  - Agent review (`reviewer_v3`, chỉ dùng Gemini) phát hiện **4/5 lỗi cài sẵn** trên bộ chấm `bo_b` và **0 báo động giả** trên bản sạch ([`nhat_ky_prompt.md`](nhat_ky_prompt.md)).

---

## 4. Đánh giá tổng thể theo 6 trụ cột

| Trụ cột | Điểm đánh giá | Nhận xét chính |
|---|---:|---|
| **Kiến trúc & kỷ luật kỹ thuật** | **9 / 10** | Tư duy *"code điều phối & kiểm chứng, AI chỉ suy luận"* sắc nét; cô lập hoàn hảo giữa `main` (`src/`) và `nang-cap-factory` (`factory/`). |
| **An toàn & kiểm soát rủi ro** | **8,5 / 10** | Phòng thủ nhiều lớp rất chặt chẽ (Guard/Redact, AST whitelist, Node `--permission`, Windows Job Object, `seal()` web), nhưng bước build/test vẫn chạy trực tiếp trên host Windows. |
| **Chất lượng kiểm thử & đo lường** | **9 / 10** | 1.166/1.166 test pass; có Red-TDD gate; bằng chứng sinh tự động từ log, phân rạch rõ mock vs model thật. |
| **Độ biểu đạt của app sinh ra** | **6 / 10** | Rất ổn định với CRUD 1–5 bảng và quan hệ 1 tầng (`child`/`toggle`), nhưng **chạm trần** khi cần bài toán phức tạp hơn (nhóm, phân quyền theo nhóm, nhiều tầng, migration DB, phân trang server). |
| **Hiệu năng & trải nghiệm vận hành** | **6,5 / 10** | Còn chạy lại `npm ci` thừa giữa các bước, `tests_factory` chạy chậm (~4 phút), tồn đọng dung lượng lớn ở `ai-factory-runs`, chưa có công cụ `doctor`/`clean`. |
| **Đa nền tảng & đa nhà cung cấp agent** | **5 / 10** | Phụ thuộc cứng vào Windows (`msvcrt`, `kernel32`, `agy.exe`, `.cmd`) và một coding agent duy nhất (`Antigravity CLI`). |

**Đánh giá chung:** Ở quy mô **demo, học tập và PoC cá nhân**, hệ thống đạt chất lượng rất cao — chặt chẽ và thực chiến hơn phần lớn hệ thống multi-agent thử nghiệm thông thường. Để mở khóa **Phase 4 (Mạng xã hội doanh nghiệp)** và **Phase 5 (Vận hành ổn định)**, cần giải quyết một số nút thắt kiến trúc và vận hành cụ thể dưới đây.

---

## 5. Điểm mạnh cốt lõi

1. **Thiết kế "Blind TDD + Hợp đồng xác định" ([`spec.py`](../factory/spec.py), [`tester.py`](../factory/tester.py), [`orchestrator.py`](../factory/orchestrator.py)):**
   - Hợp đồng `HOP_DONG.md` quy định cứng mọi API, schema, `testID`, tiêu chí `A1..An` giúp Tester và Coder khớp nhau dù không nhìn thấy bài của nhau.
   - Bắt buộc bài test phải **fail cả API lẫn UI khi chưa có chức năng** (`test_red`, `test_red_ui`) và cấm `.skip`/`.only` — chặn triệt để việc AI tự viết test rỗng để vượt cổng kiểm thử.
2. **Phòng thủ nhiều lớp (Defense-in-Depth) có chiều sâu:**
   - Bảo mật đầu vào (Unicode NFC, zero-width, Luhn/IBAN), AST sandbox (`enum.bltns`, `MatchClass`, `python -I`), `node --permission`, chặn `SQLITE_ATTACH` ở `db.setAuthorizer`, và snapshot `project_state()` bảo vệ chính repo dự án.
   - Web Factory ([`server.py`](../factory/web/server.py), [`app.js`](../factory/web/static/app.js)) chỉ bind `127.0.0.1`, kiểm tra `Host`/`Origin` + `X-Factory: 1` + CSP, render DOM thuần qua `textContent` (không dùng `innerHTML`), và dùng mã `seal()` gắn thao tác xác nhận với đúng `(command, run_id, options, state)`.
   - Quản lý tiến trình con bằng **Windows Job Object** (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` trong [`process.py`](../factory/process.py)) để dọn sạch toàn bộ cây tiến trình Node/Expo/Playwright/agy khi dừng hoặc tắt cửa sổ.
3. **Chống ảo giác có căn cứ cho Review Agent ([`reviewer.py`](../factory/reviewer.py), [`ui_reviewer.py`](../factory/ui_reviewer.py)):**
   - Tự động rút trích chữ ký hàm bộ khung (`_framework`) để giảm báo sai, và tự loại bỏ mọi phát hiện không trích đúng dòng code có thật (`_real`) hoặc trỏ sai màn hình/chức năng.
4. **Tính phục hồi & minh bạch chi phí:**
   - Luôn xem trước số lần gọi tối đa và chờ `--yes`; kiểm tra `useG1Credits == False`; lưu trạng thái nguyên tử qua `.partial` + `os.replace`; giữ bản đang làm dở trong `work/` và file sửa tay trong `sua-tay/`; tách lỗi môi trường/quota sang `paused` để `resume` không tốn lượt thừa.

---

## 6. Điểm yếu, sai lệch & nút thắt thực tế

### 6.1 Nút thắt kiến trúc chặn Phase 4 (Mạng xã hội doanh nghiệp)
1. **Hệ đặc tả chưa biểu diễn được Nhóm, Phân quyền nhóm và Hồ sơ 1–1 ([`spec.schema.json`](../factory/schemas/spec.schema.json), [`spec.py`](../factory/spec.py)):**
   - Chỉ hỗ trợ tối đa **5 feature**, 8 trường/feature, **5 kiểu dữ liệu** (`text`, `integer`, `boolean`, `date`, `choice`), quan hệ **1 tầng** (`child`/`toggle`), và 2 mức `visibility` (`private | shared`).
   - Chưa có kiểu tham chiếu thực thể (`ref` tới bảng khác hoặc `users`), chưa có quan hệ **nhiều–nhiều** (`group_members`), chưa biểu diễn được *"chỉ thành viên trong nhóm đọc được bài trong nhóm"* hay *"hồ sơ nhân viên gắn 1–1 với `users`"*.
2. **Thiếu Schema Migration cho app sinh ra ([`db.ts`](../factory/template/api/src/db.ts), [`orchestrator.py`](../factory/orchestrator.py)):**
   - Chỉ dùng `CREATE TABLE IF NOT EXISTS`. Khi sửa code làm thay đổi lệnh `CREATE` (`_tables`) hoặc sửa đặc tả, factory tạo thư mục database mới rỗng (`v2` hoặc `v1-sua1`), không di chuyển dữ liệu cũ.
3. **Thiếu phân trang & tìm kiếm phía server ([`app.ts`](../factory/template/api/src/app.ts), [`ui/index.tsx`](../factory/template/client/src/ui/index.tsx)):**
   - Mọi `GET /api/<feature>` trả toàn bộ bảng về client rồi lọc/cắt trong RAM; không phù hợp cho bảng tin hoặc danh sách hàng nghìn bản ghi.
4. **Handler API chỉ đồng bộ & SQLite chưa bật WAL ([`feature.ts`](../factory/template/api/src/feature.ts), [`db.ts`](../factory/template/api/src/db.ts)):**
   - `Route.handler` trả `Reply` đồng bộ (chưa hỗ trợ `Promise<Reply>` nếu sau này cần I/O bất đồng bộ); SQLite chưa bật `PRAGMA journal_mode = WAL;` nên dễ tranh chấp khóa khi đọc/ghi song song.

### 6.2 Lãng phí hiệu năng, thời gian & dung lượng ổ đĩa
5. **`npm ci` chạy lặp lại trong mọi lần kiểm tra ([`checks.py`](../factory/checks.py)):**
   - Dù đã có hàm `installed(app)` và lockfile bị khóa, `_run_all()` vẫn chạy lại `install` và `install_e2e` cho từng chức năng và cả bước `release`. Trong [`app-gop-y.md`](../reports/factory/app-gop-y.md), bước `install` mất ~20 giây × 4 lần = **~80 giây vô ích** cho một app 3 chức năng.
6. **Build web xóa cache lặp lại (`expo export --clear`):** Mỗi vòng `test_red_ui` và `build_web` phải biên dịch lại web bundle từ đầu (~12–14 giây/lần).
7. **Polling quét toàn bộ thư mục chạy ở Web UI ([`view.py`](../factory/web/view.py)):**
   - Mỗi lần gọi `/api/state`, `view.runs()` và `last_quota()` quét toàn bộ `RUNS.glob("2*")` (đã có 28 thư mục), mở đọc `state.json`, `trang-web.json` và `audit.jsonl`. Khi số lần chạy tăng lên 100+, tốc độ phản hồi sẽ giảm rõ rệt.
8. **Nhân bản `node_modules` cục bộ & thời gian chạy `tests_factory`:**
   - `factory/template/` đang giữ ~390 MB artifact cục bộ (`node_modules/`, `dist/`, `.expo/`, `e2e/.data/app.db`); mỗi run trong `ai-factory-runs` lại cài một bản `node_modules` riêng.
   - [`pytest.ini`](../pytest.ini) chỉ đặt `testpaths = tests` (bỏ qua `tests_factory`), còn chạy `pytest tests_factory` mất ~4 phút chủ yếu do [`test_tester.py`](../tests_factory/test_tester.py) cài `npm ci` + build Expo + chạy Playwright thật.

### 6.3 Độ bền, bảo mật & các phần chưa kiểm chứng thực tế
9. **Nguy cơ chạm trần dòng lệnh 32.000 ký tự trên Windows ([`antigravity.py`](../factory/agents/antigravity.py), [`orchestrator.py`](../factory/orchestrator.py)):**
   - Khác với `tester` đọc `HOP_DONG.md` từ đĩa, `coder` nhúng toàn bộ `contract` + 6.000 ký tự log lỗi trực tiếp vào tham số `-p`. Với chức năng phức tạp, dòng lệnh có thể vượt `MAX_COMMAND` và bị dừng.
10. **Snapshot `project_state()` dễ báo động giả `unsafe` ([`antigravity.py`](../factory/agents/antigravity.py)):**
    - Nếu người dùng vô tình chỉnh/lưu bất kỳ file nào trong repo khi factory đang chạy nền, lần gọi agent bị đánh dấu `unsafe` và dừng.
11. **Phụ thuộc cứng nền tảng Windows & một coding agent duy nhất:**
    - Dùng `msvcrt.locking` ([`state.py`](../factory/state.py)), `kernel32` Job Objects ([`process.py`](../factory/process.py)), `agy.exe` ([`antigravity.py`](../factory/agents/antigravity.py)), và `.cmd`. Nhận diện hết hạn mức (`"quota"`) vẫn là kiểm tra chuỗi tạm thời.
12. **Thành phần Phase 3C chưa kiểm chứng bằng model thật & Android bị hoãn:**
    - [`vision.py`](../factory/vision.py) (`SeeingGemini`), `ui_reviewer_v1`, `analyst_v5` chưa chạy với Gemini thật; 2 app thật (`app-chi-tieu`, `app-gop-y`) đang chờ duyệt.
    - [`android.py`](../factory/android.py) chưa chạy trọn kịch bản do máy ảo làm Windows tự khởi động lại 2 lần (nghi driver ảo hóa AEHD).
13. **Bảo mật app sinh ra & kiểm thử giao diện Web Factory:**
    - App sinh ra lưu token web ở `localStorage` ([`token.web.ts`](../factory/template/client/src/token.web.ts)), thiếu rate-limit cho `/api/auth/login`, thiếu `Cache-Control`/ETag ở [`static.ts`](../factory/template/api/src/static.ts); `check_imports` dùng regex nên cấm cả từ khóa trong chú thích/chuỗi.
    - [`app.js`](../factory/web/static/app.js) dài 731 dòng trong một file đơn và chưa có test UI tự động (Playwright) riêng cho giao diện Web Factory.

### 6.4 Lệch tài liệu & vận hành
14. [`README.md`](../README.md) chưa mô tả `factory/`; [`thiet_ke_factory.md`](thiet_ke_factory.md) mục 1 vẫn ghi *"Không làm: ... giao diện web cho factory"* dù Phase 3C đã hoàn thiện `factory/web/`.
15. [`mo-factory.cmd`](../factory/mo-factory.cmd) gọi trực tiếp `python` toàn cục (nếu người dùng cài vào `.venv` theo `README.md` sẽ lỗi thiếu thư viện).
16. Chưa có `.gitattributes` (Git cảnh báo `LF → CRLF` trên 9 file sửa dở, trong khi `test_file_bam_dup` lại kiểm tra chặt `mo-factory.cmd` phải dùng CRLF).

---

## 7. Đề xuất cải thiện & Lộ trình nâng cấp theo 3 tầng

### Tầng 1 — Quick Wins (Nên làm ngay, rủi ro thấp, lợi ích tức thì)

| # | Hạng mục | Cách triển khai cụ thể | Hiệu quả kỳ vọng |
|---|---|---|---|
| 1 | **Chốt commit 3C + `.gitattributes`** | Rà soát và commit 9 file Việc 6 Phase 3C; thêm `.gitattributes` (`*.cmd text eol=crlf`, phần còn lại `text eol=lf`). | Khóa sạch mốc ổn định (1.166/1.166 test pass), hết cảnh báo CRLF/LF. |
| 2 | **Bỏ chạy lại `npm ci` thừa** | Trong [`checks.py`](../factory/checks.py), bỏ qua `install` / `install_e2e` trong `_run_all()` khi `installed(app)` đã đạt và hash `package-lock.json` khớp. | Tiết kiệm **~60–100 giây** cho mỗi app 3 chức năng (và nhiều hơn khi retry). |
| 3 | **Ghi `HOP_DONG.md` cho Coder đọc từ file** | Tương tự `tester`, ghi hợp đồng ra file bị khóa để `coder_v4` tự đọc, chỉ truyền phần tóm tắt + `repair` qua `-p`. | Xóa triệt để nguy cơ chạm trần 32.000 ký tự CLI Windows. |
| 4 | **Tách test nhanh và test chậm** | Gắn `@pytest.mark.slow` cho test cài `npm ci`/Playwright trong [`test_tester.py`](../tests_factory/test_tester.py); hỗ trợ chạy nhanh `-m "not slow"` (~10–15s). | Tăng tốc vòng phản hồi dev gấp ~15 lần. |
| 5 | **Sửa vận hành nhỏ & bật SQLite WAL** | (a) Cho [`mo-factory.cmd`](../factory/mo-factory.cmd) ưu tiên `.venv\Scripts\python.exe` nếu có; (b) Bật `PRAGMA journal_mode = WAL;` trong [`db.ts`](../factory/template/api/src/db.ts); (c) Cập nhật mục "Không làm" trong [`thiet_ke_factory.md`](thiet_ke_factory.md). | Tránh lỗi cài mới, giảm khóa DB khi chạy test song song, tài liệu khớp code. |
| 6 | **Kiểm chứng thật Phase 3C** | Chạy `ui_reviewer_v1` (`SeeingGemini`) bằng Gemini thật trên 1 app có sẵn (tối đa 2 lần gọi) và duyệt app góp ý (`20261231-111214`). | Xác nhận khả năng nhận ảnh của `gemini-3.5-flash-lite` và khép lại Phase 3C. |

### Tầng 2 — Nâng cấp kiến trúc (Mở khóa Phase 4 & Phase 5)

1. **Nâng cấp Hệ Đặc tả & Hợp đồng lên v2 (điều kiện tiên quyết cho Phase 4 Mạng xã hội):**
   - Bổ sung 2 mẫu quan hệ mới vào [`spec.py`](../factory/spec.py), [`architect.py`](../factory/architect.py) và [`parent.ts`](../factory/template/api/src/parent.ts):
     - **`profile` / `singleton` (1–1 theo user):** phục vụ *Hồ sơ nhân viên* mà không cần mở khóa bảng `users`.
     - **`group` / `membership` + `visibility: "group"`:** kiểm tra quyền thành viên nhóm tập trung qua helper `requireGroupMember(context, groupId)` trong bộ khung — đảm bảo người ngoài nhóm không đọc được bài trong nhóm ngay cả khi agent quên tự kiểm tra.
   - Bổ sung kiểu trường `user_ref`, `decimal` và nới linh hoạt giới hạn số feature (ví dụ tối đa 8 feature cho app cỡ mạng xã hội).
2. **Hoàn thiện bộ lệnh vận hành cho Phase 5 (`doctor`, `clean`, `export`):**
   - `python -m factory.cli doctor`: kiểm tra tự động Python, Node 24, npm, Playwright, `agy.exe`, đăng nhập, `useG1Credits == False`, khóa API (không lộ giá trị) và in hướng dẫn sửa cụ thể.
   - `python -m factory.cli clean`: dọn `node_modules`/`dist` của các lần chạy cũ đã `accepted`/`stopped` (luôn hỏi xác nhận trước khi xóa), giải phóng hàng GB trên ổ `C:` mà vẫn giữ nguyên code app và `audit.jsonl`.
   - `python -m factory.cli export <run_id> <dir>`: đóng gói app độc lập kèm `README` hướng dẫn chạy để bàn giao.
   - Cập nhật [`README.md`](../README.md) và [`ai_attribution.md`](ai_attribution.md) cho cả hai phân hệ.
3. **Tối ưu Web Factory ([`factory/web/`](../factory/web/)):**
   - Chuyển cập nhật log/tiến độ đang chạy sang **Server-Sent Events (SSE)** và cache danh sách run theo `(mtime, size)` trong [`view.py`](../factory/web/view.py).
   - Tách [`app.js`](../factory/web/static/app.js) (731 dòng) thành các ES module nhỏ (`api.js`, `sidebar.js`, `home.js`, `run-view.js`, `dialogs.js`) và bổ sung smoke test Playwright cho chính giao diện Web Factory.
4. **Thay regex kiểm tra import bằng TypeScript Compiler API:**
   - Dùng chính `typescript` có sẵn trong `client/node_modules` để phân tích AST trong [`checks.py`](../factory/checks.py) — loại bỏ báo nhầm từ khóa nằm trong comment/string và tăng độ chính xác bảo mật.

### Tầng 3 — Tầm nhìn "AI Factory v2" (Production-ready & Scale)

1. **Nâng cấp bộ khung app sinh ra cho dữ liệu thật:**
   - Chuẩn hóa phân trang (`?cursor=` / `?limit=` + `?q=`) trong hợp đồng API và thành phần `List`.
   - Thêm cơ chế **schema migration nhẹ** (`schema_version`) để nâng cấp/sửa app mà giữ nguyên dữ liệu cũ.
   - Thêm rate limiting cho auth, tùy chọn `HttpOnly + SameSite=Lax` cookie cho web, `Cache-Control`/ETag cho file tĩnh, và nâng `Route.handler` lên hỗ trợ `Promise<Reply> | Reply`.
2. **Đa nhà cung cấp Coding Agent & Tối ưu chi phí/tốc độ:**
   - Xây dựng adapter dự phòng kế thừa [`factory/agents/base.py`](../factory/agents/base.py) (ví dụ OpenCode / Gemini CLI / tool-calling agent riêng) để tránh lệ thuộc đơn điểm vào hạn mức tuần của Antigravity.
   - Chia sẻ store gói npm (`pnpm` hoặc local cache store) giữa các lần chạy để rút thời gian `prepare` từ ~80s xuống vài giây.
3. **Cách ly thực thi thực sự & Hỗ trợ đa nền tảng:**
   - Tách tầng hệ điều hành (`process_win.py` / `process_posix.py`, dùng `fcntl.flock` trên Linux/macOS) để chạy được ngoài Windows.
   - Hỗ trợ tùy chọn chạy bước `build + test` trong **WSL2 hoặc Docker container** (không mount `$HOME`, tắt mạng sau bước cài thư viện) nhằm đóng rủi ro chạy code AI sinh ra trên máy chủ cá nhân.
4. **Kiểm thử Mobile ổn định trên thiết bị thật:**
   - Điều chỉnh [`android.py`](../factory/android.py) ưu tiên chạy qua điện thoại Android thật cắm USB (`adb devices` + `adb reverse`), tránh hoàn toàn lỗi crash máy ảo AEHD trên Windows.
