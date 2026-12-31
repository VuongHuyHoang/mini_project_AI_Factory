"""Bài test do agent kiểm thử viết: nơi làm việc không có code của app, và kiểm tra bài test trước khi tin nó."""
import re
import shutil
from pathlib import Path

from factory import checks
from factory.prompt import fill
from factory.spec import contract, criteria
from factory.workspace import SAMPLE, TEMPLATE, remove_tree

PROMPT = "tester_v4"
COPIED = ("api/test/helper.ts", f"api/test/{SAMPLE}.test.ts", "e2e/helper.ts", f"e2e/{SAMPLE}.spec.ts")
IMPORTS = {"api": ("node:test", "node:assert/strict", "./helper.ts"), "ui": ("@playwright/test", "./helper.ts")}
SKIPPED = re.compile(r"\.\s*(?:skip|only|todo|fixme|fail)\b|\b(?:skip|only|todo)\s*:")
TITLE = re.compile(r"""\btest\s*\(\s*["'`]\s*(A\d+(?:\s*,\s*A\d+)*)\s*:""")


def outputs(name):
    return f"api/test/{name}.test.ts", f"e2e/{name}.spec.ts"


def prepare_folder(folder, feature):
    """Chỉ có hợp đồng, hướng dẫn, hàm dùng chung và test mẫu. Đã có thì ghi đè các file này, giữ bài đang viết dở."""
    folder = Path(folder)
    for name in COPIED:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(TEMPLATE / name, folder / name)
    shutil.copyfile(Path(__file__).with_name("prompts") / "HUONG_DAN_TEST.md", folder / "HUONG_DAN_TEST.md")
    (folder / "HOP_DONG.md").write_text(contract(feature), encoding="utf-8", newline="\n")
    return folder


def build_prompt(feature, problem=None):
    api_file, web_file = outputs(feature["name"])
    text = ""
    if problem:
        text = (f"\n\nBạn đã làm một lần, hai file đang nằm trong thư mục. Factory kiểm tra bài test và bước `{problem.name}` "
                f"chưa đạt. Sửa lại hai file đó. Chi tiết:\n\n```\n{problem.log[-4000:]}\n```")
    return fill(PROMPT, name=feature["name"], api_file=api_file, web_file=web_file, problems=text)


def collect(folder, tests, name):
    """Cất bài test ra ngoài app và ngoài nơi agent làm việc."""
    dest = Path(tests) / name
    dest.mkdir(parents=True, exist_ok=True)
    for source, target in zip(outputs(name), checks.TEST_FILES):
        shutil.copyfile(Path(folder) / source, dest / target)


# ── Kiểm tra bài test ───────────────────────────────────────────────────

def _imports(files):
    for kind, (name, text) in files.items():
        found = [(m.start(), f"không được dùng {m[0].strip()}") for r in (checks.BANNED, SKIPPED) for m in r.finditer(text)]
        found += [(m.start(), f"không được import {m[1]}") for m in checks.IMPORT.finditer(text) if m[1] not in IMPORTS[kind]]
        yield from (f"{name}:{text.count(chr(10), 0, start) + 1}: {what}" for start, what in sorted(found))


def _coverage(files, feature):
    kinds = {c["id"]: c["kind"] for c in criteria(feature)}
    for kind, (name, text) in files.items():
        used = {code for m in TITLE.finditer(text) for code in re.findall(r"A\d+", m[1])}
        needed = {code for code, k in kinds.items() if k == kind}
        for code in sorted(needed - used, key=lambda c: int(c[1:])):
            yield f"{name}: chưa có test nào có tên bắt đầu bằng \"{code}:\""
        for code in sorted(used - needed, key=lambda c: int(c[1:])):
            yield f"{name}: {code} " + ("không có trong hợp đồng" if code not in kinds else f"là tiêu chí loại {kinds[code]}, phải nằm ở file kia")


def _red(name, kind, titles, seconds, feature, hint):
    """Bài test vừa chạy khi chưa có chức năng. Tiêu chí nào có mọi test đều đạt thì test đó không chứng minh được gì."""
    failed = {code for title in titles for code in re.findall(r"A\d+", title.split(":")[0])}
    useless = [c["id"] for c in criteria(feature) if c["kind"] == kind and c["id"] not in failed]
    log = f"Khi chưa có chức năng, các tiêu chí sau không có test nào báo lỗi: {', '.join(useless)}. {hint}" if useless else ""
    return checks.Check(name, not useless, seconds, log)


def _red_api(app, name, feature):
    check = checks.acceptance_api(app, name)
    titles = re.findall(r"^ *not ok \d+ - (.*)$", check.log, re.M)
    return _red("test_red", "api", titles, check.seconds, feature, "Test phải làm một việc thành công với chức năng này trước (thêm mục trả 201, hoặc bật trả 200).")


def _red_ui(app, name, feature):
    failed, seconds = checks.failed_ui_tests(app, name)
    if isinstance(failed, checks.Check):
        return failed
    return _red("test_red_ui", "ui", failed, seconds, feature, "Test phải thao tác trên màn hình của chức năng và so sánh kết quả.")


def check_tests(app, folder, feature):
    """Dừng ở bước lỗi đầu tiên. Bước test_env nghĩa là máy có vấn đề, không phải bài test sai. app là app đã cài thư viện và chưa có chức năng này."""
    folder, name, results = Path(folder), feature["name"], []

    def add(step, problems):
        problems = list(problems)
        results.append(checks.Check(step, not problems, 0.0, "\n".join(problems)))
        return not problems

    paths = outputs(name)
    if not add("test_files", (f"Thiếu file {p}" for p in paths if not (folder / p).is_file())):
        return results
    files = {kind: (p, (folder / p).read_text(encoding="utf-8", errors="replace")) for kind, p in zip(("api", "ui"), paths)}
    if not (add("test_imports", _imports(files)) and add("test_coverage", _coverage(files, feature))):
        return results
    staged = folder.with_name(f"{folder.name}-kiem-tra")
    collect(folder, staged, name)
    try:
        with checks.acceptance(app, staged, [name]):
            for check in checks.test_types(app):
                results.append(check)
                if not check.passed:
                    return results
            results.append(_red_api(app, name, feature))
            if results[-1].passed:
                results.append(_red_ui(app, name, feature))
    finally:
        remove_tree(staged)
    return results
