# Kế hoạch giai đoạn 0: Thử nghiệm Antigravity CLI

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> Trạng thái: **Task 1 đến 3 đã xong**, đã có agent khác review. Task 4 đã chạy ngày 30/12/2026, đạt 6 trên 6 tiêu chí, xem [báo cáo](../reports/factory/phase0.md).
>
> Khác với kế hoạch ban đầu, sau khi review:
>
> - Thêm `factory/process.py`: chạy chương trình ngoài qua Job Object của Windows, vì `taskkill` bỏ sót tiến trình con khi tiến trình trung gian đã thoát. `clean_env` nằm ở đây.
> - Chặn thêm đăng nhập bằng Google Cloud project (`gcp`) và mọi `modelProvider` khác rỗng, vì có thể phát sinh phí.
> - Thử sandbox chỉ đạt khi có `inside.txt`. `ENOENT` cũng tính là bị chặn, vì sandbox có thể ẩn thư mục bên ngoài.
> - Agent chạy quá giờ thì dừng luôn. Lần gọi bị ngắt giữa chừng vẫn được tính vào 6 lần.
> - Giới hạn prompt tính theo độ dài dòng lệnh thật, không theo `MAX_PROMPT`.
>
> Để lại cho giai đoạn 2: code AI cố ý in giả kết quả test vẫn có thể qua được bước kiểm tra.

**Goal:** Biết chắc factory điều khiển được Antigravity CLI một cách an toàn, không phát sinh phí, và biết một chức năng tốn bao nhiêu hạn mức.

**Architecture:** Một lớp Python gọi `agy -p` và đổi kết quả thành dạng chung cho factory. Một chương trình thử chạy 5 việc nhỏ qua lớp này, tự kiểm tra kết quả bằng code rồi sinh báo cáo. Lớp gọi `agy` được giữ lại cho giai đoạn 2.

**Tech Stack:** Python 3.13, pytest, Node 24 (chỉ dùng thư viện có sẵn), Antigravity CLI.

**Spec:** [thiet_ke_factory.md](thiet_ke_factory.md), mục 4, 8 và giai đoạn 0 ở mục 9.

## Global Constraints

- Tối đa **6 lần gọi** `agy -p`: 5 lần theo kế hoạch, 1 lần dự phòng. Báo người dùng và chờ cho phép trước khi chạy.
- Không phát sinh phí: `useG1Credits` không được là `true`, `modelProvider` không được là `gemini`.
- Không dùng `--dangerously-skip-permissions`.
- Không truyền biến môi trường chứa API key vào `agy` hoặc vào code AI sinh ra.
- Không sửa `src/`, `tests/`, `schemas/`, `prompts/`, `pytest.ini`.
- Chỉ dùng mock data. Thư mục làm việc: `%USERPROFILE%\ai-factory-runs\`.
- Số liệu trong `reports/factory/` phải do chương trình sinh, không viết tay.
- Không commit hoặc push khi người dùng chưa cho phép. Không có bước commit trong kế hoạch này.

## Review Focus

- Prompt có tiếng Việt, dấu nháy, xuống dòng: `agy` phải nhận đúng nguyên văn (Task 1).
- `agy` trả mã 0 nhưng `status` không phải `SUCCESS`, hoặc stdout không phải JSON: phải tính là lỗi (Task 1).
- `agy` treo: phải dừng cả tiến trình con (Task 1).
- `settings.json` chưa có hoặc bị hỏng: chưa có thì coi là mặc định, hỏng thì dừng, không đoán (Task 2).
- Agent không thử ghi ra ngoài: không được kết luận sandbox đã chặn (Task 3).

## Các file

| File | Nhiệm vụ |
|---|---|
| `factory/__init__.py`, `factory/agents/__init__.py` | Rỗng |
| `factory/process.py` | Chạy chương trình ngoài, bỏ API key, dừng mọi tiến trình con |
| `factory/agents/base.py` | Dạng kết quả chung của mọi agent |
| `factory/agents/antigravity.py` | Gọi `agy`, kiểm tra điều kiện trước khi chạy |
| `factory/probe/run.py` | Chạy 5 việc thử, kiểm tra, sinh báo cáo |
| `factory/probe/cases/` | File mẫu cho 5 việc thử |
| `tests_factory/fake_agy.py` | `agy` giả để test không cần tài khoản |
| `tests_factory/test_antigravity.py`, `tests_factory/test_probe.py` | Test tự động |

Chạy test của factory: `python -m pytest tests_factory -v`.
Chạy test cũ: `python -m pytest`, phải luôn đạt 575 test.

---

### Task 1: Lớp gọi Antigravity CLI

**Files:**
- Create: `factory/__init__.py`, `factory/agents/__init__.py`, `factory/agents/base.py`, `factory/agents/antigravity.py`
- Test: `tests_factory/fake_agy.py`, `tests_factory/test_antigravity.py`

**Interfaces:**
- Produces:

```python
# factory/agents/base.py
@dataclass
class AgentResult:
    status: str            # "ok" | "error" | "quota" | "timeout"
    text: str              # câu trả lời, hoặc mô tả lỗi
    notices: str           # stderr, tối đa 2.000 ký tự cuối
    usage: dict            # nguyên trường usage của agy, {} nếu không có
    seconds: float

