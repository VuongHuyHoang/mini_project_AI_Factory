# Kế hoạch giai đoạn 2: Factory làm app CRUD đầu tiên

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> Trạng thái: **người dùng duyệt ngày 30/12/2026**. Việc 1 đến 7 không gọi model thật. Việc 8 phải hỏi riêng.

**Goal:** Người dùng gõ một câu, duyệt đặc tả, rồi factory tự viết code, viết test, kiểm tra, sửa lỗi và trả về app web quản lý công việc chạy được.

**Architecture:** Code Python điều phối theo thứ tự cố định và lưu trạng thái sau mỗi bước. Từ đặc tả đã duyệt, code sinh ra một **hợp đồng** (đường dẫn API, quy tắc dữ liệu, `testID`) rồi gửi cùng nội dung đó cho agent lập trình và agent kiểm thử. Hai agent không thấy bài của nhau nhưng vẫn khớp nhau. Kết quả chỉ do build và test quyết định.

**Tech Stack:** Python 3.13, `jsonschema`, Gemini/Groq API miễn phí qua runner cũ, Antigravity CLI, bộ khung app của phase 1. Không thêm thư viện.

**Spec:** [thiet_ke_factory.md](thiet_ke_factory.md) mục 3 đến 8 và giai đoạn 2 ở mục 9. Lộ trình: [lo_trinh_factory.md](lo_trinh_factory.md).

## Khác với thiết kế, cần người dùng duyệt

| Thiết kế | Kế hoạch này | Lý do |
|---|---|---|
| Lập trình trước, kiểm thử sau | Kiểm thử trước | Chạy được test khi chưa có chức năng để chứng minh test bắt được lỗi. Test hỏng thì chưa tốn lượt lập trình |
| `entities`, `roles`, `screens` do AI viết | Trường dữ liệu nằm trong `features`. Vai trò và màn hình do code sinh | App CRUD luôn có cùng dạng, bớt chỗ để AI tự mâu thuẫn |
| Agent sửa `nav.ts` | Factory sinh `nav.ts` từ đặc tả và khóa lại | Agent sau không xóa nhầm mục của chức năng trước |
| Chạy được trên cả web và Android | Chỉ xác nhận trên web | Phần Android đang hoãn |

**Giới hạn của phase 2:** mỗi chức năng là một loại dữ liệu độc lập, tối đa 5 chức năng. Chưa làm được dữ liệu liên quan nhau như bài viết có bình luận. Phần đó cần agent kiến trúc ở phase 3. Nếu yêu cầu cần đến, đặc tả ghi rõ trong `out_of_scope` để người dùng thấy trước khi duyệt.

## Global Constraints

