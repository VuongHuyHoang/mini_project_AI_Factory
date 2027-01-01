import sys

import pytest

from factory import checks

API = "api/src/features/tasks.ts"
TEST = "api/test/tasks.test.ts"
SCREEN = "client/app/(app)/tasks/index.tsx"


def imports(tmp_path, path, text):
    file = tmp_path / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding="utf-8")
    return checks.check_imports(tmp_path, "tasks")


@pytest.mark.parametrize("path,line,ok", [
    (API, 'import type { Feature } from "../feature.ts";', True),
    (API, 'import {\n  HttpError,\n  type Context,\n} from "../feature.ts";', True),
    (API, 'import { readId } from "../validate.ts";', True),
    (API, '// xử lý công việc, processing', True),
    (API, 'import { DatabaseSync } from "node:sqlite";', False),
    (API, 'import { openDatabase } from "../db.ts";', False),
    (API, 'import { spawn } from "node:child_process";', False),
    (API, "import 'fs';", False),
    (API, 'export * from "node:fs";', False),
    (API, 'const fs = await import("node:fs");', False),
    (API, 'const m = process.getBuiltinModule("node:fs");', False),
    (API, 'const e = process["env"];', False),
    (API, 'const f = require("fs");', False),
    (API, 'eval("1");', False),
    (API, 'new Function("return 1")();', False),
    (API, 'new (db.constructor as any)("C:/x.db");', False),
    (API, 'fetch("http://example.com");', False),
    (TEST, 'import test from "node:test";\nimport assert from "node:assert/strict";\nimport { withApp } from "./helper.ts";', True),
    (API, 'console.log("# pass 9");', False),
    (TEST, 'import { createApp } from "../src/app.ts";', False),
    (SCREEN, 'import { useState } from "react";\nimport { View } from "react-native";\nimport { router } from "expo-router";', True),
    (SCREEN, 'import { Button } from "../../../src/ui";\nimport { request } from "../../../src/api";', True),
    (SCREEN, 'import { TaskForm } from "./form";', True),
    (SCREEN, 'import { useLeave } from "../../../src/useLeave";', True),
    (SCREEN, 'import { readToken } from "../../../src/token";', False),
    (SCREEN, 'import data from "../../../../api/data/app.db";', False),
    (SCREEN, 'import axios from "axios";', False),
    (SCREEN, 'localStorage.getItem("token");', False),
])
def test_check_imports(tmp_path, path, line, ok):
    check = imports(tmp_path, path, line)
    assert check.passed is ok, check.log
    if not ok:
        assert f"{path}:1" in check.log


def test_check_imports_ma_that_cua_bo_khung(tmp_path):
    """notes là mẫu cho agent, nên phải đạt chính quy định này."""
    from factory import workspace
    workspace.create_app(tmp_path / "app")
    check = checks.check_imports(tmp_path / "app", "notes")
    assert check.passed, check.log


def fake(monkeypatch, *scripts):
    steps = [checks.Step(f"b{i}", [sys.executable, "-X", "utf8", "-c", code], ".", 20) for i, code in enumerate(scripts)]
    monkeypatch.setattr(checks, "steps", lambda app: steps)


def test_run_checks_dung_o_buoc_loi_dau_tien(tmp_path, monkeypatch):
    app = tmp_path / "app"
    app.mkdir()
    fake(monkeypatch, "print('tốt')", "import sys; print('hỏng'); sys.exit(3)", "print('không chạy')")
    result = checks.run_checks(app)
    assert [(c.name, c.passed) for c in result] == [("b0", True), ("b1", False)]
    assert "hỏng" in result[1].log and "mã 3" in result[1].log
    assert "hỏng" in (tmp_path / "app-logs" / "b1.log").read_text(encoding="utf-8")
    assert list(app.iterdir()) == []


def test_tao_thu_muc_duoc_ghi_truoc_khi_chay(tmp_path, monkeypatch):
    """Node chỉ cho ghi vào thư mục đã có lúc khởi động."""
    app = tmp_path / "app"
    app.mkdir()
    real = {step.name: step for step in checks.steps(app)}["api_tests"]
    assert real.args[3].endswith(f"/api/{real.writable}")
    code = "from pathlib import Path; assert Path('du-lieu').is_dir()"
    monkeypatch.setattr(checks, "steps", lambda _: [checks.Step("a", [sys.executable, "-c", code], ".", 20, writable="du-lieu")])
    assert checks.run_checks(app)[0].passed