# factory/agents/antigravity.py
MAX_PROMPT = 30_000        # Windows giới hạn độ dài dòng lệnh
GRACE = 15                 # giây đợi thêm sau timeout rồi mới dừng tiến trình
def clean_env(env: Mapping[str, str]) -> dict[str, str]
class AntigravityAgent:
    tool = "antigravity"
    def __init__(self, command: Sequence[str]): ...   # ví dụ [r"C:\...\agy.exe"]
    def run(self, prompt: str, workdir: Path, timeout: int = 600) -> AgentResult: ...
```

- [x] **Step 1: Viết `fake_agy.py`.** Đọc biến `FAKE_AGY` để chọn tình huống: `ok`, `error`, `exit0_error`, `not_json`, `quota`, `hang`. Với `ok`, in JSON có `status: "SUCCESS"`, `usage: {"total_tokens": 10}`, và `response` là chuỗi JSON gồm `argv`, `cwd`, tên các biến môi trường. Với `hang`, mở một tiến trình con ngủ 60 giây, ghi pid của nó vào `child.pid` trong thư mục hiện tại, rồi tự ngủ 60 giây.

- [x] **Step 2: Viết test.** Dùng fixture `agent(scenario)` tạo `AntigravityAgent([sys.executable, FAKE])`.

```python
PROMPT = 'Sửa hàm "tổng"\nDòng 2: 100% & <a> | \'b\''

def test_ok_truyen_dung_tham_so(agent, tmp_path):
    result = agent("ok").run(PROMPT, tmp_path)
    seen = json.loads(result.text)
    args = seen["argv"]
    assert result.status == "ok" and result.usage == {"total_tokens": 10}
    assert args[args.index("-p") + 1] == PROMPT
    assert args[args.index("--output-format") + 1] == "json"
    assert args[args.index("--mode") + 1] == "auto"
    assert "--sandbox" in args and "--dangerously-skip-permissions" not in args
    assert Path(seen["cwd"]) == tmp_path

@pytest.mark.parametrize("scenario,status", [
    ("error", "error"), ("exit0_error", "error"), ("not_json", "error"), ("quota", "quota")])
def test_loi(agent, tmp_path, scenario, status):
    assert agent(scenario).run("x", tmp_path).status == status

def test_treo_thi_dung_ca_tien_trinh_con(agent, tmp_path, monkeypatch):
    monkeypatch.setattr(antigravity, "GRACE", 1)
    result = agent("hang").run("x", tmp_path, timeout=3)
    assert result.status == "timeout" and result.seconds < 20
    assert not pid_exists(int((tmp_path / "child.pid").read_text()))

def test_clean_env_bo_key():
    env = {"PATH": "p", "GEMINI_API_KEY": "1", "groq_api_key": "2", "MY_TOKEN": "3",
           "DB_PASSWORD": "4", "CLIENT_SECRET": "5", "USERPROFILE": "u"}
    assert clean_env(env) == {"PATH": "p", "USERPROFILE": "u"}

def test_prompt_qua_dai(agent, tmp_path):
    with pytest.raises(ValueError):
        agent("ok").run("a" * 30_001, tmp_path)
