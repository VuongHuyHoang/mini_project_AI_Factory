import json
import shutil
from pathlib import Path

import pytest

from factory import checks, spec, tester, workspace

MOCK = Path(spec.__file__).with_name("mock") / "tasks"
FEATURE = json.loads((MOCK / "spec.json").read_text(encoding="utf-8"))["features"][0]


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    """App đã cài thư viện. Dùng chung vì cài mất nhiều thời gian."""
    app = tmp_path_factory.mktemp("tester") / "app"
    workspace.create_app(app)
    for step in checks.steps(app)[:2]:
        assert checks._run_step(app, step).passed
    return app


@pytest.fixture
def work(tmp_path):
    folder = tester.prepare_folder(tmp_path / "tests-work", FEATURE)
    for source, target in zip(("api.test.ts", "web.spec.ts"), tester.outputs("tasks")):
        shutil.copy(MOCK / "tests" / source, folder / target)
    return folder


def edit(work, index, old, new):
    path = work / tester.outputs("tasks")[index]
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def failed(app, work):
    results = tester.check_tests(app, work, FEATURE)
    return None if results[-1].passed else (results[-1].name, results[-1].log)


def test_thu_muc_lam_viec_khong_co_code_cua_app(tmp_path):
    folder = tester.prepare_folder(tmp_path / "w", FEATURE)
    files = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
    assert files == {"HOP_DONG.md", "HUONG_DAN_TEST.md", "api/test/helper.ts", "api/test/notes.test.ts",
                     "e2e/helper.ts", "e2e/notes.spec.ts"}
    assert "A1 | api" in (folder / "HOP_DONG.md").read_text(encoding="utf-8")


def test_bai_mau_dat_moi_buoc(app, work):
    results = tester.check_tests(app, work, FEATURE)
    assert [(c.name, c.passed) for c in results] == [
        (n, True) for n in ("test_files", "test_imports", "test_coverage", "test_types_api", "test_types_web", "test_red", "test_red_ui")], results[-1].log
    assert not list(app.rglob("dac-ta-*"))


@pytest.mark.parametrize("index,old,new,step,word", [
    (0, 'test("A5: ', 'test("', "test_coverage", "A5"),
    (0, 'test("A5: ', 'test("A99: ', "test_coverage", "A99"),
    (0, 'test("A5: ', 'test("A13: ', "test_coverage", "A13"),
    (0, 'test("A5: ', 'test.skip("A5: ', "test_imports", "skip"),
    (1, 'test("A15: ', 'test.fixme("A15: ', "test_imports", "fixme"),
    (0, 'from "./helper.ts"', 'from "node:fs"', "test_imports", "node:fs"),
    (1, 'from "./helper.ts"', 'from "../api/src/app.ts"', "test_imports", "app.ts"),
    (0, 'test("A5: ', 'console.log("# pass 9");\ntest("A5: ', "test_imports", "console"),
    (1, 'test("A15: ', 'process.exit(0);\ntest("A15: ', "test_imports", "process"),
])
def test_bat_loi_tinh(work, tmp_path, index, old, new, step, word):
    edit(work, index, old, new)
    name, log = failed(tmp_path / "khong-can-app", work)
    assert name == step and word in log


def test_thieu_file(work, tmp_path):
    (work / tester.outputs("tasks")[1]).unlink()
    assert failed(tmp_path, work)[0] == "test_files"


def test_sai_kieu_du_lieu(app, work):
    edit(work, 0, 'test("A5: ', 'const x: number = "a";\ntest("A5: ')
    assert failed(app, work)[0] == "test_types_api"
    edit(work, 0, 'const x: number = "a";\n', "")
    edit(work, 1, 'test("A15: ', 'const x: number = "a";\ntest("A15: ')
    assert failed(app, work)[0] == "test_types_web"


def test_test_luon_dat_thi_khong_chung_minh_duoc_gi(app, work):
    path = work / tester.outputs("tasks")[0]
    text = path.read_text(encoding="utf-8").replace("A5: ", "A1: ")
    path.write_text(text + '\ntest("A5: luôn đạt", () => assert.ok(true));\n', encoding="utf-8")
    name, log = failed(app, work)
    assert name == "test_red" and "A5" in log and "A1" not in log


def test_kiem_tra_kieu_khong_doc_ban_web_da_build(app):
    """Code đã đóng gói lồng rất sâu, TypeScript đọc vào thì tràn stack và agent không sửa được."""
    bundle = app / "client/dist/_expo/static/js/web/sau.js"
    bundle.parent.mkdir(parents=True, exist_ok=True)
    bundle.write_text("var a=" + "(" * 20_000 + "1" + ")" * 20_000 + ";", encoding="utf-8")
    try:
        result = checks._run_step(app, next(s for s in checks.steps(app) if s.name == "types_client"))
    finally:
        bundle.unlink()
    assert result.passed, result.log[-600:]


def test_ban_web_khong_dong_goi_ca_bo_icon(app):
    result = checks._run_step(app, next(s for s in checks.steps(app) if s.name == "build_web"))
    assert result.passed, result.log[-600:]
    size = sum(p.stat().st_size for p in (app / "client/dist").rglob("*.js"))
    assert size < 2_000_000, f"Bản web nặng {size} byte"