- **Không gọi model thật** ở việc 1 đến 7. Việc 8 phải báo số lần gọi và chờ người dùng cho phép.
- Không phát sinh phí. Không cài thêm phần mềm hay thư viện.
- Không mở máy ảo Android. Không thử thêm giới hạn của sandbox.
- Không sửa `src/`, `tests/`, `schemas/`, `prompts/`, `pytest.ini`. 575 test cũ luôn đạt.
- Mỗi chức năng: agent lập trình tối đa 4 lần (1 lần viết, 3 lần sửa), agent kiểm thử tối đa 2 lần. Tổng tối đa **6 lần gọi Antigravity**.
- Mỗi lần tạo đặc tả: tối đa **4 lần gọi** Gemini/Groq (1 lần, 2 retry, 1 lần khi đổi sang Groq), chưa tính SDK tự gọi lại khi lỗi mạng.
- Lần gọi được ghi vào trạng thái **trước khi gọi**, để bị ngắt giữa chừng vẫn được tính.
- Không ghi yêu cầu gốc, giá trị nhạy cảm hay API key. Chỉ lưu yêu cầu đã che.
- Kết quả mock luôn ghi rõ là mock. Chỉ dùng mock data.
- Mỗi lần chạy nằm ở `%USERPROFILE%\ai-factory-runs\<run_id>\`.
- Prompt nằm trong `factory/prompts/`, có version, theo Role / Context / Task.
- Chỉ commit khi người dùng yêu cầu.

## Review Focus

- `spec.json` bị sửa tay: factory phải dừng, vì nội dung đó chưa qua Guard và Redact. Muốn đổi thì dùng `revise` (việc 4, 6).
- Tắt máy giữa lúc agent chạy: `resume` đưa app về trạng thái sạch, không làm lại chức năng đã xong, không quên lần gọi đã dùng (việc 6).
- Chức năng sau làm hỏng chức năng trước: test của chức năng trước vẫn chạy và báo lỗi (việc 6).
- Yêu cầu chứa dữ liệu Blocked, kể cả trong `revise --note`: số lần gọi model bằng 0 (việc 3, 7).
- Đổi trường dữ liệu sau khi đã dùng thử: app mới không lỗi vì database cũ (việc 7).

## File Structure

```
factory/
├── spec.py               schema, kiểm tra đặc tả, sinh hợp đồng
├── analyst.py            Guard, Redact, gọi Gemini/Groq, retry
├── state.py              state.json, mã hash, khóa một chương trình
├── audit.py              audit.jsonl
├── tester.py             thư mục riêng cho agent kiểm thử, kiểm tra bài test
├── orchestrator.py       vòng lặp chức năng, số lần sửa, quyết định
├── cli.py                các lệnh
├── run_report.py         báo cáo sinh từ trạng thái và audit log
├── agents/mock.py        agent giả: phân tích, kiểm thử, lập trình
├── mock/                 đặc tả, code và test soạn sẵn cho agent giả
├── prompts/              analyst_v1.md, tester_v1.md, coder_v1.md, HUONG_DAN_TEST.md
└── schemas/              spec.schema.json, audit.schema.json
```

`factory/trial/` bị xóa ở việc 1, vì luồng mới thay thế nó và không còn khớp khi `nav.ts` bị khóa. Code mẫu và bài kiểm tra ẩn chuyển sang `factory/mock/`. Báo cáo `reports/factory/phase1.*` giữ nguyên.

## Đặc tả và hợp đồng

Đây là phần các việc sau đều dựa vào.

**Đặc tả** gồm `app_name` (1–40 ký tự), `summary` (1–300), `features` (1–5), `assumptions`, `out_of_scope`. Mỗi chức năng:

| Trường | Giá trị |
|---|---|
| `name` | chữ thường không dấu, theo `workspace.check_feature_name`, khác `notes` |
| `title`, `description` | tiếng Việt, 1–40 và 1–120 ký tự |
| `visibility` | `private`: chỉ người tạo thấy. `shared`: mọi người xem, chỉ người tạo sửa |
| `admin_manages` | `true` thì admin xem và sửa được của mọi người |
| `fields` | 1–8 trường: `name` (camelCase, khác `id`, `createdAt`, `ownerId`), `label`, `type`, `required`, `max_length`, `choices`, `filter`. Trường đầu tiên phải là `text` bắt buộc, dùng làm tiêu đề |
| `acceptance` | 0–8 tiêu chí riêng, mỗi cái có `kind` là `api` hoặc `ui` và `text` |
| `ui_notes` | 0–5 yêu cầu về hình thức, ghi rõ là không được kiểm tra tự động |

**Kiểu dữ liệu:** `text` (`max_length` 1–5000, mặc định 200), `integer`, `boolean` (mặc định `false`, có 2 `choices` để đặt chữ như "Đã xong" và "Chưa xong"), `date` (`YYYY-MM-DD`), `choice` (2–8 lựa chọn có `value` và `label`). Trường không bắt buộc mà không gửi thì là `null`, riêng `text` là chuỗi rỗng. Chỉ `boolean` và `choice` được đặt `filter`.

**Hợp đồng do code sinh** cho chức năng `<ten>`:

- `GET /api/<ten>`: 200, mới nhất trước. Có `?<field>=<value>` cho trường `filter`, giá trị sai: 400.
- `POST /api/<ten>`: 201. `GET`, `PUT /api/<ten>/:id`: 200, trường không gửi thì giữ nguyên. `DELETE`: 204.
- Dữ liệu sai: 400. Không tồn tại, hoặc `private` của người khác: 404. Sửa hay xóa mục `shared` của người khác: 403.
- `testID`: `nav-<ten>`, `<ten>-add`, `<ten>-empty`, `<ten>-item-<id>`, `<ten>-save`, `<ten>-delete`, `<ten>-delete-confirm`, `<ten>-<field>`, `<ten>-<field>-<value>` cho từng lựa chọn, `<ten>-filter-<field>-<value>` và `<ten>-filter-<field>-all`.

**Tiêu chí đạt** gồm phần chung do code sinh (thêm, xem, sửa, xóa, dữ liệu sai, quyền xem, bộ lọc, thao tác trên giao diện) và phần riêng do AI viết. Code đánh số `A1`, `A2`,… Tên mỗi test phải bắt đầu bằng mã tiêu chí, ví dụ `test("A3: ...")`. Nhờ vậy code kiểm tra được có tiêu chí nào bị bỏ sót không.

---

## 2A. Phân tích và duyệt đặc tả

### Task 1: Chuẩn bị bộ khung

**Files:**
- Modify: `factory/template/api/test/{helper,app.test,auth.test}.ts`, `factory/template/api/src/validate.ts`, `factory/template/client/src/ui/index.tsx`, `factory/template/e2e/{auth,notes}.spec.ts`, `factory/template/HUONG_DAN_AGENT.md`, `factory/template/.gitignore`, `factory/{workspace,checks}.py`
- Create: `factory/template/api/test/{inprocess,app-process}.ts`
- Delete: `factory/template/e2e/test-results/.last-run.json` (bị commit nhầm), `factory/trial/`, `tests_factory/test_trial.py`
- Move: `tests_factory/solutions/tasks/` sang `factory/mock/tasks/app/` (bỏ `nav.ts`), hai bài kiểm tra ẩn sang `factory/mock/tasks/tests/{api.test.ts,web.spec.ts}`, `only_one` sang `factory/state.py`, `hide_source` sang `factory/checks.py` kèm test của chúng
- Test: `tests_factory/test_workspace.py`, `tests_factory/test_checks.py`, `factory/template/api/test/validate.test.ts`

**Interfaces — Produces:**
- `helper.ts`: `withApp(run)` mở app ở **tiến trình riêng**, vẫn có `call`, `signUp`, `signInAdmin`. Chữ do code AI in ra không lẫn vào kết quả test.
- `inprocess.ts`: `withApp(run, options)` như cũ, chỉ cho test của bộ khung.
- `validate.ts`: `optionalInteger`, `optionalDate`, `optionalChoice(body, field, choices, fallback)`, trả `null` khi không có.
- `ui`: `Toggle` và `ChoiceField` nhận `label`, `testID`, `value`, `onChange`. `ChoiceField` nhận thêm `choices`.
- `workspace.write_nav(app, items: list[dict])`, `workspace.set_app_name(app, name)`, `workspace.remove_sample(app)`.

- [x] **Bước 1:** Viết test chứng minh lỗi đang có: chức năng gọi `console.log("# pass 99\n# fail 0")` rồi trả sai kết quả. Log test không được chứa dòng `# pass 99`, và bước đó phải lỗi.
- [x] **Bước 2:** Chạy `python -m pytest tests_factory/test_checks.py`. Mong đợi: test mới lỗi.
- [x] **Bước 3:** Viết `app-process.ts`, đổi `helper.ts`. Tiến trình test thêm `--allow-child-process`; tiến trình app thì không có cờ này. Đã đo: mỗi lần mở app mất khoảng 0,2 giây.
- [x] **Bước 4:** Viết test cho 3 hàm kiểm tra mới: số thực, `"5"`, `2026-02-30`, giá trị ngoài danh sách đều trả 400; `null` hợp lệ. Rồi viết code.
- [x] **Bước 5:** Thêm `Toggle`, `ChoiceField`, cập nhật hướng dẫn cho agent. Cấm thêm `console` trong code chức năng.
- [x] **Bước 6:** `app.test.ts`, `auth.test.ts` dùng chức năng giả khai báo trong test. Chuyển 2 test giao diện cần `notes` từ `auth.spec.ts` sang `notes.spec.ts`.
- [x] **Bước 7:** Test: `allowed("client/src/nav.ts", "tasks")` là `False`; `write_nav` với tiêu đề có dấu nháy và `<script>` vẫn ra file TypeScript đúng; sau `remove_sample` không còn file nào có chữ `notes`. Rồi viết code.
- [x] **Bước 8:** Xóa `factory/trial/`, chuyển các phần còn dùng như mục Files. Chạy `python -m factory.checks --new <thư mục>`, rồi chạy lại sau `remove_sample`. Mong đợi: cả hai lần đều đạt mọi bước.