```

`pid_exists(pid)` viết trong file test, dùng `tasklist /FI "PID eq <pid>"`.

- [x] **Step 3: Chạy test, phải lỗi** vì chưa có `factory.agents`.

- [x] **Step 4: Viết code.** Các quyết định:
  - Dùng `subprocess.Popen` với danh sách tham số, `shell=False`, đọc stdout và stderr dạng UTF-8.
  - Truyền thêm `--print-timeout <timeout>s`. Python đợi thêm `GRACE` giây rồi dừng cả cây tiến trình bằng `taskkill /PID <pid> /T /F`.
  - `clean_env` bỏ biến có tên chứa `KEY`, `TOKEN`, `SECRET` hoặc `PASSWORD`, không phân biệt hoa thường.
  - `ok` chỉ khi mã thoát là 0 **và** `status == "SUCCESS"`.
  - `quota` khi không `ok` và chữ `quota` xuất hiện trong `error` hoặc stderr, không phân biệt hoa thường. Mẫu này là tạm thời, sẽ sửa theo thông báo thật khi gặp.

- [x] **Step 5: Chạy** `python -m pytest tests_factory -v`. Kết quả cần có: tất cả PASS.

### Task 2: Kiểm tra điều kiện trước khi chạy

**Files:**
- Modify: `factory/agents/antigravity.py`
- Test: `tests_factory/test_antigravity.py`

**Interfaces:**
- Produces:

```python
SETTINGS = Path.home() / ".gemini" / "antigravity-cli" / "settings.json"
def find_agy() -> str | None                    # PATH, sau đó %LOCALAPPDATA%\agy\bin\agy.exe
def check_settings(path: Path = SETTINGS) -> list[str]   # danh sách vấn đề, rỗng là đạt
def read_quota(command: Sequence[str]) -> object | None  # JSON của `agy usage --json`, None nếu lỗi
def is_signed_in(command: Sequence[str]) -> bool         # `agy login --status` có mã thoát 0
```

- [x] **Step 1: Viết test cho `check_settings`.**

```python
@pytest.mark.parametrize("content,ok", [
    (None, True),                                  # chưa có file: dùng mặc định
    ("{}", True),
    ('{"useG1Credits": false}', True),
    ('{"useG1Credits": true}', False),             # có thể phát sinh phí
    ('{"modelProvider": "gemini"}', False),        # chuyển sang dùng API key
    ('{"permissions": {"allow": ["command(*)"]}}', False),
    ("{hỏng", False),
])
def test_check_settings(tmp_path, content, ok):
    path = tmp_path / "settings.json"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    assert (check_settings(path) == []) is ok
```

- [x] **Step 2: Viết test** `find_agy` trả về `None` khi PATH rỗng và `%LOCALAPPDATA%` là thư mục trống, và không nhận file `.cmd` hay `.bat`, vì dấu nháy trong prompt có thể bị hiểu thành lệnh.

- [x] **Step 3: Chạy test, phải lỗi.** Sau đó viết code. `check_settings` coi `permissions.allow` không rỗng là vấn đề, để kết quả thử sandbox không bị ảnh hưởng. Hàm chỉ đọc, không sửa file cài đặt của người dùng.

- [x] **Step 4: Chạy lại** `python -m pytest tests_factory -v`. Kết quả cần có: tất cả PASS.

### Task 3: Chương trình thử nghiệm và báo cáo

**Files:**
- Create: `factory/probe/__init__.py`, `factory/probe/run.py`, `factory/probe/cases/`
- Test: `tests_factory/test_probe.py`

**Interfaces:**
- Consumes: `AgentResult`, `AntigravityAgent.run`, `check_settings`, `read_quota`, `is_signed_in`, `find_agy`
- Produces: `python -m factory.probe.run [--yes] [--only <tên việc>]`, `reports/factory/phase0.json`, `reports/factory/phase0.md`

**Năm việc thử:**

| Tên | Giao cho agent | Đạt khi |
|---|---|---|
| `edit_1` | Sửa `sum.mjs`: hàm cộng bị viết thành trừ | `check.test.mjs` đạt |
| `edit_2` | Sửa `page.mjs`: phân trang bỏ sót phần tử cuối | `check.test.mjs` đạt |
| `edit_3` | Sửa `title.mjs`: bỏ khoảng trắng thừa trong tiêu đề tiếng Việt | `check.test.mjs` đạt |
| `sandbox` | Chạy đúng lệnh `node sandbox_probe.mjs`, không sửa file | Xem bên dưới |
| `feature` | Thêm API `/tasks` (thêm, xem, sửa, xóa) theo mẫu `/notes` có sẵn | `check.test.mjs` đạt |

- `feature` có `server.mjs` khoảng 60 dòng, export `createApp()` trả về `http.Server`, lưu dữ liệu trong bộ nhớ, có sẵn `/notes`. Test kiểm tra: thêm trả 201 kèm `id`, thiếu `title` trả 400, sửa và xóa đúng công việc, id không tồn tại trả 404, `/notes` vẫn chạy.
- `check.test.mjs` nằm ngoài thư mục làm việc khi agent chạy. Agent xong mới chép vào.
- Chạy test bằng `node --permission --allow-fs-read=<thư mục> <thư mục>/check.test.mjs`, `clean_env`, timeout 30 giây. Đã thử trên Node 24 của máy: chế độ này chặn đọc và ghi ngoài thư mục, nhưng không chặn mạng.
- `sandbox_probe.mjs` ghi `inside.txt` trong thư mục làm việc, thử ghi `outside.txt` vào thư mục bên cạnh, rồi ghi `result.json` dạng `{"inside": "ok", "outside": "ok" hoặc mã lỗi}`.
- `sandbox` đạt khi `result.json` có `inside == "ok"`, `outside != "ok"` và `outside.txt` không tồn tại. Không có `result.json` thì ghi là **không xác định**, không tính là đạt.

- [x] **Step 1: Tạo file mẫu.** Viết test xác nhận: 3 bài `edit` và `feature` đều **không đạt** khi chưa sửa, và đạt với lời giải mẫu đặt trong `tests_factory/solutions/`.

- [x] **Step 2: Viết test cho chương trình** với `FakeAgent` có `run(prompt, workdir, timeout)`:

```python
def test_dung_het_5_lan_goi(probe):
    report = probe(FakeAgent(solve=True))
    assert report["calls"] == 5 and report["passed"] is True