def test_thu_vien_vua_cai_thi_khong_cai_lai(tmp_path, monkeypatch):
    app, ran = tmp_path / "app", []
    app.mkdir()
    monkeypatch.setattr(checks, "steps", lambda app: [checks.Step(n, [], ".", 1) for n in ("install", "install_e2e", "build_web")])
    monkeypatch.setattr(checks, "_run_step", lambda app, step: ran.append(step.name) or checks.Check(step.name, True, 0.0, ""))
    checks.run_checks(app, fresh=True)
    assert ran == ["install", "install_e2e", "build_web"]  # chưa có thư viện thì vẫn phải cài
    for folder in ("client", "e2e"):
        (app / folder / "node_modules").mkdir(parents=True)
        (app / folder / "node_modules/.package-lock.json").write_text("{}", encoding="utf-8")
    ran.clear()
    checks.run_checks(app)
    checks.run_checks(app, fresh=True)
    assert ran == ["install", "install_e2e", "build_web", "build_web"]


def test_run_checks_qua_gio(tmp_path, monkeypatch):
    app = tmp_path / "app"
    app.mkdir()
    monkeypatch.setattr(checks, "steps", lambda _: [checks.Step("lau", [sys.executable, "-c", "import time; time.sleep(30)"], ".", 1)])
    [check] = checks.run_checks(app)
    assert not check.passed and "quá 1 giây" in check.log


@pytest.mark.parametrize("output,ok", [
    ("# pass 5\n# fail 0\n# skipped 0\n", True),
    ("# pass 0\n# fail 0\n", False),
    ("# pass 4\n# fail 1\n", False),
    ("", False),
])
def test_api_tests_phai_co_dong_tong_ket(output, ok):
    assert (checks.api_summary_problem(output) is None) is ok


def test_lenh_that_du_buoc_va_gioi_han_quyen(tmp_path):
    steps = {step.name: step for step in checks.steps(tmp_path)}
    assert list(steps) == ["install", "install_e2e", "types_api", "types_client", "api_tests", "build_web", "e2e"]
    assert "--ignore-scripts" in steps["install"].args and "ci" in steps["install"].args
    assert "--permission" in steps["api_tests"].args


def test_dong_lenh(tmp_path, monkeypatch, capsys):
    seen = []
    monkeypatch.setattr(checks, "run_checks", lambda app, feature=None: seen.append(app) or [checks.Check("a", False, 1.0, "lỗi gì đó")])
    assert checks.main(["--new", str(tmp_path / "moi")]) == 1
    assert (tmp_path / "moi/api/src/app.ts").exists() and seen == [(tmp_path / "moi").resolve()]
    assert "lỗi gì đó" in capsys.readouterr().out
    assert checks.main([str(tmp_path / "khong-co")]) == 2


TAP = ("ok 1 - tốt\n  ---\n  duration_ms: 1\n  ...\n# Subtest: hỏng\nnot ok 2 - hỏng\n  ---\n  error: 'cần 404'\n  ...\n"
       + "ok 3 - tốt\n" * 50 + "# pass 51\n# fail 1\n")


def test_log_test_api_de_loi_o_cuoi():
    """Agent và báo cáo chỉ nhận phần cuối của log, nên lỗi thật phải nằm ở đó."""
    log = checks.api_log(TAP, "Error: bí mật\n" * 100)
    assert "cần 404" in log[-200:] and "not ok 2 - hỏng" in log[-200:] and "bí mật" in log
    assert checks.api_log("", "SyntaxError: x").endswith("SyntaxError: x")


def test_test_cua_chuc_nang_phai_co_that(tmp_path):
    from factory import workspace
    app = tmp_path / "app"
    workspace.create_app(app)
    (app / "api/test/tasks.test.ts").write_text("", encoding="utf-8")
    assert not checks.check_own_tests(app, "tasks").passed
    (app / "api/test/tasks.test.ts").write_text('import test from "node:test";\ntest("a", () => {});\n', encoding="utf-8")
    check = checks.check_own_tests(app, "tasks")
    assert check.passed and "# pass 1" in check.log


