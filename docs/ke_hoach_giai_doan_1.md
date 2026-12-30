# Kế hoạch giai đoạn 1: Bộ khung app

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> Trạng thái: **người dùng duyệt việc 1 đến 4 ngày 30/12/2026, đã xong**. Việc 5 và 6 cần hỏi trước khi làm.

**Goal:** Có một bộ khung app gồm API, web, mobile, đăng nhập và một chức năng mẫu. Một lệnh là build và test được. Cuối phase thử xem agent có thêm được một chức năng đầy đủ vào bộ khung không.

**Architecture:** API viết bằng TypeScript, chạy thẳng bằng Node 24, không dùng thư viện ngoài. Một bộ code Expo cho cả web và Android. API phục vụ luôn bản web đã build, nên web và API cùng địa chỉ. Mỗi chức năng là các file riêng được tự nạp, để agent chỉ thêm file, gần như không sửa file cũ.

**Tech Stack:** Node 24 (`node:http`, `node:sqlite`, `node:test`), Expo SDK 58 (React Native 0.88, React 19.3), Expo Router, TypeScript, Playwright dùng Edge có sẵn trên máy, Python cho factory.

**Spec:** [thiet_ke_factory.md](thiet_ke_factory.md) mục 6, 8 và giai đoạn 1 ở mục 9. Lộ trình: [lo_trinh_factory.md](lo_trinh_factory.md).

## Global Constraints

