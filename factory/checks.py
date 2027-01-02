"""Build và test một app. Chạy: python -m factory.checks <thư mục app>, thêm --new để tạo app mới từ bộ khung."""
import argparse
import json
import posixpath
import re
import shutil
import socket
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path

from factory import process, workspace

ENV = {"CI": "1", "EXPO_NO_TELEMETRY": "1"}
LOG_TAIL = 4000
TEST_FILES = ("api.test.ts", "web.spec.ts")  # tên file trong <run>/tests/<chức năng>/


@dataclass
class Check:
    name: str
    passed: bool
    seconds: float
    log: str


@dataclass
class Step:
    name: str
    args: list
    folder: str
    timeout: int
    env: dict = field(default_factory=dict)
    writable: str = ""  # tạo sẵn thư mục này, vì --permission chỉ cho ghi vào thư mục đã có lúc khởi động


# ── Kiểm tra import ─────────────────────────────────────────────────────
# Lớp giảm rủi ro: bắt cách viết thông thường, không chặn được code cố tình che giấu.

IMPORT = re.compile(r"""(?:\bfrom|\bimport)\s*["']([^"']+)["']""")
BANNED = re.compile(r"""\bimport\s*\(|\bimport\.meta\b|\brequire\s*\(|\beval\b|\bFunction\s*\(|\bprocess\s*[.\[]"""
                    r"""|\bconsole\b|\bglobalThis\b|\bconstructor\b|\bfetch\s*\(|\bXMLHttpRequest\b|\bWebSocket\b"""
                    r"""|\b(?:local|session)Storage\b""")
PACKAGES = {"react", "react-native", "expo-router"}
SHARED = {"client/src/api", "client/src/session", "client/src/useLoad", "client/src/useLeave", "client/src/ui", "client/src/ui/theme", "client/src/parts"}


def _import_allowed(path, target, feature):
    if path.startswith("api/src/"):
        return target in ("../feature.ts", "../validate.ts", "../parent.ts")
    if path.startswith("api/test/"):
        return target in ("node:test", "node:assert/strict", "./helper.ts")
    if not target.startswith("."):
        return target in PACKAGES
    resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
    return resolved in SHARED or resolved.startswith(f"client/app/(app)/{feature}/")


def hide_source(log):
    """Bỏ mã nguồn của test có trong log: dòng `> 13 |   await ...` của Playwright, biểu thức assert.ok của Node."""
    log = re.sub(r"(evaluated to a falsy value:)\n.*?(?=^ *code: |\Z)", r"\1 (đã ẩn)\n", log, flags=re.M | re.S)
    return re.sub(r"^\s*>?\s*\d*\s*\|.*\n?", "", log, flags=re.M)


def check_imports(app, feature):
    """Code của chức năng chỉ được dùng thư viện và file trong danh sách cho phép."""
    started = time.perf_counter()
    app, problems = Path(app), []
    folder = app / "client/app/(app)" / feature
    files = [app / f"api/src/features/{feature}.ts", app / f"api/test/{feature}.test.ts", app / f"client/src/parts/{feature}.tsx",
             *(sorted(folder.rglob("*.ts*")) if folder.is_dir() else [])]
    for file in filter(Path.is_file, files):
        path, text = file.relative_to(app).as_posix(), file.read_text(encoding="utf-8", errors="replace")
        found = [(m.start(), f"không được dùng {m[0].strip()}") for m in BANNED.finditer(text)]
        found += [(m.start(), f"không được import {m[1]}") for m in IMPORT.finditer(text)
                  if not _import_allowed(path, m[1], feature)]
        problems += [f"{path}:{text.count(chr(10), 0, start) + 1}: {what}" for start, what in sorted(found)]
    return Check("imports", not problems, round(time.perf_counter() - started, 1), "\n".join(problems))


# ── Các bước build và test ──────────────────────────────────────────────