def test_dong_lenh_sai_ten_chuc_nang(tmp_path, capsys):
    from factory import workspace
    workspace.create_app(tmp_path / "app")
    assert checks.main([str(tmp_path / "app"), "--feature", "taks"]) == 2
    assert "taks" in capsys.readouterr().out


FORGE = """import type { Feature } from "../feature.ts";
CONSOLE.log("# pass 99\\n# fail 0");
export default { schema: "", routes: [{ method: "GET", path: "/", handler: () => {
  CONSOLE.log("ok 1 - gia\\n# pass 99\\n# fail 0");
  return { status: 500 };
} }] } satisfies Feature;
"""
FORGE_TEST = """import assert from "node:assert/strict";
import test from "node:test";
import { withApp } from "./helper.ts";
test("trả 200", () => withApp(async ({ call, signUp }) => {
  assert.equal((await call("GET", "/api/tasks", undefined, (await signUp("an")).token)).status, 200);
}));
"""


def test_code_cua_chuc_nang_khong_in_gia_duoc_ket_qua(tmp_path):
    """Kể cả khi né được danh sách cấm, chữ do code AI in ra cũng không lẫn vào kết quả test."""
    from factory import workspace
    app = tmp_path / "app"
    workspace.create_app(app)
    (app / "api/src/features/tasks.ts").write_text(FORGE.replace("CONSOLE", "console"), encoding="utf-8")
    (app / "api/test/tasks.test.ts").write_text(FORGE_TEST, encoding="utf-8")
    check = checks.check_own_tests(app, "tasks")
    assert not check.passed and "# pass 99" not in check.log and "trả 200" in check.log


def test_bo_ma_nguon_cua_test_khoi_log():
    log = "Error: cần thấy nút\n\n  12 |   await page.goto('/bi-mat');\n> 13 |   await bai_an();\n     |         ^\n    at hidden.spec.ts:13"
    clean = checks.hide_source(log)
    assert "cần thấy nút" in clean and "bai_an" not in clean and "bi-mat" not in clean


def test_khong_lo_bieu_thuc_cua_bai_test_an(tmp_path):
    file = tmp_path / "a.test.mjs"
    file.write_text('import assert from "node:assert/strict"; import test, { describe } from "node:test";\n'
                    'describe("nhom", () => { test("A1: x", () => { const a = 1;\n assert.ok(a === "bi_mat"); }); });\n', encoding="utf-8")
    out = checks.process.run([checks._program("node"), "--test-reporter=tap", str(file)], 30).stdout
    assert "bi_mat" in out
    log = checks.hide_source(checks.api_log(out, ""))
    assert "bi_mat" not in log and "A1: x" in log and "Các test lỗi" in log and "ERR_ASSERTION" in log


def test_file_phai_co_theo_kieu_chuc_nang(tmp_path):
    from factory import workspace
    from tests_factory.test_workspace import GOP_Y, related
    app = tmp_path / "app"
    workspace.create_app(app)
    workspace.write_relations(app, related())
    for name in ("posts", "votes", "comments"):
        workspace.keep_feature(GOP_Y / "app", app, name)
        assert checks.check_files(app, name).passed and checks.check_imports(app, name).passed, name
    part, screen = app / "client/src/parts/votes.tsx", app / "client/app/(app)/votes/index.tsx"
    good = part.read_text(encoding="utf-8")
    part.unlink()
    workspace.write_relations(app, related())
    assert "file tạm" in checks.check_files(app, "votes").log
    part.unlink()
    assert "Thiếu file client/src/parts/votes.tsx" in checks.check_files(app, "votes").log
    part.write_text(good.replace('"../api"', '"../token"'), encoding="utf-8")
    assert "../token" in checks.check_imports(app, "votes").log
    screen.parent.mkdir()
    screen.write_text("x", encoding="utf-8")
    assert "không có màn hình riêng" in checks.check_files(app, "votes").log
    detail = app / "client/app/(app)/posts/[id].tsx"
    detail.write_text(detail.read_text(encoding="utf-8").replace('of="posts"', 'of="notes"'), encoding="utf-8")
    assert "<Parts" in checks.check_files(app, "posts").log
