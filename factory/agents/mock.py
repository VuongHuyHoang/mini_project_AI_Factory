"""Agent giả, chạy cả luồng mà không cần tài khoản. Luôn trả bài soạn sẵn trong factory/mock/, không phải của model thật."""
import json
import shutil
from pathlib import Path

from factory.agents.base import AgentResult
from factory.tester import outputs
from src.runner.base import Reply

FOLDER = Path(__file__).parents[1] / "mock" / "tasks"


class MockAnalyst:
    tool, model = "mock", "mock"

    def generate(self, prompt):
        return Reply((FOLDER / "spec.json").read_text(encoding="utf-8"))


class MockReviewer:
    """Luôn báo một phát hiện soạn sẵn, để thử được phần chọn phát hiện và sửa."""
    tool, model = "mock", "mock"

    def generate(self, prompt):
        file, quote = "api/src/features/tasks.ts", "ORDER BY id DESC`).all(user.id)"
        lines = (FOLDER / "app" / file).read_text(encoding="utf-8").splitlines()
        return Reply(json.dumps({"findings": [{
            "severity": "low", "kind": "ux", "file": file, "line": next(i for i, x in enumerate(lines, 1) if quote in x), "quote": quote,
            "problem": "Phát hiện soạn sẵn của agent giả: danh sách dài chưa chia trang", "suggestion": "Không cần sửa, chỉ để thử luồng"}]}))


class MockAgent:
    """Đóng cả hai vai kiểm thử và lập trình cho chức năng `tasks`."""
    tool, model = "mock", "mock"

    def quota(self):
        return None

    def run(self, prompt, workdir, timeout=600, hidden=()):
        workdir = Path(workdir)
        if (workdir / "HOP_DONG.md").exists():
            for source, target in zip(("api.test.ts", "web.spec.ts"), outputs("tasks")):
                shutil.copyfile(FOLDER / "tests" / source, workdir / target)
        else:
            shutil.copytree(FOLDER / "app", workdir, dirs_exist_ok=True)
        return AgentResult("ok", "Bài soạn sẵn của agent giả")