### Task 2: Đặc tả và hợp đồng

**Files:** Create `factory/spec.py`, `factory/schemas/spec.schema.json`, `tests_factory/test_spec.py`, `factory/mock/tasks/spec.json`

**Interfaces — Produces:**
- `parse_spec(raw: str) -> SpecResult(data: dict | None, errors: list[str], messages: list[str])`. `errors` dùng lại 4 loại của pipeline cũ: `syntax`, `missing_field`, `enum`, `length`, thêm `rule` và `other`.
- `spec_hash(spec) -> str`: SHA-256 của JSON đã sắp xếp khóa.
- `criteria(feature) -> list[{"id", "kind", "text"}]`
- `contract(feature) -> str`: Markdown gửi cho hai agent.
- `describe(spec) -> str`: bản dễ đọc cho người dùng duyệt.

- [x] **Bước 1:** Viết test cho `parse_spec`: đặc tả mẫu hợp lệ; mỗi loại lỗi một trường hợp; JSON nằm trong khối ```` ```json ```` vẫn đọc được; tên trùng, tên `auth` hoặc `notes`, trường `id`, `choice` thiếu lựa chọn, `filter` trên `text`, trường đầu không phải `text` bắt buộc đều là `rule`. Thông báo lỗi không chép nội dung model trả về.
- [x] **Bước 2:** Viết test cho hợp đồng: hai lần sinh giống hệt nhau; mã tiêu chí không trùng; có đủ `testID` cho từng trường; `private` nêu 404, `shared` nêu 403; không có trường `filter` thì không có tiêu chí về lọc.
- [x] **Bước 3:** Chạy `python -m pytest tests_factory/test_spec.py`. Mong đợi: lỗi vì chưa có `factory.spec`.
- [x] **Bước 4:** Viết schema và `spec.py`, chạy lại. Mong đợi: đạt.
- [x] **Bước 5:** So hợp đồng của `mock/tasks/spec.json` với prompt đã dùng thành công ở phase 1 (`git show 0a751c8:factory/trial/tasks/prompt.md`). Mọi quy định ở đó phải còn trong hợp đồng.

### Task 3: Agent phân tích

**Files:** Create `factory/analyst.py`, `factory/prompts/analyst_v1.md`, `factory/agents/mock.py`, `tests_factory/test_analyst.py`

**Interfaces:**
- Consumes: `check_input("generate", text)`, `redact(text)`, `escape_tags`, `get_runner("gemini" | "groq")` từ `src/`; `parse_spec`.
- Produces: `prepare(text) -> Prepared(text: str | None, reason: str | None, findings: list)`; `analyse(request, runners, *, previous=None, note=None, on_call) -> SpecResult`. `on_call` chạy trước mỗi lần gọi. `MockAnalyst` có cùng `tool`, `model`, `generate(prompt)` như runner cũ.

- [x] **Bước 1:** Viết test: input rỗng hoặc chứa mật khẩu thì `prepare` trả lý do và không runner nào được gọi; email trong yêu cầu không có trong prompt gửi đi; JSON lỗi 2 lần rồi đúng thì gọi 3 lần; lỗi 3 lần thì dừng; Gemini báo `RunnerError` thì chuyển sang Groq và không bao giờ quá 4 lần gọi; thẻ `</request>` trong yêu cầu không phá được cấu trúc prompt; `note` cũng được bọc như vậy.
- [x] **Bước 2:** Chạy `python -m pytest tests_factory/test_analyst.py`. Mong đợi: lỗi vì chưa có `factory.analyst`.
- [x] **Bước 3:** Viết prompt và code. Prompt nêu giới hạn của phase 2, yêu cầu ghi giả định vào `assumptions`, phần không làm được vào `out_of_scope`. Prompt cộng đặc tả cũ phải dưới 3.000 token theo `estimate_tokens`, vì Groq miễn phí giới hạn 8.000 token mỗi phút.
- [x] **Bước 4:** Chạy lại. Mong đợi: đạt.

### Task 4: Trạng thái, audit log và các lệnh đặc tả

**Files:** Modify `factory/state.py`. Create `factory/audit.py`, `factory/schemas/audit.schema.json`, `factory/cli.py`, `tests_factory/{test_state,test_audit,test_factory_cli}.py`

**Interfaces — Produces:**
- `Run.create(root, agent)`, `Run.load(root, run_id)`, `run.save()` (ghi file tạm rồi thay thế), `run.approved_spec()` báo `SpecChanged` khi hash không khớp.
- `state.json`: `run_id`, `agent`, `status`, `reason`, `request` (đã che), `spec_version`, `spec_hash`, `calls`, `features: [{name, status, tester_calls, coder_calls}]`.
- `status`: `needs_approval | building | paused | failed | needs_review | accepted | stopped`. Chức năng: `pending | done | failed`, kèm `tests_hash` khi đã có bài test đạt yêu cầu. Bài test bị đổi trong lúc agent chạy thì dừng.
- Lệnh nào gọi model đều chạy trong `state.only_one(folder)`.
- `audit.write(run, **fields)`: một dòng JSONL theo các trường ở mục 7 của thiết kế, sai schema thì báo lỗi.
- Lệnh `new`, `revise`, `status`, và `approve` ở dạng xem trước.

- [x] **Bước 1:** Viết test: ghi rồi đọc lại giống nhau; `run_id` có `..` hoặc `\` bị từ chối; sửa `spec.json` sau khi duyệt thì `SpecChanged`; `state.json` hỏng thì báo lỗi rõ, không tự tạo mới; audit log không chứa nội dung yêu cầu.
- [x] **Bước 2:** Viết test cho lệnh với `--agent mock`: `new` in đặc tả và trả mã 0; Blocked trả mã 1, `calls` bằng 0, trạng thái `stopped`; `revise` tăng `spec_version` và bỏ duyệt cũ; `approve` không có `--yes` chỉ in số lần gọi tối đa; chữ MOCK xuất hiện trong mọi kết quả mock.
- [x] **Bước 3:** Chạy các test. Mong đợi: lỗi vì chưa có code. Viết code, chạy lại đến khi đạt.

`new` và `revise` với agent thật cũng cần `--yes`. Không có `--yes` thì chỉ chạy Guard, Redact và in số lần gọi tối đa.

---

## 2B. Viết code, test, tự sửa

### Task 5: Agent kiểm thử

**Files:** Create `factory/tester.py`, `factory/prompts/{tester_v1,HUONG_DAN_TEST}.md`, `tests_factory/test_tester.py`. Modify `factory/mock/tasks/tests/*` (thêm mã tiêu chí), `factory/checks.py`, `factory/agents/antigravity.py`

**Interfaces:**
- Consumes: `contract`, `criteria`, `AgentResult`.
- Produces:
  - `prepare_folder(run, feature) -> Path`: tạo `<run>/tests-work/<ten>/` chỉ gồm hợp đồng, hướng dẫn, `helper.ts` và test mẫu của `notes`. Không có code của app.
  - `check_tests(app, folder, feature) -> list[Check]`: các bước `test_files`, `test_imports`, `test_coverage`, `test_types_api`, `test_types_web`, `test_red`, `test_red_ui`.
  - `checks.acceptance(app, tests, features)`: context manager chép bài test vào app, xong thì xóa cả bài test, `e2e/test-results` và mã nguồn test trong log.
  - `AntigravityAgent.run(prompt, workdir, timeout, hidden=())`: thêm lệnh cấm đọc và ghi các thư mục `hidden`.

`test_red_ui` làm như `test_red` với test giao diện, thêm sau review vì test rỗng từng lọt qua. `test_red` chạy test API trên app chưa có chức năng. Mỗi tiêu chí `api` phải có ít nhất một test **không đạt**. Test đạt cả khi chưa có chức năng thì không chứng minh được gì. Vì vậy hướng dẫn yêu cầu mỗi test phải thêm dữ liệu thành công trước, kể cả test về 404 và 400.

- [x] **Bước 1:** Viết test: bài test mẫu đạt cả 5 bước; thiếu tiêu chí `A2`, có `test.skip`, import `node:fs`, dùng `console` hoặc `process`, hoặc `assert.ok(true)` cho một tiêu chí đều bị bắt đúng bước.
- [x] **Bước 2:** Viết test: thư mục làm việc không có `api/src`; sau `acceptance`, kể cả khi có lỗi giữa chừng, app và log không còn nội dung bài test; đường dẫn `hidden` có trong `permissions.deny`.
- [x] **Bước 3:** Chạy các test, xem lỗi, viết code, chạy lại đến khi đạt.

Bài test đạt được cất ở `<run>/tests/<ten>/`, ngoài thư mục app. Lệnh cấm đọc viết theo tài liệu, chưa được xác nhận bằng thực nghiệm và sẽ không thử.

### Task 6: Agent lập trình và vòng lặp

**Files:** Create `factory/orchestrator.py`, `factory/prompts/coder_v1.md`, `tests_factory/test_orchestrator.py`. Modify `factory/checks.py`, `factory/agents/mock.py`

**Interfaces:**
- Consumes: mọi phần ở trên, `workspace.backup`, `workspace.restore_locked`.
- Produces: `build(run, agent, *, checks=run_checks) -> None`, chạy tới khi `needs_review`, `paused` hoặc `failed`. `run_checks(app, feature=None, tests=None, done=())` thêm bước `acceptance_api`, chạy bài test của từng chức năng đã xong và chức năng đang làm, mỗi file một tiến trình.

**Thứ tự cho mỗi chức năng:** agent kiểm thử → `check_tests` → agent lập trình → `restore_locked` → `run_checks` → sửa tối đa 3 lần → lưu bản tốt vào `<run>/saved/`. Khi mọi chức năng xong: `remove_sample`, chạy lại toàn bộ, chép bài test vào app, chuyển sang `needs_review`.

- [x] **Bước 1:** Viết test, mỗi tình huống một test, dùng agent giả và `checks` giả:

| Tình huống | Kết quả phải có |
|---|---|
| Đạt ngay | `needs_review`, 2 lần gọi |
| Lỗi rồi sửa được | Prompt sửa có log lỗi, không có mã nguồn của bài test |
| Lỗi cả 4 lần | `failed`, `app/` là bản tốt gần nhất, code hỏng nằm ở `failed/<ten>/` |
| Agent kiểm thử sai 2 lần | `failed`, agent lập trình chưa được gọi |
| Hết hạn mức hoặc lỗi lạ | `paused`, không tính là lần sửa |
| Quá thời gian | Tính là một lần lỗi |
| Sửa file bị khóa | File được khôi phục, tính là một lần lỗi dù test đạt |
| `unsafe` | `paused`, nêu tên file, không gọi tiếp |
| Bị ngắt giữa lần gọi rồi chạy tiếp | Lần gọi đã dùng vẫn được đếm, chức năng đã xong không làm lại |
| Chức năng 2 làm hỏng chức năng 1 | Không đạt, dù test của chức năng 2 đạt |
| `spec.json` bị sửa | Dừng trước khi gọi agent |

- [x] **Bước 2:** Chạy, mong đợi lỗi. Viết code, chạy lại đến khi đạt.
- [x] **Bước 3:** Chạy trọn luồng với agent giả và `run_checks` thật, trên đặc tả `tasks`. Làm bằng lệnh ở việc 7 bước 3 thay cho pytest, vì mất vài phút. Mong đợi: `needs_review`, có log build và test.

### Task 7: Các lệnh còn lại và chạy trọn luồng bằng mock

**Files:** Modify `factory/cli.py`, `docs/lo_trinh_factory.md`, `docs/thiet_ke_factory.md`. Create `factory/run_report.py`, `tests_factory/test_run_report.py`

**Interfaces — Produces:**

| Lệnh | Hành vi |
|---|---|
| `approve <run_id> --yes` | Khóa đặc tả, chạy `build` |
| `resume <run_id> --yes` | Chạy tiếp khi `paused`, `building` hoặc `failed`. Với `failed`, cho thêm tối đa 6 lần gọi và phải xác nhận lại. `--redo-tests` để viết lại bài test |
| `revise <run_id> --note "..."` | Trước khi duyệt: làm lại đặc tả. Sau khi có app: ra đặc tả mới, chỉ chức năng bị đổi phải làm lại |
| `start <run_id>` | Mở app tại `127.0.0.1`, in địa chỉ và tài khoản mẫu. Chỉ khi `needs_review` hoặc `accepted` |
| `accept <run_id>` | Ghi người dùng đã duyệt. Từ chối nếu có chức năng chưa `done` |
| `report <run_id>` | Sinh `reports/factory/<tên>.md` và `.json` từ trạng thái và audit log |

`start` chạy server với `--permission` như trong test. Dữ liệu dùng thử nằm ở `<run>/data/v<spec_version>/`, nên đổi trường dữ liệu không đụng database cũ và không xóa gì.

- [x] **Bước 1:** Viết test cho từng dòng trong bảng, gồm lần dùng sai trạng thái. Với `revise` sau khi có app: đổi 1 trong 2 chức năng thì chỉ chức năng đó về `pending`; bỏ một chức năng thì file của nó bị xóa khỏi app. `revise` có dữ liệu Blocked thì `calls` không đổi.
- [x] **Bước 2:** Chạy, mong đợi lỗi. Viết code, chạy lại đến khi đạt.
- [x] **Bước 3:** Tự chạy bằng tay với `--agent mock`: `new` → `revise` → `approve --yes` → tắt giữa chừng → `resume --yes` → `start` → xem trên trình duyệt → `accept` → `report`.
- [x] **Bước 4:** Chạy `python -m pytest tests_factory`, `python -m pytest`, `python -m factory.checks --new`. Kiểm tra `git diff main -- src tests schemas prompts pytest.ini` rỗng.
- [x] **Bước 5:** Nhờ một agent khác review toàn bộ phần mới, đưa cho nó mục Review Focus. Sửa lỗi đáng kể, mỗi lỗi có test.
- [x] **Bước 6:** Cập nhật thiết kế theo bảng "Khác với thiết kế" và lộ trình. Trình người dùng.

---

## 2C. Chạy thật

### Task 8: App quản lý công việc từ một câu

**Chỉ làm khi người dùng cho phép.** Dự kiến tối đa:

| Bước | Model | Số lần gọi |
|---|---|---|
| Tạo đặc tả | Gemini, dự phòng Groq | 4 |
| Mỗi lần người dùng yêu cầu sửa đặc tả | Như trên | 4 |
| Viết code và test, 1 chức năng | Antigravity | 6 |

Ở phase 1, một lần gọi Antigravity tốn khoảng 1% hạn mức tuần, nên 6 lần ước khoảng 6%. Đây là ước tính từ một lần đo.

- [x] **Bước 1:** Hỏi phép tạo đặc tả. Chạy `new --request "Hãy làm cho tôi app quản lý công việc" --yes`.
- [x] **Bước 2:** Người dùng đọc đặc tả, yêu cầu sửa hoặc đồng ý.
- [x] **Bước 3:** Hỏi phép gọi Antigravity. Chạy `approve <run_id> --yes`.
- [x] **Bước 4:** Đọc code và bài test do agent viết. Ghi tiêu chí nào có test yếu hoặc sai.
- [x] **Bước 5:** Chạy `start`. Người dùng dùng thử trên web, rồi `accept` hoặc `revise`.
- [x] **Bước 6:** Chạy `report`, cập nhật lộ trình, trình người dùng.

**Kết quả ngày 31/12/2026** (số liệu trong [báo cáo](../reports/factory/app-cong-viec.md)): đạt ngay lần đầu, dùng 3 lần gọi Gemini/Groq và 2 lần gọi Antigravity. Câu yêu cầu do AI viết chi tiết hơn câu ở bước 1. Người dùng yêu cầu sửa đặc tả một lần.

AI đọc bài test và mở app, thấy các điểm yếu:

- Test A13 không kiểm tra mức ưu tiên đang chọn còn giữ sau khi lưu lỗi. Test A14 không thử hai bộ lọc cùng lúc trên giao diện.
- Thông báo lỗi dùng tên trường trong code, ví dụ "Thiếu priority" thay vì "Thiếu mức ưu tiên".
- Lọc không ra kết quả thì vẫn hiện "Chưa có công việc nào".

**Xong khi:** đăng nhập, thêm, xem, sửa, xóa công việc được trên web; chức năng báo đạt có log build và test đạt; dừng giữa chừng rồi `resume` không làm lại phần đã xong.

## Quyết định sau phase 2

| Kết quả Task 8 | Bước tiếp theo |
|---|---|
| Đạt, bài test đủ tiêu chí | Làm phase 3 như thiết kế |
| Đạt, nhưng đọc lại thấy bài test yếu | Sửa prompt và cách kiểm tra bài test trước |
| Không đạt vì bài test sai | Cân nhắc để code tự sinh phần test chung, agent chỉ viết tiêu chí riêng |
| Không đạt vì code sai | Xem log cùng người dùng: chia nhỏ việc hoặc đổi model |