def _program(name):
    return shutil.which(name) or name


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def steps(app):
    root = Path(app).resolve().as_posix()
    node, npm = _program("node"), _program("npm")
    # Không chạy script cài đặt của thư viện, nơi mã độc trong npm hay nằm.
    install = [npm, "ci", "--ignore-scripts", "--no-audit", "--no-fund", "--prefer-offline"]
    tsc = [node, f"{root}/client/node_modules/typescript/bin/tsc", "--noEmit", "-p"]
    return [
        Step("install", install, "client", 600),
        Step("install_e2e", install, "e2e", 300),
        Step("types_api", [*tsc, f"{root}/api"], "api", 120),
        Step("types_client", [*tsc, f"{root}/client"], "client", 180),
        Step("api_tests", [node, "--permission", f"--allow-fs-read={root}", f"--allow-fs-write={root}/api/.test-data",
                           # Để mở app ở tiến trình riêng, tiến trình đó không có quyền này.
                           "--allow-child-process", "--disable-warning=PERM0002",
                           "--test-reporter=tap", f"{root}/api/test/all.ts"], "api", 120, writable=".test-data"),
        Step("build_web", [node, f"{root}/client/node_modules/expo/bin/cli", "export", "--platform", "web", "--clear"],
             "client", 300),
        Step("e2e", [node, f"{root}/e2e/node_modules/@playwright/test/cli.js", "test"], "e2e", 300,
             {"E2E_PORT": str(_free_port())}),
    ]


def installed(app):
    """npm ghi file này sau cùng, nên có nó là đã cài xong chứ không bị ngắt giữa chừng."""
    return all((Path(app) / folder / "node_modules/.package-lock.json").is_file() for folder in ("client", "e2e"))


def install(app):
    """Cài thư viện nếu chưa có. Trả về bước lỗi, hoặc None nếu xong."""
    if installed(app):
        return None
    for step in steps(app)[:2]:
        check = _run_step(Path(app).resolve(), step)
        if not check.passed:
            return check
    return None


def api_summary_problem(output):
    """Lý do không tin kết quả test API, hoặc None. Mã thoát 0 mà không chạy test nào thì không tính là đạt."""
    totals = dict(re.findall(r"^# (pass|fail) (\d+)$", output, re.M))
    if totals.get("fail") != "0" or int(totals.get("pass", 0)) == 0:
        return "Không có test API nào chạy và đạt"
    return None


def api_log(stdout, stderr):
    """Log test API với các test lỗi nằm ở cuối, vì agent và báo cáo chỉ nhận phần cuối."""
    failures = [m[0] for m in re.finditer(r"^(?P<lui> *)not ok .*?^(?P=lui)  \.\.\.$", stdout, re.M | re.S)]
    if not failures:
        return f"{stdout}\n{stderr}"
    return "\n".join([stderr, stdout, "Các test lỗi:", *failures])


def _run_step(app, step):
    started = time.perf_counter()
    if step.writable:
        (app / step.folder / step.writable).mkdir(exist_ok=True)
    try:
        done = process.run(step.args, step.timeout, cwd=app / step.folder, env=ENV | step.env)
    except OSError as error:
        return Check(step.name, False, 0.0, f"Không chạy được {step.args[0]}: {error}")
    is_api = "--test-reporter=tap" in step.args
    log = (api_log(done.stdout, done.stderr) if is_api else f"{done.stdout}\n{done.stderr}").strip()
    if done.code is None:
        problem = f"Chạy quá {step.timeout} giây"
    elif done.code:
        problem = f"Thoát với mã {done.code}"
    else:
        problem = api_summary_problem(done.stdout) if is_api else None
    return Check(step.name, problem is None, round(time.perf_counter() - started, 1),
                 log if problem is None else f"{log}\n{problem}")


def _one_api_test(app, name, file):
    step = next(step for step in steps(app) if step.name == "api_tests")
    return _run_step(Path(app).resolve(), replace(step, name=name, args=[*step.args, file]))


def check_own_tests(app, feature):
    """Chạy riêng file test của chức năng, để biết nó thật sự có test."""
    return _one_api_test(app, "own_tests", f"{feature}.test.ts")


# ── Bài test của agent kiểm thử ─────────────────────────────────────────

