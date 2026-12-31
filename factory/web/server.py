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

from factory import process, shots
from factory.report import scrub
from factory.run_report import MOCK_NOTE
from factory.state import RUNS, Run, RunError
from factory.web import limits, view
from factory.web.plain import plain

ROOT = Path(__file__).parents[2]
STATIC = Path(__file__).with_name("static")
FILES = {"/": ("index.html", "text/html"), "/app.css": ("app.css", "text/css"), "/app.js": ("app.js", "text/javascript"),
         "/icon.svg": ("icon.svg", "image/svg+xml")}
MAX_BODY = 100_000
RUN_ID = r"\d{8}-\d{6}(?:-\d+)?"

# Lệnh được phép gọi từ web: các tham số của nó. Tham số chữ luôn viết --tên=giá trị để không bị hiểu thành tùy chọn khác.
LONG = {"new": ("request", "agent"), "revise": ("note",), "approve": (), "resume": ("redo-tests", "cancel-fix"),
        "fix": ("feature", "note", "finding", "ui-finding"), "review": (), "shots": ()}
SHORT = {"accept": (), "color": ("name",), "report": ()}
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
            args.append(value if name == "color" else f"--{key}={value}")
        elif value is not False:
            raise RunError("Yêu cầu không hợp lệ")
    return args + ["--yes"] * (yes and name in LONG and name not in FREE)


def seal(name, run_id, options):
    """Mã của đúng việc đã cho người dùng xem trước. Lệnh, lần chạy hoặc trạng thái của nó đổi thì mã đổi theo."""
    state = Run.load(RUNS, run_id).data if name != "new" else None
    return hashlib.sha256(json.dumps([name, run_id, options, state], sort_keys=True).encode()).hexdigest()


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


class Background:
    """Một chương trình chạy nền, dừng được cùng mọi tiến trình con."""

    def __init__(self, args, log):
        self.log, self.code, self.stopped = log, None, False
        self._ready, self._process = threading.Event(), None
        self._thread = threading.Thread(target=self._run, args=(args,), daemon=True)
        self._thread.start()
        self._ready.wait(10)

    def _run(self, args):
        try:
            # Lệnh của factory cần API key trong biến môi trường, nếu người dùng đặt ở đó thay vì trong .env.
            with process.background(args, log=self.log, cwd=ROOT, env=dict(os.environ) | ENV) as self._process:
                self._ready.set()
                self.code = self._process.wait()
        except OSError:
            self.code = -1
        finally:
            self._ready.set()

    @property
    def running(self):
        return self._thread.is_alive()

    def stop(self):
        self.stopped = True
        if self._process and self.running:
            self._process.kill()  # rời khối with thì các tiến trình con cũng dừng
        self._thread.join(20)

    def lines(self, count=400):
        try:
            return scrub(self.log.read_text(encoding="utf-8", errors="replace")).splitlines()[-count:]
        except OSError:
            return []


