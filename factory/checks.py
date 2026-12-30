"""Build và test một app. Chạy: python -m factory.checks <thư mục app>, thêm --new để tạo app mới từ bộ khung."""
import argparse
import posixpath
import re
import shutil
import socket
import sys
import time
from dataclasses import dataclass, field, replace
from pathlib import Path

from factory import process, workspace

ENV = {"CI": "1", "EXPO_NO_TELEMETRY": "1"}
LOG_TAIL = 4000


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
                    r"""|\bglobalThis\b|\bconstructor\b|\bfetch\s*\(|\bXMLHttpRequest\b|\bWebSocket\b"""
                    r"""|\b(?:local|session)Storage\b""")
PACKAGES = {"react", "react-native", "expo-router"}
SHARED = {"client/src/api", "client/src/session", "client/src/useLoad", "client/src/useLeave", "client/src/ui", "client/src/ui/theme"}


def _import_allowed(path, target, feature):
    if path.startswith("api/src/"):
        return target in ("../feature.ts", "../validate.ts")
    if path.startswith("api/test/"):
        return target in ("node:test", "node:assert/strict", "./helper.ts")
    if path == "client/src/nav.ts":
        return False
    if not target.startswith("."):
        return target in PACKAGES
    resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
    return resolved in SHARED or resolved.startswith(f"client/app/(app)/{feature}/")


def check_imports(app, feature):
    """Code của chức năng chỉ được dùng thư viện và file trong danh sách cho phép."""
    started = time.perf_counter()
    app, problems = Path(app), []
    folder = app / "client/app/(app)" / feature
    files = [app / f"api/src/features/{feature}.ts", app / f"api/test/{feature}.test.ts", app / "client/src/nav.ts",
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
                           "--test-reporter=tap", f"{root}/api/test/all.ts"], "api", 120, writable=".test-data"),
        Step("build_web", [node, f"{root}/client/node_modules/expo/bin/cli", "export", "--platform", "web", "--clear"],
             "client", 300),
        Step("e2e", [node, f"{root}/e2e/node_modules/@playwright/test/cli.js", "test"], "e2e", 300,
             {"E2E_PORT": str(_free_port())}),
    ]


def api_summary_problem(output):
    """Lý do không tin kết quả test API, hoặc None. Mã thoát 0 mà không chạy test nào thì không tính là đạt."""
    totals = dict(re.findall(r"^# (pass|fail) (\d+)$", output, re.M))
    if totals.get("fail") != "0" or int(totals.get("pass", 0)) == 0:
        return "Không có test API nào chạy và đạt"
    return None


def api_log(stdout, stderr):
    """Log test API với các test lỗi nằm ở cuối, vì agent và báo cáo chỉ nhận phần cuối."""
    failures = re.findall(r"^not ok .*?^  \.\.\.$", stdout, re.M | re.S)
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
    is_api = step.name in ("api_tests", "own_tests")
    log = (api_log(done.stdout, done.stderr) if is_api else f"{done.stdout}\n{done.stderr}").strip()
    if done.code is None:
        problem = f"Chạy quá {step.timeout} giây"
    elif done.code:
        problem = f"Thoát với mã {done.code}"
    else:
        problem = api_summary_problem(done.stdout) if is_api else None
    return Check(step.name, problem is None, round(time.perf_counter() - started, 1),
                 log if problem is None else f"{log}\n{problem}")


def check_own_tests(app, feature):
    """Chạy riêng file test của chức năng, để biết nó thật sự có test."""
    step = next(step for step in steps(app) if step.name == "api_tests")
    return _run_step(Path(app).resolve(), replace(step, name="own_tests", args=[*step.args, f"{feature}.test.ts"]))


def run_checks(app, feature=None):
    """Chạy lần lượt, dừng ở bước lỗi đầu tiên. Log đầy đủ nằm trong thư mục <app>-logs cạnh app."""
    app = Path(app).resolve()
    logs = app.with_name(app.name + "-logs")
    logs.mkdir(exist_ok=True)
    results = []

    def add(check):
        (logs / f"{check.name}.log").write_text(check.log, encoding="utf-8")
        results.append(check)
        return check.passed

    if feature and not (add(check_imports(app, feature)) and add(check_own_tests(app, feature))):
        return results
    for step in steps(app):
        if not add(_run_step(app, step)):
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
