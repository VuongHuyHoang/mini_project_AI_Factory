"""Chạy app trên máy ảo Android và thử chức năng ghi chú.

Chạy: python -m factory.android <thư mục app>. App phải được cài thư viện trước bằng factory.checks.
Máy ảo tên "factory" do người dùng tạo trong Android Studio. Expo CLI tự cài Expo Go vào máy ảo.

ĐANG HOÃN: ngày 30/12/2026, mở máy ảo làm máy tính tự khởi động lại 2 lần. Lệnh không tự mở máy ảo
nếu không có --open-emulator. Kịch bản ghi chú chưa chạy hết lần nào.
"""
import argparse
import contextlib
import ctypes
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from factory import process
from factory.checks import ENV, Check, _free_port

AVD = "factory"
APP_PORT = 3100         # cổng app trên điện thoại gọi tới, xem client/src/api.ts
BOOT_SECONDS = 240
BUNDLE_SECONDS = 180
SCREEN_FILE = "/data/local/tmp/factory-ui.xml"
EXPO_GO = "host.exp.exponent"
SAMPLE_USER = {"email": "member@example.com", "password": "mat-khau-mau"}  # tài khoản mẫu của bộ khung


class PhoneError(Exception):
    pass


# ── Đọc màn hình và điều khiển ──────────────────────────────────────────

@dataclass
class Node:
    id: str
    text: str
    center: tuple


