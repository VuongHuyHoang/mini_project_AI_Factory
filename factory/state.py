"""Trạng thái của một lần chạy, để dừng rồi chạy tiếp được."""
import hashlib
import json
import msvcrt
import os
import re
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from factory.checks import TEST_FILES
from factory.spec import linked, spec_hash

RUNS = Path.home() / "ai-factory-runs"
STATUS = {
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
    os.replace(draft, path)  # bị ngắt giữa chừng thì file cũ vẫn nguyên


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
            data = json.loads((folder / "state.json").read_text(encoding="utf-8"))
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
        self.data["calls"][kind] += 1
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
        self.data.update(spec_version=self.data["spec_version"] + 1, spec_hash=None, shown_spec=spec)
        self.set("needs_approval")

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
        try:
            return hashlib.sha256(b"\0".join((self.folder / "tests" / name / file).read_bytes() for file in TEST_FILES)).hexdigest()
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
def only_one(folder):
    """Chỉ cho một chương trình gọi model, để không vượt số lần gọi. Windows tự mở khóa khi chương trình dừng."""
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "factory.lock", "a") as file:
        try:
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise RunError("Đang có một chương trình factory khác chạy") from None
        yield