def test_acceptance_don_sach_ke_ca_khi_co_loi(tmp_path):
    app, tests = tmp_path / "app", tmp_path / "tests"
    shutil.copytree(MOCK / "tests", tests / "tasks")
    for folder in ("api/test", "e2e"):
        (app / folder).mkdir(parents=True)
    (tmp_path / "app-logs").mkdir()
    with pytest.raises(ZeroDivisionError):
        with checks.acceptance(app, tests, ["tasks"]):
            assert (app / "api/test/dac-ta-tasks.test.ts").is_file() and (app / "e2e/dac-ta-tasks.spec.ts").is_file()
            (app / "e2e/test-results/a").mkdir(parents=True)
            (app / "e2e/test-results/a/error-context.md").write_text("bai_an", encoding="utf-8")
            (tmp_path / "app-logs/e2e.log").write_text("Error: hỏng\n> 13 |  await bai_an();\n", encoding="utf-8")
            1 / 0
    left = [p for p in [*app.rglob("*"), *(tmp_path / "app-logs").iterdir()] if p.is_file()]
    assert [p.name for p in left] == ["e2e.log"] and left[0].read_text(encoding="utf-8") == "Error: hỏng\n"


def test_cat_bai_test_ra_ngoai_app(work, tmp_path):
    tester.collect(work, tmp_path / "tests", "tasks")
    assert {p.name for p in (tmp_path / "tests/tasks").iterdir()} == {"api.test.ts", "web.spec.ts"}


def test_bai_test_giao_dien_rong_hoac_nam_trong_chu_thich(app, work):
    (work / tester.outputs("tasks")[1]).write_text(
        'import { test } from "@playwright/test";\n// test("A9, A10, A11, A12: để sau")\n'
        'test("A13, A14, A15, A16: x", async () => {});\n', encoding="utf-8")
    name, log = failed(app, work)
    assert name == "test_red_ui" and all(f"A{i}" in log for i in range(9, 17))


# ── Test chứng minh ─────────────────────────────────────────────────────

API_PROOF = """import assert from "node:assert/strict";
import { test } from "node:test";
import { withApp } from "./helper.ts";

test("S1: tiêu đề rỗng trả STATUS", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  assert.equal((await call("POST", "/api/tasks", { title: "" }, token)).status, STATUS);
}));
"""
UI_PROOF = """import { expect, test } from "@playwright/test";
import { signUp } from "./helper.ts";

test("S1: có phần tử TESTID", async ({ page }) => {
  await signUp(page);
  await page.goto("/tasks");
  await expect(page.getByTestId("TESTID")).toBeVisible();
});
"""


@pytest.fixture
def made(app, tmp_path):
    """App có sẵn chức năng tasks, như lúc người dùng yêu cầu sửa. Xong thì gỡ ra, vì các test khác dùng chung app."""
    base = tmp_path / "made"
    shutil.copytree(MOCK / "tests", base / "tests/tasks")
    workspace.keep_feature(MOCK / "app", app, "tasks")
    workspace.write_nav(app, [FEATURE])
    yield base
    workspace.remove_feature(app, "tasks")


def proof_of(app, made, tmp_path, api=None, ui=None):
    folder = tmp_path / "w"
    tester.prepare_proof_folder(folder, FEATURE, made / "tests")
    for text, path in zip((api, ui), tester.proof_outputs("tasks", "sua-001")):
        if text:
            (folder / path).write_text(text, encoding="utf-8")
    results = tester.check_proof(app, folder, FEATURE, "sua-001")
    assert not list(app.rglob("dac-ta-*"))
    return folder, results


def test_chung_minh_bang_api(app, made, tmp_path):
    folder, results = proof_of(app, made, tmp_path, API_PROOF.replace("STATUS", "418"))
    assert [c.name for c in results][-1] == "proof_red" and results[-1].passed, results[-1].log
    assert tester.proof_titles(folder, "tasks", "sua-001") == ["S1: tiêu đề rỗng trả 418"]
    _, results = proof_of(app, made, tmp_path, API_PROOF.replace("STATUS", "400"))  # đã đúng sẵn
    assert not results[-1].passed and "S1" in results[-1].log


def test_chung_minh_bang_giao_dien(app, made, tmp_path):
    _, results = proof_of(app, made, tmp_path, ui=UI_PROOF.replace("TESTID", "tasks-tong"))
    assert results[-1].name == "proof_red" and results[-1].passed, results[-1].log
    _, results = proof_of(app, made, tmp_path, ui=UI_PROOF.replace("TESTID", "tasks-add"))
    assert results[-1].name == "proof_red" and not results[-1].passed


def test_chung_minh_sai_dang(app, made, tmp_path):
    for api, step in ((None, "proof_none"), ("import fs from 'node:fs'", "test_imports"), (API_PROOF.replace("S1: ", ""), "proof_titles"),
                      (API_PROOF.replace("STATUS", '"x" + 1 as number'), "test_types_api")):
        _, results = proof_of(app, made, tmp_path / step, api)
        assert (results[-1].name, results[-1].passed) == (step, False)


def test_describe_van_duoc_nhan(app, work):
    path = work / tester.outputs("tasks")[0]
    text = path.read_text(encoding="utf-8")
    head, body = text.split('\ntest("', 1)
    head = head.replace("import { test }", "import { describe, test }").replace("import test ", "import test, { describe } ")
    path.write_text(f'{head}\ndescribe("tasks", () => {{\ntest("{body}\n}});\n', encoding="utf-8")
    assert "describe }" in head or "{ describe" in head
    results = [c for c in tester.check_tests(app, work, FEATURE) if c.name == "test_red"]
    assert results and results[0].passed, results


def test_thieu_thu_vien_la_loi_moi_truong(tmp_path):
    (tmp_path / "client/node_modules").mkdir(parents=True)
    assert not checks.installed(tmp_path)
