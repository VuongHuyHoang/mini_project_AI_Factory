"""Bài test do agent kiểm thử viết: nơi làm việc không có code của app, và kiểm tra bài test trước khi tin nó."""
import re
import shutil
from pathlib import Path

from factory import checks
from factory.prompt import escape, fill
from factory.spec import contract, criteria
from factory.workspace import SAMPLE, TEMPLATE, remove_tree

PROMPT = "tester_v4"
PROMPT_PREPACK = "tester_v5"
PROOF_PROMPT = "proof_v1"
COPIED = ("api/test/helper.ts", f"api/test/{SAMPLE}.test.ts", "e2e/helper.ts", f"e2e/{SAMPLE}.spec.ts")
IMPORTS = {"api": ("node:test", "node:assert/strict", "./helper.ts"), "ui": ("@playwright/test", "./helper.ts")}
SKIPPED = re.compile(r"\.\s*(?:skip|only|todo|fixme|fail)\b|\b(?:skip|only|todo)\s*:")
PROOF_TITLE = re.compile(r"""\btest\s*\(\s*(["'`])\s*(S\d+\s*:.*?)\1""")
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


def prepack_context(folder):
    """Đóng gói sẵn HOP_DONG.md, HUONG_DAN_TEST.md và các file mẫu vào prompt lượt đầu (gửi qua stdin)."""
    folder = Path(folder)
    sections = []
    for rel in ("HOP_DONG.md", "HUONG_DAN_TEST.md", *COPIED):
        path = folder / rel
        if path.is_file():
            content = escape(path.read_text(encoding="utf-8", errors="replace"))
            sections.append(f"<file path=\"{rel}\">\n{content}\n</file>")
    return "\n\n".join(sections)


def build_prepacked_prompt(feature, folder, problem=None, *, resume=False):
    """Prompt lượt đầu kèm trọn bộ ngữ cảnh; khi resume phiên cũ chỉ gửi phần lỗi ngắn gọn."""
    api_file, web_file = outputs(feature["name"])
    if resume and problem is not None:
        return (f"Factory kiểm tra bài test của chức năng `{feature['name']}` ({api_file}, {web_file}) "
                f"và bước `{problem.name}` chưa đạt. Hãy sửa lại ngay hai file đó. Chi tiết:\n\n```\n{problem.log[-4000:]}\n```")
    text = ""
    if problem:
        text = (f"\n\nBạn đã làm một lần, hai file đang nằm trong thư mục. Factory kiểm tra bài test và bước `{problem.name}` "
                f"chưa đạt. Sửa lại hai file đó. Chi tiết:\n\n```\n{problem.log[-4000:]}\n```")
    return fill(PROMPT_PREPACK, name=feature["name"], api_file=api_file, web_file=web_file,
                context=prepack_context(folder), problems=text)


def collect(folder, tests, name):
    """Cất bài test ra ngoài app và ngoài nơi agent làm việc."""
    dest = Path(tests) / name
    remove_tree(dest)  # bài cũ, và test chứng minh viết theo bài cũ
    dest.mkdir(parents=True)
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
    failed, seconds = checks.failed_ui_tests(app, checks._places(name)[1])
    if isinstance(failed, checks.Check):
        return failed
    return _red("test_red_ui", "ui", failed, seconds, feature, "Test phải thao tác trên màn hình của chức năng và so sánh kết quả.")


def check_tests(app, folder, feature, *, skip_ui_red=False):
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
            if results[-1].passed and not skip_ui_red:
                results.append(_red_ui(app, name, feature))
    finally:
        remove_tree(staged)
    return results


# ── Test chứng minh cho một yêu cầu sửa ─────────────────────────────────
# Viết trước khi sửa: phải hỏng với code hiện tại, và đạt sau khi sửa. Sửa xong thì giữ lại cùng bài test chính.

def proof_outputs(name, proof):
    return f"api/test/{name}-{proof}.test.ts", f"e2e/{name}-{proof}.spec.ts"