def _places(feature):
    return f"api/test/dac-ta-{feature}.test.ts", f"e2e/dac-ta-{feature}.spec.ts"


def proof_files(folder):
    """Tên các file test chứng minh đã cất của một chức năng, ví dụ sua-001.api.test.ts."""
    return sorted(path.name for path in Path(folder).glob("sua-*.ts"))


def proof_place(feature, file):
    """Chỗ đặt một file test chứng minh trong app. Tên có dac-ta- như bài test chính nên được chạy và dọn như nhau."""
    number, _, kind = file.partition(".")
    return f"e2e/dac-ta-{feature}-{number}.spec.ts" if kind.startswith("web") else f"api/test/dac-ta-{feature}-{number}.test.ts"


def _pairs(tests, features):
    for feature in features:
        folder = Path(tests) / feature
        yield from ((folder / source, target) for source, target in zip(TEST_FILES, _places(feature)))
        yield from ((folder / file, proof_place(feature, file)) for file in proof_files(folder))


def place_tests(app, tests, features):
    for source, target in _pairs(tests, features):
        shutil.copyfile(source, Path(app) / target)


@contextmanager
def placed(app, pairs):
    """Đặt các file test vào app, xong thì xóa mọi dấu vết để agent lập trình không thấy ở lần sau."""
    app, pairs = Path(app), list(pairs)
    try:
        for source, target in pairs:
            shutil.copyfile(source, app / target)
        yield
    finally:
        for _, target in pairs:
            (app / target).unlink(missing_ok=True)
        shutil.rmtree(app / "e2e/test-results", ignore_errors=True)
        log = app.with_name(f"{app.name}-logs") / "e2e.log"
        if log.is_file():
            log.write_text(hide_source(log.read_text(encoding="utf-8")), encoding="utf-8")


def acceptance(app, tests, features):
    return placed(app, _pairs(tests, features))


def acceptance_api(app, feature):
    """Chạy riêng bài test API trong một tiến trình, để test khác không ảnh hưởng tới nó."""
    return _one_api_test(app, "acceptance_api", f"dac-ta-{feature}.test.ts")


def proof_api(app, place):
    return _one_api_test(app, "proof_red", Path(place).name)


def failed_ui_tests(app, place):
    """Build web rồi chạy bài test giao diện. Trả về (tên các test không đạt, số giây).

    Không chạy được test nào thì trả về Check của lỗi môi trường thay cho danh sách.
    """
    app = Path(app).resolve()
    build, e2e = steps(app)[-2:]
    built = _run_step(app, build)
    if not built.passed:
        return replace(built, name="test_env"), built.seconds
    # Test chờ phần tử không có, nên rút ngắn thời gian chờ.
    run = _run_step(app, replace(e2e, args=[*e2e.args, Path(place).name, "--reporter=json", "--timeout=10000"]))
    seconds = round(built.seconds + run.seconds, 1)
    start = re.search(r"^\{", run.log, re.M)
    try:
        report = json.JSONDecoder().raw_decode(run.log[start.start():])[0]
        tests = list(_specs(report["suites"]))
    except (AttributeError, ValueError, KeyError):
        tests = []
    if not tests:
        return replace(run, name="test_env", passed=False), seconds
    return [spec["title"] for spec in tests if not spec["ok"]], seconds


def _specs(suites):
    for suite in suites:
        yield from suite.get("specs", [])
        yield from _specs(suite.get("suites", []))


def test_types(app):
    """Kiểm tra kiểu dữ liệu của các file test."""
    api = next(step for step in steps(app) if step.name == "types_api")
    for name, folder in (("test_types_api", "api"), ("test_types_web", "e2e")):
        yield _run_step(Path(app).resolve(), replace(api, name=name, folder=folder, args=[*api.args[:-1], str(Path(app).resolve() / folder)]))


test_types.__test__ = False  # không phải test của pytest


