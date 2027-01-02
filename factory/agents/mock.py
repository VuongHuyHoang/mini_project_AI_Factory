"""Agent giả, chạy cả luồng mà không cần tài khoản. Luôn trả bài soạn sẵn trong factory/mock/, không phải của model thật."""
import hashlib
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

QUESTIONS = [
    {"question": "Câu hỏi soạn sẵn của agent giả: ai xem được dữ liệu?", "options": ["Chỉ người tạo", "Mọi người"]},
    {"question": "Câu hỏi soạn sẵn của agent giả: cần lưu thêm thông tin gì?", "options": ["Không cần thêm", "Ghi chú"]},
]
PROOF = """import assert from "node:assert/strict";
import { test } from "node:test";
import { withApp } from "./helper.ts";

test("S1: bài soạn sẵn của agent giả, GET DUONG_DAN trả 200", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  assert.equal((await call("GET", "DUONG_DAN", undefined, token)).status, 200);
}));
"""


class MockAnalyst:
    """Đóng vai phân tích và kiến trúc. Yêu cầu có chữ "góp ý" thì trả app góp ý có 3 chức năng, còn lại trả app công việc."""
    tool, model = "mock", "mock"

    def generate(self, prompt):
        if '{"questions"' in prompt:  # yêu cầu có chữ "hỏi lại" thì hỏi, để thử được bước này
            asked = "hỏi lại" in prompt.rpartition("<request>")[2].lower()
            return Reply(json.dumps({"questions": QUESTIONS if asked else []}, ensure_ascii=False))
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
        asked = re.search(r"<yeu_cau_sua>\n(.*?)\n</yeu_cau_sua>", prompt, re.S)
        # Bản sửa soạn sẵn: thêm một đường dẫn API riêng cho mỗi yêu cầu, test chứng minh gọi đường dẫn đó.
        path = f"/sua-{hashlib.sha256(asked[1].encode()).hexdigest()[:8]}" if asked else ""
        if testing and asked:
            file = re.search(r"`(api/test/[\w-]+-sua-\d+\.test\.ts)`", prompt)[1]
            (workdir / file).write_text(PROOF.replace("DUONG_DAN", f"/api/{name}{path}"), encoding="utf-8", newline="\n")
        elif testing:
            tests = FEATURES[name] / "tests" / name
            for source, target in zip(("api.test.ts", "web.spec.ts"), outputs(name)):
                shutil.copyfile((tests if tests.is_dir() else tests.parent) / source, workdir / target)
        else:
            code = workdir / f"api/src/features/{name}.ts"
            if asked and code.is_file():
                text = code.read_text(encoding="utf-8")
                if path not in text:
                    code.write_text(text.replace("routes: [", f'routes: [\n    {{ method: "GET", path: "{path}", handler: () => ({{ status: 200, data: "xong" }}) }},', 1), encoding="utf-8", newline="\n")
            else:
                workspace.keep_feature(FEATURES[name] / "app", workdir, name)
        return AgentResult("ok", "Bài soạn sẵn của agent giả")