def next_proof(tests, name):
    return f"sua-{max((int(file[4:7]) for file in checks.proof_files(Path(tests) / name)), default=0) + 1:03}"


def prepare_proof_folder(folder, feature, tests):
    prepare_folder(folder, feature)
    for source, target in zip(checks.TEST_FILES, outputs(feature["name"])):
        shutil.copyfile(Path(tests) / feature["name"] / source, Path(folder) / target)


def build_proof_prompt(feature, proof, note, problem=None):
    api_file, web_file = proof_outputs(feature["name"], proof)
    text = ""
    if problem:
        text = (f"\n\nBạn đã làm một lần, file đang nằm trong thư mục. Factory kiểm tra và bước `{problem.name}` "
                f"chưa đạt. Sửa lại. Chi tiết:\n\n```\n{problem.log[-4000:]}\n```")
    return fill(PROOF_PROMPT, name=feature["name"], note=escape(note), api_file=api_file, web_file=web_file, problems=text)


def _proof_files(folder, name, proof):
    """(loại, file trong nơi agent làm việc, tên khi cất) của các file agent đã viết."""
    for kind, path, kept in zip(("api", "ui"), proof_outputs(name, proof), checks.TEST_FILES):
        if (Path(folder) / path).is_file():
            yield kind, path, f"{proof}.{kept}"


def proof_titles(folder, name, proof):
    """Tên các test chứng minh, để người dùng và agent lập trình biết chúng kiểm tra gì."""
    return [" ".join(m[2].split())[:300] for _, path, _ in _proof_files(folder, name, proof)
            for m in PROOF_TITLE.finditer((Path(folder) / path).read_text(encoding="utf-8", errors="replace"))]


def check_proof(app, folder, feature, proof):
    """app đang có code hiện tại của chức năng. Dừng ở bước lỗi đầu tiên, bước proof_none nghĩa là agent không viết test nào."""
    folder, name = Path(folder), feature["name"]
    written, results = list(_proof_files(folder, name, proof)), []

    def add(step, problems):
        problems = list(problems)
        results.append(checks.Check(step, not problems, 0.0, "\n".join(problems)))
        return not problems

    if not add("proof_none", [] if written else ["Không có file test nào"]):
        return results
    files = {kind: (path, (folder / path).read_text(encoding="utf-8", errors="replace")) for kind, path, _ in written}
    codes = {kind: {m[2].split(":")[0].strip() for m in PROOF_TITLE.finditer(text)} for kind, (_, text) in files.items()}
    if not (add("test_imports", _imports(files))
            and add("proof_titles", (f"{files[kind][0]}: chưa có test nào có tên bắt đầu bằng \"S1:\"" for kind, found in codes.items() if not found))):
        return results
    places = {kind: checks.proof_place(name, kept) for kind, _, kept in written}
    with checks.placed(app, [(folder / path, places[kind]) for kind, path, _ in written]):
        for check in checks.test_types(app):
            results.append(check)
            if not check.passed:
                return results
        for kind, place in places.items():
            if kind == "api":
                check = checks.proof_api(app, place)
                failed, seconds = re.findall(r"^ *not ok \d+ - (.*)$", check.log, re.M), check.seconds
            else:
                failed, seconds = checks.failed_ui_tests(app, place)
                if isinstance(failed, checks.Check):
                    results.append(failed)
                    return results
            passing = sorted(codes[kind] - {title.split(":")[0].strip() for title in failed})
            results.append(checks.Check("proof_red", not passing, seconds, "" if not passing else
                                        f"Các test sau đạt ngay với code hiện tại nên không chứng minh được lỗi: {', '.join(passing)}"))
            if passing:
                return results
    return results


def collect_proof(folder, tests, name, proof):
    for _, path, kept in _proof_files(folder, name, proof):
        shutil.copyfile(Path(folder) / path, Path(tests) / name / kept)


def drop_proof(tests, name, proof):
    for file in checks.proof_files(Path(tests) / name):
        if file.startswith(f"{proof}."):
            (Path(tests) / name / file).unlink()
