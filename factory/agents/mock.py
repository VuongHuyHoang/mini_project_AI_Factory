"""Agent giả, chạy cả luồng mà không cần tài khoản. Luôn trả bài soạn sẵn trong factory/mock/, không phải của model thật."""
import json
import re
import shutil
from pathlib import Path

from factory import workspace
from factory.agents.base import AgentResult
from factory.tester import outputs
from src.runner.base import Reply

ROOT = Path(__file__).parents[1] / "mock"
FOLDER = ROOT / "tasks"
FEATURES = {"tasks": FOLDER, **dict.fromkeys(("posts", "comments", "votes"), ROOT / "gop_y")}


class MockAnalyst:
    """Đóng vai phân tích và kiến trúc. Yêu cầu có chữ "góp ý" thì trả app góp ý có 3 chức năng, còn lại trả app công việc."""
    tool, model = "mock", "mock"

    def generate(self, prompt):
        if "<features>" in prompt:
            return Reply((ROOT / "gop_y/relations.json").read_text(encoding="utf-8"))
        request = prompt.rpartition("<request>")[2]
        return Reply(((ROOT / "gop_y" if "góp ý" in request.lower() else FOLDER) / "spec.json").read_text(encoding="utf-8"))


class MockReviewer:
    """Luôn báo một phát hiện soạn sẵn, để thử được phần chọn phát hiện và sửa."""
    tool, model = "mock", "mock"

    def generate(self, prompt):
        name = re.search(r"# Chức năng `([a-z0-9-]+)`", prompt)[1]
        file, quote = f"api/src/features/{name}.ts", "satisfies Feature"
        lines = (FEATURES[name] / "app" / file).read_text(encoding="utf-8").splitlines()
        return Reply(json.dumps({"findings": [{
            "severity": "low", "kind": "ux", "file": file, "line": next(i for i, x in enumerate(lines, 1) if quote in x), "quote": quote,
            "problem": "Phát hiện soạn sẵn của agent giả: danh sách dài chưa chia trang", "suggestion": "Không cần sửa, chỉ để thử luồng"}]}))


class MockEyes:
    """Đóng vai agent soát giao diện: luôn trả một nhận xét soạn sẵn cho ảnh đầu tiên."""
    tool, model = "mock", "mock"

    def look(self, prompt, images):
        screen, features = re.search(r"^- `([^`]+)`: .* Chức năng: (.+)$", prompt, re.M).groups()
        return Reply(json.dumps({"findings": [{
            "screen": screen, "feature": features.split(", ")[0], "severity": "low",
            "problem": "Nhận xét soạn sẵn của agent giả, không phải do xem ảnh", "suggestion": "Không cần sửa, chỉ để thử luồng"}]}))


class MockAgent:
    """Đóng cả hai vai kiểm thử và lập trình cho các chức năng có bài soạn sẵn."""
    tool, model = "mock", "mock"

    def quota(self):
        return None

    def run(self, prompt, workdir, timeout=600, hidden=()):
        workdir = Path(workdir)
        testing = (workdir / "HUONG_DAN_TEST.md").exists()
        # Hợp đồng của chức năng con nhắc cả tên chức năng cha, nên phải lấy tên ở đúng câu giao việc.
        name = re.search(("quy định của" if testing else "Thêm") + r" chức năng `([a-z0-9-]+)`", prompt)[1]
        if testing:
            tests = FEATURES[name] / "tests" / name
            for source, target in zip(("api.test.ts", "web.spec.ts"), outputs(name)):
                shutil.copyfile((tests if tests.is_dir() else tests.parent) / source, workdir / target)
        else:
            workspace.keep_feature(FEATURES[name] / "app", workdir, name)
        return AgentResult("ok", "Bài soạn sẵn của agent giả")
