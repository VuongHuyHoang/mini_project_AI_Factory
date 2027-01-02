"""Trạng thái của một lần chạy, để dừng rồi chạy tiếp được."""
import hashlib
import json
import msvcrt
import os
import re
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from factory.checks import TEST_FILES, proof_files
from factory.spec import linked, spec_hash

RUNS = Path.home() / "ai-factory-runs"
STATUS = {
    "needs_answers": "chờ người dùng trả lời câu hỏi",
    "needs_approval": "chờ duyệt đặc tả", "building": "đang làm", "paused": "tạm dừng", "failed": "chưa đạt",
    "needs_review": "chờ người dùng dùng thử và duyệt", "accepted": "đã duyệt", "stopped": "đã dừng",
}
KEYS = {"run_id", "agent", "status", "reason", "request", "spec_version", "spec_hash", "calls", "features"}


HAND_EDITED = ("Nội dung sửa tay không được dùng vì chưa qua kiểm tra. Muốn đổi thì dùng lệnh revise. "
               "Muốn bỏ phần sửa tay thì xóa spec.json, factory sẽ lấy lại bản đã kiểm tra")


class RunError(Exception):
    """Lỗi để báo cho người dùng."""


class SpecChanged(RunError):
    def __init__(self):
        super().__init__("spec.json khác bản đã duyệt nên không chạy tiếp. " + HAND_EDITED)


def write_json(path, data):
    draft = path.with_name(path.name + ".partial")
    draft.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    _patient(lambda: os.replace(draft, path))  # bị ngắt giữa chừng thì file cũ vẫn nguyên


def _patient(work):
    """Windows từ chối thay hoặc đọc file khi chương trình khác đang mở nó, ví dụ trang web đang đọc. Đợi một lúc rồi thử lại."""
    for _ in range(40):
        try:
            return work()
        except PermissionError:
            time.sleep(0.05)
    return work()


class Run:
    def __init__(self, folder, data):
        self.folder, self.data = Path(folder), data

    @property
    def id(self):
        return self.data["run_id"]

    @classmethod
    def create(cls, root, agent, request):
        """request là nội dung đã che, hoặc None nếu bị chặn."""
        base = f"{datetime.now():%Y%m%d-%H%M%S}"
        for number in range(1, 100):
            folder = Path(root) / (base if number == 1 else f"{base}-{number}")
            try:
                folder.mkdir(parents=True)
                break
            except FileExistsError:
                continue
        run = cls(folder, {
            "run_id": folder.name, "agent": agent, "status": "stopped", "reason": "Bị ngắt khi đang tạo đặc tả",
            "request": request, "spec_version": 0, "spec_hash": None, "calls": {"analyst": 0, "antigravity": 0}, "features": []})
        run.save()
        return run

    @classmethod
    def load(cls, root, run_id):
        folder = Path(root) / run_id
        if not re.fullmatch(r"\d{8}-\d{6}(-\d+)?", run_id) or not folder.is_dir():
            raise RunError(f"Không có lần chạy {run_id!r}")
        try:
            data = json.loads(_patient(lambda: (folder / "state.json").read_text(encoding="utf-8")))
            valid = isinstance(data, dict) and data.keys() >= KEYS and data["run_id"] == run_id
        except (OSError, ValueError):
            valid = False
        if not valid:
            raise RunError(f"{folder / 'state.json'} bị hỏng nên không biết đã làm tới đâu. Không chạy tiếp")
        return cls(folder, data)

    def save(self):
        write_json(self.folder / "state.json", self.data)

    def set(self, status, reason=""):
        self.data.update(status=status, reason=reason)
        self.save()

    def count_call(self, kind):
        """Gọi trước khi gọi model, để bị ngắt giữa chừng vẫn được tính."""
        self.data["calls"][kind] = self.data["calls"].get(kind, 0) + 1
        self.save()

    # ── Đặc tả ──────────────────────────────────────────────────────────

    def spec(self):
        path = self.folder / "spec.json"
        if not path.exists() and self.data.get("shown_spec"):
            write_json(path, self.data["shown_spec"])
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def set_spec(self, spec):
        """spec đã qua parse_spec. Bản sửa tay, nếu có, được cất sang file khác chứ không bị ghi đè."""
        path = self.folder / "spec.json"
        if path.exists() and not self._is_shown(self.spec()):
            os.replace(path, self.folder / "spec.sua-tay.json")
        write_json(path, spec)
        old = self.data.get("shown_spec")
        if old and old | {"color": None, "style": None} != spec | {"color": None, "style": None}:  # để người dùng xem bản mới khác gì
            self.data["previous_spec"] = old
            history = list(self.data.get("spec_history") or [])
            history.append({"version": self.data["spec_version"], "spec": old})
            self.data["spec_history"] = history[-20:]
        self.data.update(spec_version=self.data["spec_version"] + 1, spec_hash=None, shown_spec=spec)
        self.set("needs_approval")

    def set_color(self, name):
        """Đổi màu trong đặc tả đang chờ duyệt. Không động tới chức năng nào nên không cần gọi model."""
        self.check_shown()
        self.set_spec(self.spec() | {"color": name})

    def set_style(self, name):
        """Đổi phong cách hình khối trong đặc tả đang chờ duyệt. Không động tới chức năng nào nên không cần gọi model."""
        self.check_shown()
        self.set_spec(self.spec() | {"style": name})

    def _plan(self, spec):
        """Chức năng đã xong và không đổi đặc tả thì giữ, còn lại làm từ đầu."""
        old = {f["name"]: f for f in self.data["features"]}
        for feature in linked(spec):
            digest = spec_hash(feature)
            kept = old.get(feature["name"], {})
            if kept.get("status") == "done" and kept["hash"] == digest:
                yield kept
            else:
                yield {"name": feature["name"], "hash": digest, "status": "pending", "tests_hash": None,
                       "tester_calls": 0, "coder_calls": 0}

    def todo(self):
        """Tên các chức năng còn phải làm theo đặc tả hiện tại."""
        return [f["name"] for f in self._plan(self.spec()) if f["status"] != "done"]

    def _is_shown(self, spec):
        return spec is not None and spec == self.data.get("shown_spec")

    def check_shown(self):
        """Chỉ duyệt đúng bản đã kiểm tra và in ra. Sửa tay thì chưa qua Guard, Redact và kiểm tra schema."""
        if not self._is_shown(self.spec()):
            raise RunError("spec.json đã bị sửa tay nên không duyệt được. " + HAND_EDITED)

    def approve(self):
        self.check_shown()
        spec = self.spec()
        self.data["features"] = list(self._plan(spec))
        self.data["spec_hash"] = spec_hash(spec)
        self.set("building")

    def tests_hash(self, name):
        """Mã hash của bài test đã cất, None nếu thiếu file."""
        folder = self.folder / "tests" / name
        try:
            return hashlib.sha256(b"\0".join((folder / file).read_bytes() for file in (*TEST_FILES, *proof_files(folder)))).hexdigest()
        except OSError:
            return None

    def tests_changed(self):
        """Tên các chức năng có bài test khác với lúc được chấp nhận."""
        return [f["name"] for f in self.data["features"] if f.get("tests_hash") and self.tests_hash(f["name"]) != f["tests_hash"]]

    def unfinished(self, redo_tests=False):
        """Các chức năng còn phải làm. Viết lại bài test thì gồm cả chức năng đã xong nhưng bài test bị đổi."""
        changed = self.tests_changed() if redo_tests else []
        return [f for f in self.data["features"] if f["status"] != "done" or f["name"] in changed]

    def retry(self, redo_tests=False):
        """Cho các chức năng chưa đạt làm lại từ đầu số lần, sau khi người dùng đồng ý."""
        for feature in self.unfinished(redo_tests):
            feature.update(status="pending", tester_calls=0, coder_calls=0, unchecked=None, repair="")
            if redo_tests:
                feature["tests_hash"] = None
        self.save()

    def approved_spec(self):
        spec = self.spec()
        if spec is None or spec_hash(spec) != self.data["spec_hash"]:
            raise SpecChanged()
        return spec


