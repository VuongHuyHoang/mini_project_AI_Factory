"""Máy chủ của trang factory. Chỉ nhận kết nối từ máy này, và mọi thao tác đều chạy đúng các lệnh trong factory/cli.py."""
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from factory import process, shots, system
from factory.agents import events
from factory.report import scrub
from factory.run_report import MOCK_NOTE
from factory.state import RUNS, Run, RunError
from factory.web import limits, replay, view
from factory.web.plain import plain

ROOT = Path(__file__).parents[2]
STATIC = Path(__file__).with_name("static")
SCRIPTS = ("main", "core", "board", "robot", "motion", "drawer", "player", "app", "dom", "dialogs", "pages", "run")
STYLES = ("parts", "board", "robot", "app")
FILES = {
    "/": ("index.html", "text/html"),
    "/cu": ("cu.html", "text/html"),  # trang trước phase 3E, giữ tới khi người dùng đồng ý xóa
    "/icon.svg": ("icon.svg", "image/svg+xml"),
    **{f"/{name}.js": (f"{name}.js", "text/javascript") for name in SCRIPTS},
    **{f"/{name}.css": (f"{name}.css", "text/css") for name in STYLES},
}
MAX_BODY = 100_000
RUN_ID = r"\d{8}-\d{6}(?:-\d+)?"

# Lệnh được phép gọi từ web: các tham số của nó. Tham số chữ luôn viết --tên=giá trị để không bị hiểu thành tùy chọn khác.
LONG = {"new": ("request", "agent", "no-ask", "out", "mode"), "revise": ("note",), "answer": ("answers-json",), "approve": ("wait", "mode"), "resume": ("redo-tests", "cancel-fix", "wait"),
        "fix": ("feature", "note", "finding", "ui-finding", "no-proof", "wait"), "review": (), "shots": ()}