class Factory:
    """Việc đang chạy và app đang mở thử. Mỗi thứ tối đa một."""

    def __init__(self):
        self.lock = threading.RLock()
        self.work, self.about, self.open, self.trial = None, {}, None, None

    def _log(self, name):
        folder = RUNS / "web-logs"
        folder.mkdir(parents=True, exist_ok=True)
        return folder / f"{datetime.now():%Y%m%d-%H%M%S-%f}-{name}.log"

    def job(self):
        with self.lock:
            if not self.work:
                return None
            if self.about["run_id"] is None:  # lệnh new: mã lần chạy chỉ có sau khi lệnh tạo thư mục
                fresh = sorted(p.name for p in RUNS.glob("2*") if re.fullmatch(RUN_ID, p.name) and p.name not in self.about["before"])
                self.about["run_id"] = fresh[0] if fresh else None
            work = self.work
            return {"id": self.about["id"], "command": self.about["command"], "run_id": self.about["run_id"], "running": work.running,
                    "code": work.code, "stopped": work.stopped, "started": self.about["started"], "lines": plain("\n".join(work.lines()), view.titles_of(self.about["run_id"])).splitlines()}

    def start(self, name, run_id, options, confirmed=None):
        args = command(name, run_id, options, yes=True)
        if name not in LONG:
            raise RunError("Yêu cầu không hợp lệ")
        if name not in FREE and confirmed != seal(name, run_id, options):
            raise RunError("App đã thay đổi sau khi bạn xem trước. Chưa chạy gì, hãy xem lại rồi bấm lại")
        with self.lock:
            if self.work and self.work.running:
                raise RunError("Đang có việc khác chạy. Đợi xong hoặc dừng việc đó trước")
            if self.trial and self.trial["run_id"] == run_id:
                self.close()  # app đang mở thì factory không thay file được
            self.about = {"id": time.time_ns(), "command": name, "run_id": run_id if name != "new" else None, "started": time.time(),
                          "before": {p.name for p in RUNS.glob("2*")} if RUNS.is_dir() else set()}
            self.work = Background(args, self._log(name))
            return {"ok": True, "id": self.about["id"]}

    def stop(self):
        with self.lock:
            if self.work and self.work.running:
                self.work.stop()
                if self.about["run_id"]:
                    shots.clean(RUNS / self.about["run_id"] / "app")
        return {"ok": True}

    def try_app(self, run_id):
        """Mở app để dùng thử, đợi tới khi nó trả lời."""
        if not isinstance(run_id, str) or not re.fullmatch(RUN_ID, run_id):
            raise RunError("Mã lần chạy không hợp lệ")
        with self.lock:
            if self.work and self.work.running and self.about["run_id"] == run_id:
                raise RunError("Factory đang làm app này, đợi xong rồi mở")
            self.close()
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            self.open = Background([sys.executable, "-m", "factory.cli", "start", run_id, "--port", str(port)], self._log("start"))
            for _ in range(80):
                if not self.open.running:
                    break
                try:
                    socket.create_connection(("127.0.0.1", port), 0.5).close()
                    self.trial = {"run_id": run_id, "url": f"http://127.0.0.1:{port}"}
                    return {"ok": True, **self.trial}
                except OSError:
                    time.sleep(0.25)
            reason = " ".join(self.open.lines(3))
            self.close()
            raise RunError(f"Không mở được app. {reason}")

    def close(self):
        with self.lock:
            if self.open:
                self.open.stop()
            self.open = self.trial = None
        return {"ok": True}

    def opened(self):
        with self.lock:
            if self.open and not self.open.running:
                self.open = self.trial = None
            return self.trial


class Handler(BaseHTTPRequestHandler):
    factory = None
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def send(self, status, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind + ("" if kind.startswith("image") else "; charset=utf-8"))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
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
        except Exception as error:  # trang vẫn phải chạy tiếp, nên chỉ báo tên lỗi
            self.send(500, {"error": f"Lỗi trong máy chủ: {type(error).__name__}"})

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
        run = re.fullmatch(rf"/api/runs/({RUN_ID})", path)
        if run:
            return self.answer(lambda: view.detail(run[1], self.factory.job(), self.factory.opened()))
        self.send(404, {"error": "Không có trang này"})

    def state(self):
        job = self.factory.job()
        return {"runs": view.runs(job), "job": job, "trial": self.factory.opened(), "palettes": view.palettes()}

    def do_POST(self):
        length = self.headers.get("Content-Length", "")
        if not self.local() or self.headers.get("X-Factory") != "1" or not length.isdigit() or int(length) > MAX_BODY:
            if length.isdigit() and int(length) <= MAX_BODY:
                self.rfile.read(int(length))  # chưa đọc hết mà đóng thì Windows có lúc cắt luôn câu trả lời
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
            "/api/stop": self.factory.stop,
            "/api/try": lambda: self.factory.try_app(run_id),
            "/api/close": self.factory.close,
        }
        work = works.get(self.path)
        return self.answer(work) if work else self.send(404, {"error": "Không có trang này"})

    def preview(self, name, run_id, options):
        """Bản xem trước của lệnh, có số lần gọi tối đa. Chưa gọi model."""
        if name not in LONG or name in FREE:
            raise RunError("Yêu cầu không hợp lệ")
        args = command(name, run_id, options)
        confirm = seal(name, run_id, options)  # lấy trước khi đọc bản xem trước, đổi trong lúc đó thì mã không khớp nữa
        mock = options.get("agent") == "mock" if name == "new" else Run.load(RUNS, run_id).data["agent"] == "mock"
        if mock and name in ("new", "revise"):  # với agent giả, hai lệnh này chạy luôn chứ không xem trước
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
        return view.mark(run_id, name, hidden)

    def quick(self, name, run_id, options):
        if name not in SHORT:
            raise RunError("Yêu cầu không hợp lệ")
        code, text = quick(command(name, run_id, options))
        if code:
            raise RunError(plain(text, view.titles_of(run_id)) or "Lệnh bị lỗi")
        return {"text": text}


class Server(ThreadingHTTPServer):
    allow_reuse_address = False  # trên Windows, bật lên thì hai trang cùng chiếm được một cổng
    daemon_threads = True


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
        if show and _is_ours(port):  # bấm đúp lần nữa thì chỉ mở lại trang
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
        factory = server.RequestHandlerClass.factory
        factory.stop()
        factory.close()
        server.server_close()
