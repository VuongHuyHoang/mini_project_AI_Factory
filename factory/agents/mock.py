"""Agent giả, chạy cả luồng mà không cần tài khoản. Luôn trả bài soạn sẵn trong factory/mock/, không phải của model thật."""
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
