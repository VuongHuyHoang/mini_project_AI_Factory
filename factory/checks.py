"""Build và test một app. Chạy: python -m factory.checks <thư mục app>, thêm --new để tạo app mới từ bộ khung."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import posixpath
import re
import shutil
import socket
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path

from factory import deps, process, workspace

ENV = {"CI": "1", "EXPO_NO_TELEMETRY": "1"}
LOG_TAIL = 4000
TEST_FILES = ("api.test.ts", "web.spec.ts")  # tên file trong <run>/tests/<chức năng>/
PARALLEL_STEPS = frozenset({"types_api", "types_client", "api_tests", "build_web"})
RED_UI_EXPECT_TIMEOUT = "2500"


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


def _e2e_workers():
    """Số worker Playwright hợp lý theo CPU để chạy nhanh mà không làm nghẽn RAM 16 GB."""
    return min(6, max(3, (os.cpu_count() or 4) // 2))


def dist_hash(app):
    """Mã băm SHA-256 của toàn bộ mã nguồn client ảnh hưởng tới bản build web."""
    app = Path(app)
    digest = hashlib.sha256()
    for name in sorted(workspace._scan(app)):
        if name.startswith("client/") and not name.startswith("client/assets/"):
            digest.update(name.encode("utf-8") + b"\0" + (app / name).read_bytes() + b"\0")
    return digest.hexdigest()


def dist_ready(app):
    """True nếu client/dist đã tồn tại và khớp với mã nguồn client hiện tại."""
    app = Path(app)
    marker = app / "client/.dist-hash"
    if not (app / "client/dist/index.html").is_file() or not marker.is_file():
        return False
    try:
        return marker.read_text(encoding="utf-8").strip() == dist_hash(app)
    except OSError:
        return False


def save_dist_hash(app):
    app = Path(app)
    if (app / "client/dist/index.html").is_file():
        (app / "client/.dist-hash").write_text(dist_hash(app) + "\n", encoding="utf-8")


def steps(app):
    root = Path(app).resolve().as_posix()
    node, npm = _program("node"), _program("npm")
    # Không chạy script cài đặt của thư viện, nơi mã độc trong npm hay nằm.
    install_cmd = [npm, "ci", "--ignore-scripts", "--no-audit", "--no-fund", "--prefer-offline"]
    tsc = [node, f"{root}/client/node_modules/typescript/bin/tsc", "--noEmit", "-p"]
    return [
        Step("install", install_cmd, "client", 600),
        Step("install_e2e", install_cmd, "e2e", 300),
        Step("types_api", [*tsc, f"{root}/api"], "api", 120),
        Step("types_client", [*tsc, f"{root}/client"], "client", 180),
        Step("api_tests", [node, "--permission", f"--allow-fs-read={root}", f"--allow-fs-write={root}/api/.test-data",
                           # Để mở app ở tiến trình riêng, tiến trình đó không có quyền này.
                           "--allow-child-process", "--disable-warning=PERM0002",
                           "--test-reporter=tap", f"{root}/api/test/all.ts"], "api", 120, writable=".test-data"),
        Step("build_web", [node, f"{root}/client/node_modules/expo/bin/cli", "export", "--platform", "web"],
             "client", 300),
        Step("e2e", [node, f"{root}/e2e/node_modules/@playwright/test/cli.js", "test"], "e2e", 300,
             {"E2E_PORT": str(_free_port()), "E2E_WORKERS": str(_e2e_workers())}),
    ]


def installed(app):
    """npm ghi file này sau cùng, nên có nó là đã cài xong chứ không bị ngắt giữa chừng."""
    return all((Path(app) / folder / "node_modules/.package-lock.json").is_file() for folder in ("client", "e2e"))


def _install_direct(target):
    target = Path(target).resolve()
    for step in steps(target)[:2]:
        check = _run_step(target, step)
        if not check.passed:
            return check
    return None


def install(app):
    """Gắn thư viện dùng chung hoặc cài mới nếu chưa có. Trả về bước lỗi, hoặc None nếu xong."""
    app = Path(app).resolve()
    if deps.deps_intact(app) or installed(app):
        return None
    if deps.lock_hash(app):
        try:
            return deps.link_deps(app, _install_direct)
        except OSError:
            pass
    return _install_direct(app)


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


def _run_build_web(app, step):
    """Build web tận dụng cache Metro. Chỉ xóa cache (--clear) và thử lại 1 lần nếu build lỗi."""
    check = _run_step(app, step)
    if not check.passed and "--clear" not in step.args and "export" in step.args:
        retry = _run_step(app, replace(step, args=[*step.args, "--clear"]))
        check = Check(step.name, retry.passed, round(check.seconds + retry.seconds, 1), retry.log)
    if check.passed:
        save_dist_hash(app)
    return check


def failed_ui_tests(app, place):
    """Build web (tái sử dụng dist nếu mã nguồn client chưa đổi) rồi chạy bài test giao diện.

    Trả về (tên các test không đạt, số giây). Không chạy được test nào thì trả về Check của lỗi môi trường.
    """
    app = Path(app).resolve()
    build, e2e = steps(app)[-2:]
    build_seconds = 0.0
    if not dist_ready(app):
        built = _run_build_web(app, build)
        build_seconds = built.seconds
        if not built.passed:
            return replace(built, name="test_env"), build_seconds
    # Test Red-TDD chờ phần tử không có, nên rút ngắn thời gian expect xuống 2,5 giây.
    run = _run_step(app, replace(
        e2e,
        args=[*e2e.args, Path(place).name, "--reporter=json", "--timeout=10000"],
        env=e2e.env | {"E2E_EXPECT_TIMEOUT": RED_UI_EXPECT_TIMEOUT},
    ))
    seconds = round(build_seconds + run.seconds, 1)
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

    all_steps = list(steps(app))
    # Dùng shared junction nếu app có lockfile thật và chưa cài, hoặc bỏ qua cài khi junction còn nguyên.
    has_real_install = (len(all_steps) >= 2 and all_steps[0].name == "install" and all_steps[1].name == "install_e2e"
                        and "ci" in all_steps[0].args)
    skip = set()
    if deps.deps_intact(app):
        skip = {"install", "install_e2e"}
    elif fresh and installed(app):
        skip = {"install", "install_e2e"}
    elif has_real_install and deps.lock_hash(app):
        try:
            failed = deps.link_deps(app, _install_direct)
        except OSError:
            failed = None
        else:
            if failed is not None:
                add(failed)
                return results
            skip = {"install", "install_e2e"}

    pending = [s for s in all_steps if s.name not in skip]
    i = 0
    while i < len(pending):
        # Gom các bước độc lập (types_api, types_client, api_tests + acceptance_*, build_web) để chạy song song.
        batch = []
        while i < len(pending) and pending[i].name in PARALLEL_STEPS:
            batch.append(pending[i])
            i += 1
        if len(batch) > 1 or (len(batch) == 1 and batch[0].name == "api_tests" and tested):
            tasks = []
            for step in batch:
                if step.name == "build_web":
                    tasks.append((step.name, lambda s=step: _run_build_web(app, s)))
                else:
                    tasks.append((step.name, lambda s=step: _run_step(app, s)))
                if step.name == "api_tests":
                    for name in tested:
                        tasks.append((f"acceptance_{name}", lambda n=name: replace(acceptance_api(app, n), name=f"acceptance_{n}")))
            with ThreadPoolExecutor(max_workers=min(6, len(tasks))) as pool:
                futures = [pool.submit(fn) for _, fn in tasks]
                checks_done = [fut.result() for fut in futures]
            for check in checks_done:
                if not add(check):
                    return results
            continue
        if batch:
            step = batch[0]
            runner = _run_build_web if step.name == "build_web" else _run_step
            if not add(runner(app, step)):
                return results
            continue
        step = pending[i]
        i += 1
        if not add(_run_step(app, step)):
            return results
        if step.name == "api_tests" and not all(add(replace(acceptance_api(app, x), name=f"acceptance_{x}")) for x in tested):
            return results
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