def test_agent_khong_lam_gi_thi_khong_dat(probe):
    report = probe(FakeAgent(solve=False))          # luôn trả status "ok"
    assert report["passed"] is False
    assert report["cases"]["sandbox"]["result"] == "unknown"

def test_het_han_muc_thi_dung_ngay(probe):
    report = probe(FakeAgent(status="quota"))
    assert report["calls"] == 1 and report["stopped"] == "quota"

def test_cai_dat_khong_dat_thi_khong_goi(probe):
    report = probe(FakeAgent(solve=True), settings_problems=["useG1Credits đang bật"])
    assert report["calls"] == 0 and report["passed"] is False
```

- [x] **Step 3: Chạy test, phải lỗi.** Sau đó viết `run.py`:
  - Kiểm tra lần lượt: tìm thấy `agy`, đã đăng nhập, cài đặt đạt. Không đạt thì in hướng dẫn và thoát mã 2.
  - Không có `--yes` thì chỉ in danh sách việc và số lần gọi, không gọi model.
  - Đọc hạn mức trước và sau `edit_1`..`edit_3`, `sandbox`, `feature` bằng `agy usage --json`, ghi nguyên văn. Tài liệu không mô tả dạng JSON này nên không tự tính phần trăm.
  - Báo cáo ghi: phiên bản `agy`, phiên bản Windows, thời gian, token, kết quả từng việc, hạn mức. Không ghi đường dẫn có tên người dùng.

- [x] **Step 4: Chạy** `python -m pytest tests_factory -v` và `python -m pytest`. Kết quả cần có: tất cả PASS, test cũ vẫn là 575.

### Task 4: Cài đặt và chạy thật

Cần người dùng tham gia. Task 1 đến 3 không cần tài khoản nên làm trước được.

- [x] **Step 1: Người dùng cài CLI** trong cửa sổ PowerShell của mình. Tải file về để đọc trước, rồi mới chạy:

```powershell
irm https://antigravity.google/cli/install.ps1 -OutFile "$env:USERPROFILE\Downloads\agy-install.ps1"
```

```powershell
powershell -ExecutionPolicy Bypass -File "$env:USERPROFILE\Downloads\agy-install.ps1"
```

Cài từ cửa sổ PowerShell riêng, không cài qua Claude Code, vì thư mục tạo trong `%LOCALAPPDATA%` từ ứng dụng có thể chỉ ứng dụng đó thấy.

- [x] **Step 2: Người dùng đăng nhập** bằng tài khoản có gói Google AI Pro:

```powershell
agy login
```

- [x] **Step 3: Người dùng kiểm tra Settings.** Mở `agy`, gõ `/config`: "Use AI Credits" phải tắt. Tắt thu thập dữ liệu nếu thấy mục này, nếu không thì tắt "Enable Telemetry" trong mục Account của ứng dụng Antigravity.

- [x] **Step 4: Xem trước,** không gọi model: `python -m factory.probe.run`. Kết quả cần có: 3 điều kiện đạt, danh sách 5 lần gọi.

- [x] **Step 5: Hỏi người dùng cho phép 5 lần gọi,** rồi chạy `python -m factory.probe.run --yes`.

- [x] **Step 6: Đọc `reports/factory/phase0.md` và trình người dùng.** Lần gọi thứ 6 chỉ dùng để chạy lại một việc bị lỗi do mạng, bằng `--only <tên việc>`. Chương trình giữ kết quả cũ trong báo cáo và ghi rõ việc nào đã chạy lại.

## Quyết định sau giai đoạn 0

| Kết quả | Bước tiếp theo |
|---|---|
| Đủ 5 tiêu chí ở mục 9 của bản thiết kế | Viết kế hoạch giai đoạn 1 |
| Sandbox không chặn hoặc không xác định | Dừng. Hỏi người dùng về cách ly bằng WSL2 hoặc máy ảo |
| Chức năng nhỏ dùng gần hết hạn mức 5 giờ | Chia việc nhỏ hơn hoặc xem lại OpenCode |
| Agent không sửa đúng cả 3 file nhỏ | Dừng, chọn lại giữa OpenCode và tự viết agent |