@contextmanager
def only_one(folder, run_id=""):
    """Chỉ cho một chương trình gọi model, để không vượt số lần gọi. Windows tự mở khóa khi chương trình dừng.

    Byte đầu của file bị khóa, phần sau ghi mã lần chạy để running_id đọc được."""
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "factory.lock", "a+", encoding="ascii") as file:
        file.seek(0)  # luôn khóa byte đầu
        try:
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise RunError("Đang có một chương trình factory khác chạy") from None
        file.truncate(0)
        file.write("*" + run_id)
        file.flush()
        try:
            yield
        finally:
            file.seek(0)  # khi đóng file, Windows mở khóa


def running_id(folder):
    """Mã lần chạy mà một chương trình factory đang làm, None nếu không có. Không lấy khóa, nên không cản chương trình khác."""
    try:
        with open(folder / "factory.lock", "rb", buffering=0) as file:
            try:
                file.read(1)
                return None  # đọc được byte đầu nghĩa là không ai khóa
            except PermissionError:
                file.seek(1)
                return file.read(100).decode("ascii", "replace") or None
    except OSError:
        return None


@contextmanager
def lock_run(run_folder):
    """Khóa riêng một lần chạy (<run>/run.lock), cho phép nhiều app khác nhau chạy song song."""
    run_folder = Path(run_folder)
    run_folder.mkdir(parents=True, exist_ok=True)
    with open(run_folder / "run.lock", "a+", encoding="ascii") as file:
        file.seek(0)
        try:
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise RunError(f"App {run_folder.name} đang được chạy ở cửa sổ khác") from None
        file.truncate(0)
        file.write("*" + run_folder.name)
        file.flush()
        try:
            yield
        finally:
            file.seek(0)


@contextmanager
def lock_slot(runs_root, run_id, max_slots=2):
    """Khóa riêng lần chạy kèm giới hạn tối đa max_slots job đồng thời trên máy."""
    runs_root = Path(runs_root)
    runs_root.mkdir(parents=True, exist_ok=True)
    with lock_run(runs_root / run_id):
        acquired = None
        for idx in range(max(1, max_slots)):
            handle = open(runs_root / f"slot-{idx}.lock", "a+", encoding="ascii")
            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                handle.truncate(0)
                handle.write("*" + run_id)
                handle.flush()
                acquired = handle
                break
            except OSError:
                handle.close()
        if acquired is None:
            raise RunError(f"Đang có {max_slots} app chạy song song (đạt giới hạn tài nguyên). Đợi 1 app xong rồi thử lại")
        try:
            yield
        finally:
            try:
                acquired.seek(0)
                acquired.close()
            except OSError:
                pass


def running_ids(folder):
    """Tập mã các lần chạy đang hoạt động (gồm cả factory.lock cũ lẫn run.lock đa luồng)."""
    folder = Path(folder)
    active = set()
    legacy = running_id(folder)
    if legacy:
        active.add(legacy)
    if folder.is_dir():
        for lock_file in folder.glob("2*/run.lock"):
            try:
                with open(lock_file, "rb", buffering=0) as f:
                    try:
                        f.read(1)
                    except PermissionError:
                        active.add(lock_file.parent.name)
            except OSError:
                continue
    return active