def parse_screen(output):
    """Các phần tử đang hiện, từ kết quả của `uiautomator dump`. Rỗng nếu chưa đọc được."""
    match = re.search(r"<hierarchy.*</hierarchy>", output, re.S)
    if not match:
        return []
    nodes = []
    for item in ET.fromstring(match[0]).iter("node"):
        left, top, right, bottom = map(int, re.findall(r"-?\d+", item.get("bounds", "")) or [0] * 4)
        if right > left and bottom > top:
            nodes.append(Node(item.get("resource-id", ""), item.get("text", ""), ((left + right) // 2, (top + bottom) // 2)))
    return nodes


def find(nodes, test_id):
    """Phần tử đầu tiên có testID này. Dấu * ở cuối khớp mọi phần sau."""
    if test_id.endswith("*"):
        return next((node for node in nodes if node.id.startswith(test_id[:-1])), None)
    return next((node for node in nodes if node.id == test_id), None)


class Phone:
    def __init__(self, adb, serial):
        self.adb, self.serial = adb, serial
        self.screen_problem = ""

    def command(self, *args, timeout=30):
        done = process.run([self.adb, "-s", self.serial, *args], timeout)
        if done.code != 0:
            raise PhoneError(f"adb {args[0]} lỗi: {(done.stderr or done.stdout or 'quá giờ').strip()[:300]}")
        return done.stdout

    def shell(self, *args, timeout=30):
        return self.command("shell", *args, timeout=timeout)

    def screen(self):
        self.shell("cmd", "statusbar", "collapse")  # khay thông báo có thể tự mở và che app
        # Xóa file cũ trước, để không đọc nhầm màn hình trước khi lần này lỗi (ví dụ màn hình đang chuyển động).
        output = self.shell(f"rm -f {SCREEN_FILE}; uiautomator dump {SCREEN_FILE} 2>&1; cat {SCREEN_FILE}; true")
        nodes = parse_screen(output)
        self.screen_problem = "" if nodes else output.strip()[:300]
        return nodes

    def wait_until(self, check, what, timeout=30):
        deadline = time.monotonic() + timeout
        while True:
            nodes = self.screen()
            if found := check(nodes):
                return found
            if time.monotonic() >= deadline:
                seen = ", ".join(sorted({node.id for node in nodes if node.id and ":" not in node.id})) or "không có"
                texts = " | ".join(node.text for node in nodes if node.text)[:300]
                raise PhoneError(f"Không thấy {what}. testID đang có: {seen}. Chữ trên màn hình: {texts}"
                                 + (f". Lỗi khi đọc màn hình: {self.screen_problem}" if self.screen_problem else ""))
            time.sleep(0.5)

    def wait(self, test_id, timeout=30):
        return self.wait_until(lambda nodes: find(nodes, test_id), test_id, timeout)

    def wait_text(self, text, timeout=30):
        return self.wait_until(lambda nodes: any(node.text == text for node in nodes), f'chữ "{text}"', timeout)

    def tap(self, test_id):
        x, y = self.wait(test_id).center
        self.shell("input", "tap", str(x), str(y))

    def fill(self, test_id, text):
        """Thay nội dung ô nhập. `adb input text` chỉ gõ được chữ không dấu."""
        if not re.fullmatch(r"[A-Za-z0-9@. -]+", text):
            raise ValueError(f"Không gõ được qua adb: {text!r}")
        old = self.wait(test_id).text
        self.tap(test_id)
        time.sleep(0.5)
        if old:
            self.shell("input", "keyevent", "KEYCODE_MOVE_END")
            self.shell("input", "keyevent", *["KEYCODE_DEL"] * (len(old) + 2))
        self.shell("input", "text", text.replace(" ", "%s"))
        self.shell("input", "keyevent", "KEYCODE_ESCAPE")  # đóng bàn phím, không quay lại màn hình trước

    def screenshot(self, path):
        remote = "/data/local/tmp/factory.png"
        self.shell("screencap", "-p", remote)
        self.command("pull", remote, str(path))


def pick_device(output, avd_name):
    """Máy ảo tên "factory" đang sẵn sàng. Không bao giờ chọn điện thoại thật đang cắm vào máy."""
    for serial, state in re.findall(r"^(\S+)\t(\w+)", output, re.M):
        if serial.startswith("emulator-") and state == "device" and avd_name(serial) == AVD:
            return serial
    return None


def list_devices(adb):
    done = process.run([adb, "devices"], 30)
    if done.code != 0:  # đừng mở máy ảo khi chưa biết có cái nào đang chạy
        raise PhoneError(f"adb không trả lời. Hãy tắt máy ảo, chạy lệnh này rồi thử lại: {adb} kill-server")
    return done.stdout


def first_device(device, seconds=10):
    """Máy ảo đang mở, None nếu không có. adb vừa khởi động cần vài giây mới thấy nó."""
    deadline = time.monotonic() + seconds
    while not (serial := device()) and time.monotonic() < deadline:
        time.sleep(1)
    return serial


# ── Mở máy ảo, API và Expo ──────────────────────────────────────────────

def _sdk():
    sdk = Path(os.environ.get("ANDROID_HOME") or Path(os.environ["LOCALAPPDATA"]) / "Android" / "Sdk")
    if not (sdk / "platform-tools" / "adb.exe").is_file():
        raise PhoneError(f"Không thấy Android SDK ở {sdk}")
    return sdk


def _listening(port):
    with socket.socket() as sock:
        sock.settimeout(1)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def _wait_for(check, timeout, problem):
    deadline = time.monotonic() + timeout
    while not (value := check()):
        if time.monotonic() >= deadline:
            raise PhoneError(problem)
        time.sleep(1)
    return value


def check_vanguard():
    """Vanguard và máy ảo Android xung đột đã biết. Ngày 30/12/2026 máy tự khởi động lại khi chạy cả hai."""
    if "RUNNING" in process.run(["sc.exe", "query", "vgk"], 20).stdout:
        raise PhoneError("Riot Vanguard đang chạy, có thể làm sập máy khi mở máy ảo. Hãy tắt Vanguard rồi thử lại.")


def shut_down(phone, emulator):
    """Yêu cầu máy ảo tự tắt, tránh buộc dừng khi trình điều khiển ảo hóa đang dùng."""
    with contextlib.suppress(PhoneError, subprocess.TimeoutExpired):
        phone.command("emu", "kill")
        emulator.wait(40)


@contextlib.contextmanager
def phone_ready(sdk, logs, open_emulator=False):
    """Điện thoại đã khởi động xong. Chỉ tắt máy ảo nếu chính chương trình này mở."""
    adb = str(sdk / "platform-tools" / "adb.exe")

    def avd_name(serial):
        return process.run([adb, "-s", serial, "emu", "avd", "name"], 10).stdout.split("\n")[0].strip()

    def device():
        return pick_device(list_devices(adb), avd_name)

    with contextlib.ExitStack() as stack:
        if not _listening(5037):  # server của adb phải sống suốt lần chạy, nếu không sẽ mất `adb reverse`
            stack.enter_context(process.background([adb, "server", "nodaemon"], log=logs / "adb.log"))
            _wait_for(lambda: _listening(5037), 20, "Không mở được adb")
        serial, emulator = first_device(device), None
        if not serial:
            if not open_emulator:
                raise PhoneError("Không có máy ảo nào đang chạy. Lệnh không tự mở vì từng làm sập máy tính, "
                                 "xem docs/lo_trinh_factory.md")
            check_vanguard()
            args = [str(sdk / "emulator" / "emulator.exe"), "-avd", AVD, "-no-snapshot-save", "-no-boot-anim", "-no-audio"]
            emulator = stack.enter_context(process.background(args, log=logs / "emulator.log"))

            def started():
                if emulator.poll() is not None:
                    raise PhoneError(f"Máy ảo tự thoát, xem {logs / 'emulator.log'}")
                return device()

            serial = _wait_for(started, BOOT_SECONDS, "Máy ảo không khởi động được")
        phone = Phone(adb, serial)
        if emulator:
            stack.callback(shut_down, phone, emulator)
        _wait_for(lambda: process.run([adb, "-s", serial, "shell", "getprop", "sys.boot_completed"], 20).stdout.strip() == "1",
                  BOOT_SECONDS, "Máy ảo không khởi động xong")
        yield phone


@contextlib.contextmanager
def app_running(app, phone, sdk, logs):
    """Mở API với database trống và Expo. Trả về (địa chỉ API, địa chỉ mở app trong Expo Go)."""
    node, api_port, metro_port = shutil.which("node"), _free_port(), _free_port()
    data = logs / "android-data"
    shutil.rmtree(data, ignore_errors=True)
    api = process.background([node, str(app / "api/src/main.ts")], log=logs / "android-api.log",
                             env={"PORT": str(api_port), "DATA_DIR": str(data)})
    expo = process.background(
        [node, "node_modules/expo/bin/cli", "start", "--android", "--go", "--localhost", "--port", str(metro_port)],
        cwd=app / "client", log=logs / "android-expo.log", env=ENV | {"ANDROID_HOME": str(sdk)})
    with api:
        _wait_for(lambda: _listening(api_port), 20, "API không mở được, xem android-api.log")
        phone.command("reverse", f"tcp:{APP_PORT}", f"tcp:{api_port}")
        try:
            with expo:
                yield f"http://127.0.0.1:{api_port}", f"exp://127.0.0.1:{metro_port}"
        finally:
            with contextlib.suppress(PhoneError):
                phone.command("reverse", "--remove", f"tcp:{APP_PORT}")


class LowestMemory(threading.Thread):
    """Ghi lại lượng RAM trống thấp nhất trong lúc chạy, tính bằng MB."""

    class _Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (name, ctypes.c_ulonglong) for name in ("total", "free", "f1", "f2", "f3", "f4", "f5")]

    def __init__(self):
        super().__init__(daemon=True)
        self.done, self.value = threading.Event(), self.read()

    def read(self):
        status = self._Status(length=ctypes.sizeof(self._Status))
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        return status.free // 2**20

    def run(self):
        while not self.done.wait(1):
            self.value = min(self.value, self.read())


# ── Kịch bản ────────────────────────────────────────────────────────────

def _request(base, method, path, body=None, token=None):
    headers = {"content-type": "application/json"} | ({"authorization": f"Bearer {token}"} if token else {})
    data = json.dumps(body).encode() if body is not None else None
    with urllib.request.urlopen(urllib.request.Request(base + path, data, headers, method=method), timeout=15) as reply:
        return json.load(reply)


def notes_scenario(phone, base, url):
    """Các bước thử, dạng (tên, hàm). API gọi trực tiếp ở đây đóng vai người dùng trên web."""
    token = _request(base, "POST", "/api/auth/login", SAMPLE_USER)["token"]

    def titles():
        return [note["title"] for note in _request(base, "GET", "/api/notes", token=token)]

    def expect(actual, expected):
        if actual != expected:
            raise PhoneError(f"Dữ liệu trên server là {actual}, cần {expected}")

    def login():
        phone.wait("login-email", BUNDLE_SECONDS)
        phone.fill("login-email", SAMPLE_USER["email"])
        phone.fill("login-password", SAMPLE_USER["password"])
        phone.tap("login-submit")
        phone.wait("home")

    def create():
        phone.tap("nav-notes")
        phone.wait("notes-empty")
        phone.tap("notes-add")
        phone.fill("notes-title", "Hop nhom")
        phone.tap("notes-save")
        phone.wait("notes-item-*")
        phone.wait_text("Hop nhom")
        expect(titles(), ["Hop nhom"])

    def edit():
        phone.tap("notes-item-*")
        phone.fill("notes-title", "Hop to")
        phone.tap("notes-save")
        phone.wait_text("Hop to")
        expect(titles(), ["Hop to"])

    def delete():
        phone.tap("notes-item-*")
        phone.tap("notes-delete")
        phone.tap("notes-delete-confirm")
        phone.wait("notes-empty")
        expect(titles(), [])

    def from_web():
        title = "Ghi chú từ web, có dấu 🎉"
        _request(base, "POST", "/api/notes", {"title": title}, token)
        phone.tap("back")
        phone.tap("nav-notes")
        phone.wait_text(title)

    def reopen():
        phone.shell("am", "force-stop", EXPO_GO)
        phone.shell("am", "start", "-a", "android.intent.action.VIEW", "-d", url)
        phone.wait("home", 90)

    return [("đăng nhập", login), ("thêm", create), ("sửa", edit), ("xóa", delete),
            ("dữ liệu từ web", from_web), ("mở lại vẫn đăng nhập", reopen)]


def run_steps(steps, phone, logs):
    """Chạy lần lượt, chụp ảnh sau mỗi bước, dừng ở bước lỗi đầu tiên."""
    results = []
    for number, (name, action) in enumerate(steps, 1):
        started, problem = time.perf_counter(), ""
        try:
            action()
        except (PhoneError, OSError) as error:
            problem = str(error)
        results.append(Check(name, not problem, round(time.perf_counter() - started, 1), problem))
        with contextlib.suppress(PhoneError):
            phone.screenshot(logs / f"android-{number}.png")
        if problem:
            break
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description="Thử app trên máy ảo Android")
    parser.add_argument("app", type=Path)
    parser.add_argument("--open-emulator", action="store_true", help="tự mở máy ảo, có thể làm sập máy tính")
    args = parser.parse_args(argv)
    app = args.app.resolve()
    if not (app / "client/node_modules").is_dir():
        print(f"Chưa cài thư viện. Chạy trước: python -m factory.checks {subprocess.list2cmdline([str(app)])}")
        return 2
    logs = app.with_name(app.name + "-logs")
    logs.mkdir(exist_ok=True)

    memory = LowestMemory()
    memory.start()
    started = time.perf_counter()
    try:
        sdk = _sdk()
        with phone_ready(sdk, logs, args.open_emulator) as phone:
            print(f"Máy ảo sẵn sàng sau {time.perf_counter() - started:.0f} giây", flush=True)
            with app_running(app, phone, sdk, logs) as (base, url):
                results = run_steps(notes_scenario(phone, base, url), phone, logs)
    except PhoneError as error:
        print(error)
        return 1
    finally:
        memory.done.set()
    for check in results:
        print(f"{'Đạt ' if check.passed else 'Lỗi '} {check.name:<22} {check.seconds:6.1f} giây")
        if check.log:
            print("     " + check.log)
    print(f"\nRAM trống thấp nhất: {memory.value} MB\nẢnh chụp và log: {logs}")
    return int(not all(check.passed for check in results))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