- Hỏi người dùng trước khi cài thư viện (Task 3), tạo máy ảo Android (Task 5) và gọi Antigravity (Task 6).
- Gọi Antigravity tối đa **3 lần**, chỉ ở Task 6. Không phát sinh phí.
- **Không thử thêm giới hạn của sandbox.** Người dùng đã từ chối việc này ngày 30/12/2026.
- Không sửa `src/`, `tests/`, `schemas/`, `prompts/`, `pytest.ini`. 575 test cũ luôn đạt.
- Phiên bản thư viện khóa trong `package-lock.json`, cài bằng `npm ci`.
- Server chỉ nghe ở `127.0.0.1`. Đặt `EXPO_NO_TELEMETRY=1` khi chạy Expo.
- Chỉ dùng mock data. App tạo ra nằm trong `%USERPROFILE%\ai-factory-runs\`.
- Chỉ commit khi người dùng yêu cầu.

## Review Focus

- Người dùng đoán `id` để xem ghi chú của người khác: phải trả 404, giống như không tồn tại (Task 2).
- Phiên đăng nhập hết hạn khi đang dùng: app về màn hình đăng nhập, không treo hay báo lỗi khó hiểu (Task 3).
- Bấm Lưu hai lần liên tiếp: chỉ tạo một ghi chú (Task 3).
- Cổng đã bị chương trình khác dùng: báo rõ, không test nhầm vào server khác (Task 4).
- Nội dung tiếng Việt có dấu, rất dài hoặc chứa `<script>`: lưu và hiện đúng nguyên văn (Task 2, 3).

## Cấu trúc bộ khung

```
factory/template/
├── api/
│   ├── package.json, tsconfig.json
│   ├── src/
│   │   ├── main.ts         mở cổng, phục vụ bản web
│   │   ├── app.ts          định tuyến, đọc JSON, xử lý lỗi
│   │   ├── auth.ts         đăng ký, đăng nhập, phiên
│   │   ├── db.ts           mở SQLite, tạo bảng, dữ liệu mẫu
│   │   ├── feature.ts      kiểu dữ liệu của một chức năng, phần tự nạp
│   │   └── features/notes.ts       chức năng mẫu
│   └── test/               all.ts, helper.ts, auth.test.ts, app.test.ts, notes.test.ts
├── client/
│   ├── app/                mỗi file là một màn hình (Expo Router)
│   │   ├── _layout.tsx, login.tsx, register.tsx
│   │   └── (app)/          cần đăng nhập: _layout.tsx, index.tsx, notes/index.tsx, notes/[id].tsx
│   └── src/                api.ts, session.tsx, token.ts, token.web.ts, nav.ts, ui/
├── e2e/                    playwright.config.ts, auth.spec.ts, notes.spec.ts
└── HUONG_DAN_AGENT.md      quy ước để agent làm theo
```

**File agent được tạo hoặc sửa** khi thêm chức năng `<ten>`: `api/src/features/<ten>.ts`, `api/test/<ten>.test.ts`, `client/app/(app)/<ten>/**`, `client/src/nav.ts`. Mọi file khác bị khóa.

---

### Task 1: Chuẩn bị phần chạy chương trình và cố định model

**Files:**
- Modify: `factory/process.py`, `factory/agents/antigravity.py`, `factory/probe/run.py`
- Test: `tests_factory/test_process.py`, `tests_factory/test_antigravity.py`

**Interfaces:**
- Produces:

```python
# factory/process.py
def run(args, timeout, cwd=None, env=None) -> Finished          # env: biến thêm vào sau khi đã lọc key
@contextmanager
def background(args, *, log: Path, cwd=None, env=None) -> Iterator[subprocess.Popen]
# rời khối with thì mọi tiến trình con đều dừng

# factory/agents/antigravity.py
MODEL = "gemini-4-neon-medium"
class AntigravityAgent:
    def __init__(self, command, model=MODEL)                      # thêm "--model", model vào lệnh
def project_state() -> dict                                       # so trước và sau mỗi lần gọi
```

- [x] **Step 1: Viết test:** `run` truyền được `env` thêm nhưng vẫn bỏ `GEMINI_API_KEY` có sẵn; rời `background` thì tiến trình con của tiến trình con cũng dừng, kể cả khi khối `with` báo lỗi; lệnh gọi `agy` có `--model gemini-4-neon-medium`.
- [x] **Step 2: Chạy test, phải lỗi. Viết code. Chạy lại, phải đạt.** Dùng chung `_Job` cho `run` và `background`.
- [x] **Step 3: Thêm `model` vào báo cáo thử nghiệm.** Báo cáo phase 0 cũ không có trường này thì hiện "không ghi lại". Không sửa tay file báo cáo cũ.

- [x] **Step 4: Thêm 2 lớp bảo vệ dự án.** Mỗi lần gọi có quy tắc cấm agent đọc và ghi thư mục dự án (nơi có `.env`), truyền bằng `--settings`, không sửa cài đặt của người dùng. Sau mỗi lần gọi, file của dự án bị thay đổi thì trả trạng thái `unsafe` và dừng. Quy tắc cấm viết theo tài liệu, chưa kiểm chứng trên CLI thật. Lớp thứ hai chỉ phát hiện việc sửa, không phát hiện việc đọc.

Chọn `gemini-4-neon-medium` vì hạn mức trừ theo giá token, và Neon rẻ hơn Carbon. Nếu Task 6 tốn quá nhiều hạn mức thì cân nhắc Hydrogen hoặc Helium.

### Task 2: API của bộ khung

**Files:**
- Create: mọi file trong `factory/template/api/`

**Interfaces:**
- Produces:

```ts
// src/feature.ts
export type Role = "admin" | "member";
export type User = { id: number; email: string; name: string; role: Role };
export type Context = { db: DatabaseSync; user: User; params: Record<string, string>; query: URLSearchParams; body: Record<string, unknown> };
export type Reply = { status: number; data?: unknown };
export type Route = { method: "GET" | "POST" | "PUT" | "DELETE"; path: string; roles?: Role[]; handler: (ctx: Context) => Reply };
export type Feature = { schema: string; routes: Route[] };
export class HttpError extends Error { constructor(status: number, message: string) }

// mỗi file trong src/features/ có: export default { schema, routes } satisfies Feature
// tên file là tên chức năng, đường dẫn là /api/<tên file>

// src/app.ts
export async function createApp(options: { dataDir: string; webDir?: string }): Promise<http.Server>
```

**Hành vi:**

| Đường dẫn | Kết quả |
|---|---|
| `POST /api/auth/register` `{email, name, password}` | 201 `{token, user}`, vai trò `member`. Email trùng: 409. Email sai, tên rỗng, mật khẩu dưới 8 ký tự: 400 |
| `POST /api/auth/login` | 200 `{token, user}`. Sai email hoặc mật khẩu: 401, cùng một thông báo |
| `POST /api/auth/logout` | 204, token cũ không dùng được nữa |
| `GET /api/auth/me` | 200 `{user}` |
| `GET /api/notes` | Ghi chú của mình, mới nhất trước. `admin` xem được tất cả |
| `POST /api/notes` `{title, body}` | 201. `title` rỗng hoặc trên 200 ký tự: 400 |
| `GET`, `PUT`, `DELETE /api/notes/:id` | 200, 200, 204. Ghi chú của người khác: 404 |

- Thiếu token, token sai hoặc quá 7 ngày: 401. Sai vai trò: 403. Đường dẫn lạ: 404. JSON hỏng: 400. Nội dung trên 100 KB: 413. Lỗi không lường trước: 500, không lộ chi tiết.
- Mật khẩu băm bằng `scrypt` với salt riêng. Token là 32 byte ngẫu nhiên, database chỉ lưu mã hash của token.
- Mọi câu SQL dùng tham số. Chỉ `db.ts` được `import` `node:sqlite` dạng giá trị, file khác chỉ dùng kiểu.
- Dữ liệu mẫu: `admin@example.com` và `member@example.com`, mật khẩu mẫu ghi trong `db.ts`. Chỉ tạo khi database trống.
- `main.ts` đọc `PORT` (mặc định 3100), `DATA_DIR`, `WEB_DIR`. Cổng bận thì in lỗi rõ và thoát mã 1.

- [x] **Step 1: Viết `test/helper.ts`** gồm `withApp(run)`: tạo thư mục dữ liệu riêng, mở cổng ngẫu nhiên, trả hàm `call(method, path, body?, token?)`, và đóng app khi xong.
- [x] **Step 2: Viết test** cho từng dòng trong bảng và danh sách trên, cùng các test:

```ts
test("không xem được ghi chú của người khác", ...)   // GET, PUT, DELETE đều 404, ghi chú còn nguyên
test("nội dung giữ nguyên văn", ...)                 // "Họp <script>alert(1)</script> 'nháy' 🎉"
test("đăng xuất làm mất hiệu lực token", ...)
test("token quá 7 ngày bị từ chối", ...)             // sửa thời gian hết hạn trực tiếp trong database
test("hai lần mở cùng database không tạo dữ liệu mẫu hai lần", ...)
test("file web không đọc được ra ngoài webDir", ...) // GET /../api/package.json và dạng %2e%2e
```

- [x] **Step 3: Chạy test, phải lỗi. Viết code. Chạy lại, phải đạt.**

Lệnh chạy test API, dùng chung cho cả phase:

```
node --permission --allow-fs-read=<app> --allow-fs-write=<app>/api/.test-data --test-reporter=tap <app>/api/test/all.ts
```

`all.ts` nạp lần lượt mọi file `*.test.ts`. Không dùng `node --test`, vì đã thử và cờ này không tìm được file test khi bật `--permission`.

### Task 3: Giao diện web và mobile

**Cần hỏi người dùng trước:** cài thư viện npm. Danh sách trực tiếp: `expo`, `expo-router`, `expo-secure-store` và các thư viện Expo Router yêu cầu, `react`, `react-dom`, `react-native`, `react-native-web`, `@expo/metro-runtime`, `typescript`, `@types/node`, `@types/react`, `@playwright/test`. Không tải trình duyệt mới, dùng Edge có sẵn.

**Files:**
- Create: mọi file trong `factory/template/client/`, `factory/template/e2e/`

**Interfaces:**
- Consumes: API ở Task 2
- Produces:

```ts
// client/src/api.ts
export class ApiError extends Error { status: number }
export function request<T>(method: string, path: string, body?: unknown): Promise<T>
// web: cùng địa chỉ. Android: EXPO_PUBLIC_API_URL, mặc định http://localhost:3100 qua adb reverse
// client/src/session.tsx
export function useSession(): { user: User | null; loading: boolean; signIn(...); register(...); signOut() }
// client/src/nav.ts
export const NAV: { href: string; title: string; testID: string }[]
// client/src/ui/: Screen, Button, Field, ListItem, ErrorText, EmptyText
```

- [x] **Step 1: Tạo dự án** bằng `npx create-expo-app@latest client --template blank-typescript@58 --no-install --no-agents-md`, thêm thư viện bằng `npx expo install`, giữ `package-lock.json`.
- [x] **Step 2: Viết test Playwright.** `playwright.config.ts` dùng `channel: "msedge"`, tự mở API ở cổng riêng với database trống, `reuseExistingServer: false`.

```ts
test("đăng ký, đăng xuất, đăng nhập lại", ...)
test("đăng nhập sai thì hiện lỗi và ở lại trang", ...)
test("chưa đăng nhập mà mở /notes thì về trang đăng nhập", ...)
test("thêm, xem, sửa, xóa ghi chú", ...)
test("tải lại trang vẫn còn đăng nhập", ...)
test("phiên hết hạn thì về trang đăng nhập", ...)        // xóa phiên trên server rồi bấm Lưu
test("bấm Lưu hai lần chỉ tạo một ghi chú", ...)
test("tiếng Việt và <script> hiện đúng nguyên văn", ...)
```

- [x] **Step 3: Viết giao diện.** Các quyết định:
  - `testID` theo mẫu `<chức năng>-<phần tử>`: `notes-add`, `notes-title`, `notes-body`, `notes-save`, `notes-delete`, `notes-item-<id>`, `login-email`, `login-password`, `login-submit`.
  - Token lưu bằng `expo-secure-store` trên Android và `localStorage` trên web, vì SecureStore không hỗ trợ web.
  - Nút bị khóa khi đang gửi. Lỗi 401 thì xóa phiên và về trang đăng nhập.
  - Có trạng thái đang tải, danh sách trống và lỗi mạng.
  - Giao diện rõ ràng, dùng được ở chiều rộng 375 px và 1280 px.
- [x] **Step 4: Kiểm tra:** `tsc --noEmit` cho cả `api` và `client` không lỗi, `npx expo export --platform web` thành công, test Playwright đạt.
- [x] **Step 5: Xem trực tiếp** trên trình duyệt ở hai chiều rộng trên, chụp ảnh.
- [x] **Step 6: Viết `HUONG_DAN_AGENT.md`,** tối đa 80 dòng: file được sửa, quy ước API, quy ước `testID`, trỏ tới `notes` làm mẫu.

### Task 4: Một lệnh tạo app, build và test

**Files:**
- Create: `factory/workspace.py`, `factory/checks.py`
- Test: `tests_factory/test_workspace.py`, `tests_factory/test_checks.py`

**Interfaces:**
- Produces:

```python
# factory/workspace.py
def create_app(dest: Path) -> None                     # chép bộ khung, dest phải chưa có hoặc trống
def snapshot(app: Path) -> dict[str, str]              # đường dẫn -> sha256, bỏ node_modules, dist, dữ liệu
def allowed(path: str, feature: str) -> bool
def backup(app: Path, dest: Path) -> None              # chép app trước khi agent làm, bỏ node_modules, dist, dữ liệu
def restore_locked(app: Path, saved: Path, feature: str) -> list[str]
# so với bản đã lưu: khôi phục file bị khóa, xóa file lạ, trả về danh sách vi phạm

# factory/checks.py
@dataclass
class Check: name: str; passed: bool; seconds: float; log: str
def check_imports(app: Path, feature: str) -> Check
def run_checks(app: Path, feature: str | None = None) -> list[Check]   # dừng ở bước lỗi đầu tiên
# python -m factory.checks --new <thư mục>   |   python -m factory.checks <thư mục>
```

Thứ tự bước: `install`, `imports` (khi có `feature`), `types_api`, `types_client`, `api_tests`, `build_web`, `e2e`.

- [x] **Step 1: Viết test `workspace`:** `create_app` từ chối thư mục có file; `allowed` nhận đúng 4 nhóm file ở trên và từ chối `client/app/tasks/../login.tsx`, `api/src/features/notes.ts`; `restore_locked` khôi phục file bị sửa hoặc bị xóa, xóa file lạ, giữ file hợp lệ.
- [x] **Step 2: Viết test `check_imports`:**

```python
@pytest.mark.parametrize("line,ok", [
    ('import type { Feature } from "../feature.ts";', True),
    ('import { HttpError } from "../feature.ts";', True),
    ('import { DatabaseSync } from "node:sqlite";', False),
    ('import { spawn } from "node:child_process";', False),
    ('const fs = await import("node:fs");', False),
    ('const m = process.getBuiltinModule("node:fs");', False),
    ('const f = require("fs");', False),
    ('eval("1");', False),
])
```

Danh sách cho phép: file trong app, và với giao diện thêm `react`, `react-native`, `expo-router`. File test API được thêm `node:test`, `node:assert/strict`. Đây là lớp giảm rủi ro, không chặn được code cố tình che giấu. Lý do cần: chế độ `--permission` của Node không chặn `node:sqlite` mở file ở nơi khác.

- [x] **Step 3: Viết test `run_checks`** với bước giả: dừng ở bước lỗi đầu tiên; ghi log ra file; `api_tests` không đạt khi không thấy dòng tổng kết của test runner; test giao diện tự chọn cổng trống.
- [x] **Step 4: Chạy test, phải lỗi. Viết code. Chạy lại, phải đạt.** Test của factory không tự chạy `npm ci`, để giữ tốc độ.
- [x] **Step 5: Chạy thật** `python -m factory.checks --new <thư mục trống>`. Kết quả cần có: mọi bước đạt.
- [x] **Step 6: Thử giới hạn quyền.** `npm ci --ignore-scripts` có build được không, và phần nào chạy được dưới `--permission`. Giữ thiết lập chặt nhất mà vẫn chạy được, ghi phần không giới hạn được vào mục 8 của bản thiết kế. Bước này chỉ thử với code của bộ khung, không liên quan sandbox của Antigravity.

### Task 5: Chạy trên Android

> **Hoãn ngày 30/12/2026** theo quyết định của người dùng: mở máy ảo làm máy tính tự khởi động lại 2 lần. Code và test đơn vị đã có, kịch bản chưa chạy hết lần nào. Xem [lộ trình](lo_trinh_factory.md).

**Người dùng làm:** mở Android Studio, vào Device Manager, tạo máy ảo tên `factory` với ảnh Android 36.1 `x86_64` đã có sẵn. Expo Go sẽ được Expo CLI tự cài vào máy ảo, cần người dùng đồng ý trước.

**Files:**
- Create: `factory/android.py`
- Test: `tests_factory/test_android.py`

**Interfaces:**
- Consumes: `background`, `run`
- Produces: `python -m factory.android <thư mục app> [--spec notes]`

- [ ] **Step 1: Viết test** cho phần đọc màn hình: từ XML mẫu của `uiautomator dump`, tìm phần tử theo `testID` và tính điểm giữa để bấm; không thấy thì báo lỗi kèm danh sách `testID` đang có.
- [ ] **Step 2: Viết code:** mở máy ảo, chờ khởi động xong tối đa 4 phút, `adb reverse` cổng 3100 và cổng Metro, mở API và Expo, chạy kịch bản, chụp ảnh, dừng mọi tiến trình đã mở. Không dừng máy ảo mà người dùng tự mở.
- [ ] **Step 3: Kịch bản:** đăng nhập `member@example.com`, tạo ghi chú, sửa, xóa. Tạo một ghi chú qua API như phía web rồi kiểm tra nó hiện trên Android. Dữ liệu gõ dùng chữ không dấu, vì `adb input text` không gõ được tiếng Việt.
- [ ] **Step 4: Chạy thật,** ghi thời gian khởi động và RAM còn trống thấp nhất. Nếu máy không chạy nổi thì dừng, báo người dùng và đề xuất dùng điện thoại Android thật.

### Task 6: Thử agent thêm một chức năng

**Cần hỏi người dùng trước:** tối đa 3 lần gọi Antigravity.

**Files:**
- Create: `factory/trial/__init__.py`, `factory/trial/run.py`, `factory/trial/tasks/prompt.md`, `factory/trial/tasks/hidden.test.ts`, `factory/trial/tasks/hidden.spec.ts`, `factory/report.py`
- Test: `tests_factory/test_trial.py`

**Interfaces:**
- Consumes: `create_app`, `backup`, `restore_locked`, `run_checks`, `AntigravityAgent`, `scrub`
- Produces: `python -m factory.trial.run [--yes]`, `reports/factory/phase1.json`, `reports/factory/phase1.md`

**Chức năng thử:** quản lý công việc `tasks`, gồm tiêu đề và trạng thái xong. Mỗi người chỉ thấy công việc của mình. Có API, màn hình danh sách, màn hình thêm và sửa, mục trong menu và test API.

- [x] **Step 1: Viết bài kiểm tra ẩn** (API và Playwright) mà agent không thấy. Prompt phải nêu đủ mọi điều bài kiểm tra đòi hỏi, gồm cả tên `testID`.
- [x] **Step 2: Viết lời giải mẫu** trong `tests_factory/solutions/tasks/`, xác nhận bài kiểm tra ẩn không đạt khi chưa có chức năng và đạt với lời giải mẫu.
- [x] **Step 3: Viết test cho chương trình** với agent giả: đạt ngay lần đầu thì chỉ gọi 1 lần; lỗi thì gửi lại phần log cuối, tối đa 2 lần sửa; sửa file bị khóa thì khôi phục và ghi vi phạm; hết hạn mức hoặc quá giờ thì dừng; tổng không quá 3 lần gọi, kể cả khi chạy lại lệnh.
- [x] **Step 4: Chạy test, phải lỗi. Viết code. Chạy lại, phải đạt.** Mỗi lần gọi có timeout 15 phút. Dùng lại cách lưu báo cáo của `factory/probe/run.py`, tách phần chung ra `factory/report.py` thay vì chép lại.
- [ ] **Step 5: Hỏi người dùng, rồi chạy thật.** Báo cáo ghi: model, số lần gọi, kết quả từng bước kiểm tra, file bị khóa đã sửa, thời gian, token, hạn mức trước và sau.
- [ ] **Step 6: Đọc code agent viết** và xem giao diện, ghi nhận xét cho người dùng.

### Task 7: Kết thúc phase

- [ ] Chạy lại `python -m pytest tests_factory`, `python -m pytest`, và `python -m factory.checks --new <thư mục trống>`.
- [ ] Nhờ một agent khác review toàn bộ phần mới, sửa lỗi đáng kể.
- [ ] Cập nhật [lo_trinh_factory.md](lo_trinh_factory.md), trình người dùng.

## Quyết định sau phase 1

| Kết quả Task 6 | Bước tiếp theo |
|---|---|
| Đạt trong 1 đến 2 lần gọi | Làm phase 2 như thiết kế |
| Đạt ở lần thứ 3 | Sửa bộ khung và hướng dẫn cho agent trước, rồi mới làm phase 2 |
| Không đạt | Dừng, xem log cùng người dùng: chia nhỏ chức năng, đổi model hoặc đổi công cụ |
| Đạt nhưng tốn trên 5% hạn mức tuần | Tính lại phạm vi mạng xã hội trước khi làm tiếp |