def check_files(app, feature):
    app, folder = Path(app), Path(app) / f"client/app/(app)/{feature}"
    part, screen = f"client/src/parts/{feature}.tsx", f"client/app/(app)/{feature}/index.tsx"
    child = workspace.is_part(app, feature)
    required = (f"api/src/features/{feature}.ts", f"api/test/{feature}.test.ts", part if child else screen)
    problems = [f"Thiếu file {name}" for name in required if not (app / name).is_file()]
    if child:
        if (app / part).is_file() and (app / part).read_text(encoding="utf-8", errors="replace").startswith(workspace.STUB):
            problems.append(f"{part} vẫn là file tạm của factory, chưa có nội dung")
        if folder.is_dir():
            problems.append(f"Chức năng này không có màn hình riêng, hãy xóa client/app/(app)/{feature}/")
    else:
        if (app / part).is_file():
            problems.append(f"Chức năng này không gắn vào chức năng nào, hãy xóa {part}")
        code = "".join(f.read_text(encoding="utf-8", errors="replace") for f in sorted(folder.rglob("*.tsx"))) if folder.is_dir() else ""
        if not problems and not re.search(rf"""<Parts\s[^>]*\bof=\{{?["']{re.escape(feature)}["']""", code):
            problems.append(f'Màn hình của một mục đã có phải đặt <Parts of="{feature}" id={{...}} />, import từ client/src/parts')
    return Check("files", not problems, 0.0, "\n".join(problems))


def run_checks(app, feature=None, tests=None, done=(), fresh=False):
    """Chạy lần lượt, dừng ở bước lỗi đầu tiên. Log đầy đủ nằm trong thư mục <app>-logs cạnh app.

    tests là thư mục bài test của agent kiểm thử, chạy cho chức năng đang làm và các chức năng đã xong.
    fresh nghĩa là thư viện vừa cài và chưa có agent nào chạy sau đó, nên không cài lại. Sau mỗi lần agent làm việc thì
    phải cài lại, vì node_modules không nằm trong các file được khôi phục.
    """
    app = Path(app).resolve()
    if tests is None:
        return _run_all(app, feature, [], fresh)
    features = [*done, feature]
    with acceptance(app, tests, features):
        results = _run_all(app, feature, features, fresh)
    for check in results:
        check.log = hide_source(check.log)
    return results


def _run_all(app, feature, tested, fresh):
    logs = app.with_name(app.name + "-logs")
    logs.mkdir(exist_ok=True)
    results = []

    def add(check):
        (logs / f"{check.name}.log").write_text(check.log, encoding="utf-8")
        results.append(check)
        return check.passed

    if feature and not all(add(check(app, feature)) for check in (check_files, check_imports, check_own_tests)):
        return results
    skip = ("install", "install_e2e") if fresh and installed(app) else ()
    for step in steps(app):
        if step.name in skip:
            continue
        if not add(_run_step(app, step)):
            break
        if step.name == "api_tests" and not all(add(replace(acceptance_api(app, x), name=f"acceptance_{x}")) for x in tested):
            break
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build và test một app")
    parser.add_argument("app", type=Path)
    parser.add_argument("--new", action="store_true", help="tạo app mới từ bộ khung trước khi kiểm tra")
    parser.add_argument("--feature", help="kiểm tra thêm import của chức năng này")
    args = parser.parse_args(argv)
    app = args.app.resolve()
    try:
        if args.feature:
            workspace.check_feature_name(args.feature)
        if args.new:
            workspace.create_app(app)
        elif not (app / "api").is_dir():
            raise FileNotFoundError(f"Không phải thư mục app: {app}")
        if args.feature and not (app / f"api/src/features/{args.feature}.ts").is_file():
            raise FileNotFoundError(f"App không có chức năng {args.feature}")
    except (OSError, ValueError) as error:
        print(error)
        return 2

    results = run_checks(app, args.feature)
    for check in results:
        print(f"{'Đạt ' if check.passed else 'Lỗi '} {check.name:<13} {check.seconds:6.1f} giây")
    failed = not all(check.passed for check in results)
    if failed:
        print("\n" + results[-1].log[-LOG_TAIL:])
    print(f"\nLog: {app.with_name(app.name + '-logs')}")
    return int(failed)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