SHORT = {"accept": (), "color": ("name",), "style": ("name",), "report": (), "tweak": ("patch-json",), "sync": ("out",)}
FREE = ("shots",)  # không gọi model và không có --yes
ENV = {"PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}


def command(name, run_id, options, yes=False):
    """Dòng lệnh CLI. RunError nếu trang gửi thứ không có trong danh sách."""
    allowed = LONG.get(name, SHORT.get(name))
    if allowed is None or not isinstance(options, dict) or set(options) - set(allowed):
        raise RunError("Yêu cầu không hợp lệ")
    args = [sys.executable, "-m", "factory.cli", name]
    if name != "new":
        if not isinstance(run_id, str) or not re.fullmatch(RUN_ID, run_id):
            raise RunError("Mã lần chạy không hợp lệ")
        args.append(run_id)
    for key, value in options.items():
        if value is True:
            args.append(f"--{key}")
        elif isinstance(value, str) and "\0" not in value and len(value) <= 20_000:
            args.append(value if name in ("color", "style") else f"--{key}={value}")
        elif value is not False:
            raise RunError("Yêu cầu không hợp lệ")
    return args + ["--yes"] * (yes and name in LONG and name not in FREE)


def seal(name, run_id, options):
    """Mã của đúng việc đã cho người dùng xem trước. Lệnh, lần chạy hoặc trạng thái của nó đổi thì mã đổi theo."""
    state = Run.load(RUNS, run_id).data if name != "new" else None
    return hashlib.sha256(json.dumps([name, run_id, options, state], sort_keys=True).encode()).hexdigest()


def seal_system(action, run_ids):
    """Mã xác nhận gắn với đúng danh sách lần chạy và trạng thái của chúng cho thao tác dọn/xóa."""
    if action not in ("clean", "delete") or not isinstance(run_ids, list) or not run_ids:
        raise RunError("Yêu cầu không hợp lệ")
    cleaned = sorted(dict.fromkeys(run_ids))
    states = []
    for run_id in cleaned:
        if not isinstance(run_id, str) or not re.fullmatch(RUN_ID, run_id):
            raise RunError("Mã lần chạy không hợp lệ")
        run = Run.load(RUNS, run_id)
        states.append([run.id, run.data["agent"], run.data["status"]])
    return hashlib.sha256(json.dumps(["system", action, states], sort_keys=True).encode()).hexdigest()


def quick(args):
    """Chạy một lệnh ngắn, trả (mã thoát, chữ in ra)."""
    done = subprocess.run(args, cwd=ROOT, env=os.environ | ENV, capture_output=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=120)
    if done.returncode and done.stderr.strip():
        return done.returncode, "Lệnh bị lỗi: " + scrub(done.stderr.strip().splitlines()[-1])
    return done.returncode, scrub(done.stdout.strip())


def summary(text):
    """Phần người dùng cần đọc trong bản xem trước: bỏ đặc tả đã hiện trên trang và hướng dẫn dành cho dòng lệnh."""
    mock = text.startswith(MOCK_NOTE) or "chưa gọi agent giả" in text
    text = text.removeprefix(MOCK_NOTE).split("\nĐây là bản xem trước")[0].strip()
    text = text[text.rfind("Phải làm "):] if "Phải làm " in text else text
    return text + "\nApp này chạy thử bằng agent giả, nên không gọi model thật và không tốn lượt." * mock


def _human_bytes(num):
    if num >= 1024 ** 3:
        return f"{num / 1024 ** 3:.2f} GB"
    if num >= 1024 ** 2:
        return f"{num / 1024 ** 2:.1f} MB"
    if num >= 1024:
        return f"{num / 1024:.0f} KB"
    return f"{num} B"


class Background:
    """Một chương trình chạy nền, dừng được cùng mọi tiến trình con."""

    def __init__(self, args, log, on_done=None):
        self.log, self.code, self.stopped, self._on_done = log, None, False, on_done
        self._ready, self._process = threading.Event(), None
        self._thread = threading.Thread(target=self._run, args=(args,), daemon=True)
        self._thread.start()
        self._ready.wait(10)

    def _run(self, args):
        try:
            with process.background(args, log=self.log, cwd=ROOT, env=dict(os.environ) | ENV) as self._process:
                self._ready.set()
                self.code = self._process.wait()
        except OSError:
            self.code = -1
        finally:
            self._ready.set()
            if self._on_done:
                self._on_done()

    @property
    def running(self):
        return self._thread.is_alive()

    def stop(self):
        self.stopped = True
        if self._process and self.running:
            self._process.kill()
        self._thread.join(20)

    def lines(self, count=400):
        try:
            return scrub(self.log.read_text(encoding="utf-8", errors="replace")).splitlines()[-count:]
        except OSError:
            return []


MAX_JOBS = 2


class Factory:
    """Quản lý đa việc chạy nền song song (tối đa MAX_JOBS app khác nhau) và 1 app đang mở thử."""

    def __init__(self, max_jobs=MAX_JOBS):
        self.lock = threading.RLock()
        self.max_jobs = max_jobs
        self.entries = []  # danh sách {"work": Background, "about": dict}, mới nhất ở cuối
        self.work, self.about, self.open, self.trial = None, {}, None, None
        self.closing = threading.Event()
        self._cond = threading.Condition()
        self._seq = 0

    def bump(self):
        with self._cond:
            self._seq += 1
            self._cond.notify_all()

    def wait_change(self, seen_seq, timeout):
        with self._cond:
            if self._seq == seen_seq and not self.closing.is_set():
                self._cond.wait(timeout)
            return self._seq

    def shutdown(self):
        self.closing.set()
        self.bump()
        self.stop()
        self.close()

    def _log(self, name):
        folder = RUNS / "web-logs"
        folder.mkdir(parents=True, exist_ok=True)
        return folder / f"{datetime.now():%Y%m%d-%H%M%S-%f}-{name}.log"

    def _format_entry(self, entry):
        work, about = entry["work"], entry["about"]
        if about["run_id"] is None:  # lệnh new: mã lần chạy chỉ có sau khi lệnh tạo thư mục
            fresh = sorted(p.name for p in RUNS.glob("2*") if re.fullmatch(RUN_ID, p.name) and p.name not in about["before"])
            about["run_id"] = fresh[0] if fresh else None
        return {
            "id": about["id"], "command": about["command"], "run_id": about["run_id"], "running": work.running,
            "code": work.code, "stopped": work.stopped, "started": about["started"],
            "lines": plain("\n".join(work.lines()), view.titles_of(about["run_id"])).splitlines(),
        }

    def all_jobs(self):
        """Danh sách các việc đang chạy (hoặc việc gần nhất nếu không còn việc nào chạy)."""
        with self.lock:
            running = [self._format_entry(e) for e in self.entries if e["work"].running]
            if running:
                return running
            return [self._format_entry(self.entries[-1])] if self.entries else []

    def job(self):
        """Việc chính (đang chạy mới nhất, hoặc vừa kết thúc gần nhất) để tương thích giao diện hiện có."""
        with self.lock:
            if not self.entries:
                return None
            for entry in reversed(self.entries):
                if entry["work"].running:
                    return self._format_entry(entry)
            return self._format_entry(self.entries[-1])

    def start(self, name, run_id, options, confirmed=None):
        args = command(name, run_id, options, yes=True)
        if name not in LONG:
            raise RunError("Yêu cầu không hợp lệ")
        if name not in FREE and confirmed != seal(name, run_id, options):
            raise RunError("App đã thay đổi sau khi bạn xem trước. Chưa chạy gì, hãy xem lại rồi bấm lại")
        with self.lock:
            active = [e for e in self.entries if e["work"].running]
            for e in active:
                if (run_id and e["about"]["run_id"] == run_id) or (name == "new" and e["about"]["command"] == "new"):
                    raise RunError("Đang có việc khác chạy cho app này. Đợi xong hoặc dừng việc đó trước")
            if len(active) >= self.max_jobs:
                raise RunError(f"Đang có việc khác chạy (tối đa {self.max_jobs} app song song). Đợi xong hoặc dừng việc đó trước")
            if self.trial and self.trial["run_id"] == run_id:
                self.close()
            about = {
                "id": time.time_ns(), "command": name, "run_id": run_id if name != "new" else None, "started": time.time(),
                "before": {p.name for p in RUNS.glob("2*")} if RUNS.is_dir() else set(),
            }
            work = Background(args, self._log(name), on_done=self.bump)
            self.work, self.about = work, about
            self.entries = [*active, {"work": work, "about": about}][-10:]
            self.bump()
            return {"ok": True, "id": about["id"]}

    def stop(self, run_id=None):
        with self.lock:
            for entry in list(self.entries):
                if not entry["work"].running:
                    continue
                if run_id and entry["about"]["run_id"] != run_id:
                    continue
                entry["work"].stop()
                if entry["about"]["run_id"]:
                    shots.clean(RUNS / entry["about"]["run_id"] / "app")
            self.bump()
        return {"ok": True}

    def try_app(self, run_id):
        """Mở app để dùng thử, đợi tới khi nó trả lời."""
        if not isinstance(run_id, str) or not re.fullmatch(RUN_ID, run_id):
            raise RunError("Mã lần chạy không hợp lệ")
        with self.lock:
            if any(e["work"].running and e["about"]["run_id"] == run_id for e in self.entries):
                raise RunError("Factory đang làm app này, đợi xong rồi mở")
            self.close()
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            self.open = Background([sys.executable, "-m", "factory.cli", "start", run_id, "--port", str(port)], self._log("start"), on_done=self.bump)
            for _ in range(80):
                if not self.open.running:
                    break
                try:
                    socket.create_connection(("127.0.0.1", port), 0.5).close()
                    self.trial = {"run_id": run_id, "url": f"http://127.0.0.1:{port}"}
                    self.bump()
                    return {"ok": True, **self.trial}
                except OSError:
                    time.sleep(0.25)
            reason = " ".join(self.open.lines(3))
            self.close()
            raise RunError(f"Không mở được app. {reason}")

    def close(self):
        with self.lock:
            had = self.open is not None or self.trial is not None
            if self.open:
                self.open.stop()
            self.open = self.trial = None
            if had:
                self.bump()
        return {"ok": True}

    def opened(self):
        with self.lock:
            if self.open and not self.open.running:
                self.open = self.trial = None
            return self.trial

    def active_run_ids(self):
        return {j["run_id"] for j in self.all_jobs() if j["running"] and j["run_id"]}

    def active_run_id(self):
        job = self.job()
        return job["run_id"] if job and job["running"] else None


class Handler(BaseHTTPRequestHandler):
    factory = None
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def _security_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")

    def send(self, status, body, kind="application/json", extra_headers=None):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        binary = kind.startswith(("image", "application/zip"))
        self.send_header("Content-Type", kind + ("" if binary else "; charset=utf-8"))
        self.send_header("Content-Length", str(len(data)))
        self._security_headers()
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def local(self):
        """Chặn trang web khác dùng trình duyệt của người dùng để gọi vào đây."""
        port = self.server.server_address[1]
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (origin is None or origin.removeprefix("http://") in hosts)

    def answer(self, work):
        try:
            self.send(200, work())
        except RunError as error:
            self.send(409, {"error": str(error)})
        except Exception as error:
            self.send(500, {"error": f"Lỗi trong máy chủ: {type(error).__name__}"})

    def _sse(self):
        """Đẩy cập nhật trạng thái thời gian thực (SSE). Tự đóng khi mất kết nối hoặc máy chủ tắt."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Connection", "close")
        self._security_headers()
        self.end_headers()
        self.close_connection = True
        last_payload, seq, last_ping = None, -1, time.monotonic()
        try:
            while not self.factory.closing.is_set():
                payload = json.dumps(self.state(), ensure_ascii=False)
                if payload != last_payload:
                    self.wfile.write(f"event: state\ndata: {payload}\n\n".encode("utf-8"))
                    self.wfile.flush()
                    last_payload = payload
                    last_ping = time.monotonic()
                elif time.monotonic() - last_ping >= 15:
                    self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
                    last_ping = time.monotonic()
                running = bool(self.factory.job() and self.factory.job()["running"])
                seq = self.factory.wait_change(seq, 0.75 if running else 2.5)
        except (OSError, BrokenPipeError, ConnectionError):
            pass

    def do_GET(self):
        if not self.local():
            return self.send(403, {"error": "Chỉ dùng được từ máy này"})
        path = self.path.split("?")[0]
        if path in FILES:
            name, kind = FILES[path]
            return self.send(200, (STATIC / name).read_bytes(), kind)
        shot = re.fullmatch(rf"/shots/({RUN_ID})/([a-z0-9-]+)\.jpg", path)
        if shot:
            file = RUNS / shot[1] / "shots" / f"{shot[2]}.jpg"
            return self.send(200, file.read_bytes(), "image/jpeg") if file.is_file() else self.send(404, {"error": "Không có ảnh"})
        if path == "/api/state":
            return self.answer(self.state)
        if path == "/api/events":
            return self._sse()
        if path == "/api/stats":
            return self.answer(view.dashboard_stats)
        if path == "/api/system":
            return self.answer(lambda: {
                "doctor": system.doctor(),
                "storage": system.storage_summary(RUNS, self.factory.active_run_ids()),
            })
        if path == "/api/system/doctor":
            return self.answer(system.doctor)
        if path == "/api/system/storage":
            return self.answer(lambda: system.storage_summary(RUNS, self.factory.active_run_ids()))
        live = re.fullmatch(rf"/api/live/({RUN_ID})", path)
        if live:
            return self.answer(lambda: {"live": events.read_live(RUNS / live[1])})
        exported = re.fullmatch(rf"/api/export/({RUN_ID})", path)
        if exported:
            try:
                filename, blob = system.export_app_zip(Run.load(RUNS, exported[1]))
            except RunError as error:
                return self.send(409, {"error": str(error)})
            return self.send(200, blob, "application/zip", {"Content-Disposition": f'attachment; filename="{filename}"'})
        again = re.fullmatch(rf"/api/replay/({RUN_ID})", path)
        if again:
            return self.answer(lambda: replay.events(Run.load(RUNS, again[1])))
        run = re.fullmatch(rf"/api/runs/({RUN_ID})", path)
        if run:
            return self.answer(lambda: view.detail(run[1], self.factory.all_jobs(), self.factory.opened()))
        self.send(404, {"error": "Không có trang này"})

    def state(self):
        jobs = self.factory.all_jobs()
        job = self.factory.job()
        return {"runs": view.runs(jobs), "job": job, "jobs": jobs, "trial": self.factory.opened(), "palettes": view.palettes(), "styles": view.styles(), "quota": view.last_quota()}

    def do_POST(self):
        length = self.headers.get("Content-Length", "")
        if not self.local() or self.headers.get("X-Factory") != "1" or not length.isdigit() or int(length) > MAX_BODY:
            if length.isdigit() and int(length) <= MAX_BODY:
                self.rfile.read(int(length))
            self.close_connection = True
            return self.send(403, {"error": "Yêu cầu bị từ chối"})
        try:
            data = json.loads(self.rfile.read(int(length)))
            name, run_id, options = data.get("command"), data.get("run_id"), data.get("options", {})
        except (ValueError, AttributeError):
            return self.send(400, {"error": "Yêu cầu không hợp lệ"})
        works = {
            "/api/preview": lambda: self.preview(name, run_id, options),
            "/api/start": lambda: self.factory.start(name, run_id, options, data.get("confirm")),
            "/api/quick": lambda: self.quick(name, run_id, options),
            "/api/mark": lambda: self.mark(run_id, data.get("name"), data.get("hidden")),
            "/api/quota": lambda: {"time": datetime.now().isoformat(timespec="seconds"), "left": limits.remaining()},
            "/api/stop": lambda: self.factory.stop(run_id),
            "/api/try": lambda: self.factory.try_app(run_id),
            "/api/close": self.factory.close,
            "/api/open-folder": lambda: self.open_folder(run_id),
            "/api/system/preview": lambda: self.system_preview(data.get("action"), data.get("run_ids")),
            "/api/system/clean": lambda: self.system_clean(data.get("run_ids"), data.get("confirm")),
            "/api/system/delete": lambda: self.system_delete(data.get("run_ids"), data.get("confirm")),
        }
        work = works.get(self.path)
        return self.answer(work) if work else self.send(404, {"error": "Không có trang này"})

    def preview(self, name, run_id, options):
        """Bản xem trước của lệnh, có số lần gọi tối đa. Chưa gọi model."""
        if name not in LONG or name in FREE:
            raise RunError("Yêu cầu không hợp lệ")
        args = command(name, run_id, options)
        confirm = seal(name, run_id, options)
        mock = options.get("agent") == "mock" if name == "new" else Run.load(RUNS, run_id).data["agent"] == "mock"
        if mock and name in ("new", "answer", "revise"):
            return {"text": "Chạy thử bằng bài soạn sẵn, không gọi model và không tốn lượt.", "confirm": confirm}
        if options.get("cancel-fix"):
            return {"text": "Bỏ việc sửa đang làm dở và giữ bản cũ. Không gọi model.", "confirm": confirm}
        code, text = quick(args)
        names = view.titles_of(run_id)
        if code:
            raise RunError(plain(text, names) or "Lệnh bị lỗi")
        left = limits.describe(run_id, name, options) if not mock and name in view.BUILDING else ""
        return {"text": plain(summary(text), names), "quota": left, "confirm": confirm}

    def mark(self, run_id, name, hidden):
        if not isinstance(run_id, str) or not re.fullmatch(RUN_ID, run_id):
            raise RunError("Mã lần chạy không hợp lệ")
        out = view.mark(run_id, name, hidden)
        self.factory.bump()
        return out

    def quick(self, name, run_id, options):
        if name not in SHORT:
            raise RunError("Yêu cầu không hợp lệ")
        code, text = quick(command(name, run_id, options))
        if code:
            raise RunError(plain(text, view.titles_of(run_id)) or "Lệnh bị lỗi")
        self.factory.bump()
        return {"text": text}

    def open_folder(self, run_id):
        if not isinstance(run_id, str) or not re.fullmatch(RUN_ID, run_id):
            raise RunError("Mã lần chạy không hợp lệ")
        return system.open_folder(Run.load(RUNS, run_id))

    def system_preview(self, action, run_ids):
        token = seal_system(action, run_ids)
        summary_data = system.storage_summary(RUNS, self.factory.active_run_ids())
        by_id = {r["id"]: r for r in summary_data["runs"]}
        picked = [by_id[i] for i in dict.fromkeys(run_ids) if i in by_id]
        if not picked:
            raise RunError("Không có mục hợp lệ để thao tác")
        if action == "clean":
            for r in picked:
                if not r["cleanable"]:
                    raise RunError(f"App {r['name']} không có bộ nhớ đệm để dọn hoặc đang chạy")
            freed = sum(r["cache_bytes"] for r in picked)
            text = f"Sẽ dọn thư viện cài sẵn và file tạm (node_modules, .expo) của {len(picked)} lần chạy, giải phóng khoảng {_human_bytes(freed)}. App vẫn mở được; mã nguồn, dữ liệu và nhật ký được giữ nguyên."
            return {"text": text, "confirm": token, "bytes": freed, "count": len(picked)}
        for r in picked:
            if not r["deletable"]:
                raise RunError(f"Chỉ xóa vĩnh viễn được bản chạy thử hoặc yêu cầu đã dừng ({r['name']} là app thật)")
        freed = sum(r["total_bytes"] for r in picked)
        names = ", ".join(r["name"] for r in picked[:5]) + ("..." if len(picked) > 5 else "")
        text = f"Sẽ xóa vĩnh viễn {len(picked)} mục ({names}), giải phóng khoảng {_human_bytes(freed)}. Không thể hoàn tác."
        return {"text": text, "confirm": token, "bytes": freed, "count": len(picked)}

    def system_clean(self, run_ids, confirm):
        if confirm != seal_system("clean", run_ids):
            raise RunError("Trạng thái lưu trữ vừa thay đổi sau khi xem trước. Hãy xem lại rồi bấm lại")
        if self.factory.opened() and self.factory.opened()["run_id"] in run_ids:
            self.factory.close()
        res = system.clean_cache(RUNS, run_ids, self.factory.active_run_ids())
        self.factory.bump()
        return {"ok": True, **res, "freed_text": _human_bytes(res["freed_bytes"])}

    def system_delete(self, run_ids, confirm):
        if confirm != seal_system("delete", run_ids):
            raise RunError("Trạng thái lưu trữ vừa thay đổi sau khi xem trước. Hãy xem lại rồi bấm lại")
        if self.factory.opened() and self.factory.opened()["run_id"] in run_ids:
            self.factory.close()
        res = system.delete_runs(RUNS, run_ids, self.factory.active_run_ids())
        self.factory.bump()
        return {"ok": True, **res, "freed_text": _human_bytes(res["freed_bytes"])}


class Server(ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = True

    def shutdown(self):
        if hasattr(self.RequestHandlerClass, "factory") and self.RequestHandlerClass.factory:
            self.RequestHandlerClass.factory.closing.set()
            self.RequestHandlerClass.factory.bump()
        super().shutdown()


def make_server(port):
    return Server(("127.0.0.1", port), type("Bound", (Handler,), {"factory": Factory()}))


def _is_ours(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=3) as reply:
            return b"<title>AI Factory</title>" in reply.read(5000)
    except OSError:
        return False


def serve(port, show=False):
    try:
        server = make_server(port)
    except OSError:
        print(f"Cổng {port} đang được dùng. Trang factory có thể đã mở sẵn tại http://127.0.0.1:{port}, hoặc chọn cổng khác bằng --port")
        if show and _is_ours(port):
            webbrowser.open(f"http://127.0.0.1:{port}")
            return 0
        return 1
    print(f"Trang factory: http://127.0.0.1:{server.server_address[1]}\nBấm Ctrl+C để tắt. Tắt thì việc đang chạy cũng dừng, lần sau chạy tiếp được.", flush=True)
    if show:
        webbrowser.open(f"http://127.0.0.1:{server.server_address[1]}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.RequestHandlerClass.factory.shutdown()
        server.server_close()
