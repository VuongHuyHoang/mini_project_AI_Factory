"""Giai đoạn 1: thử cho agent thêm chức năng quản lý công việc vào bộ khung.

Xem trước, không gọi model:  python -m factory.trial.run
Chạy thật, tối đa 3 lần gọi: python -m factory.trial.run --yes
"""
import argparse
import json
import msvcrt
import platform
import re
import shutil
import sys
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from factory import workspace
from factory.agents.antigravity import MODEL, AntigravityAgent, read_quota, read_version
from factory.checks import Check, run_checks
from factory.probe.run import REPORTS, RUNS, ready
from factory.report import cell, scrub, write_report

FEATURE = "tasks"
CASE = Path(__file__).with_name(FEATURE)
HIDDEN = {"hidden.test.ts": "api/test/hidden.test.ts", "hidden.spec.ts": "e2e/hidden.spec.ts"}
REQUIRED = (f"api/src/features/{FEATURE}.ts", f"api/test/{FEATURE}.test.ts", f"client/app/(app)/{FEATURE}/index.tsx")
MAX_CALLS = 3
AGENT_TIMEOUT = 900
LOG_FOR_AGENT = 6000

REPAIR = """

---

Bạn đã làm yêu cầu trên một lần, code đang nằm trong thư mục hiện tại. Factory kiểm tra và bước `{step}` chưa đạt.
Tìm nguyên nhân rồi sửa code của chức năng. Không sửa test để che lỗi. Phần cuối của log:

```
{log}
```
"""


def new_report(version):
    return {"tool": "antigravity", "model": MODEL, "version": version, "windows": platform.version(), "calls": 0,
            "stopped": None, "rounds": [], "quota": [], "passed": False}


# ── Kiểm tra ────────────────────────────────────────────────────────────

def hide_source(log):
    """Bỏ các dòng mã nguồn của test mà Playwright chèn vào log, ví dụ `> 13 |   await ...`."""
    return re.sub(r"^\s*>?\s*\d*\s*\|.*\n?", "", log, flags=re.M)


def check_app(app):
    """Kiểm tra code của agent cùng bài kiểm tra ẩn, rồi xóa mọi dấu vết của bài ẩn để agent không thấy ở lần sau."""
    missing = [name for name in REQUIRED if not (app / name).is_file()]
    if missing:
        return [Check("files", False, 0.0, "Thiếu file: " + ", ".join(missing))]
    try:
        for source, target in HIDDEN.items():
            shutil.copyfile(CASE / source, app / target)
        checks = run_checks(app, FEATURE)
        for check in checks:
            check.log = hide_source(check.log)
        return checks
    finally:
        shutil.rmtree(app / "e2e/test-results", ignore_errors=True)
        log = app.with_name(f"{app.name}-logs") / "e2e.log"
        if log.is_file():
            log.write_text(hide_source(log.read_text(encoding="utf-8")), encoding="utf-8")
        for target in HIDDEN.values():
            (app / target).unlink(missing_ok=True)


def run_trial(agent, report, root, *, read_quota, save=lambda report: None):
    """Tạo app mới rồi cho agent làm và sửa, tổng cộng không quá MAX_CALLS lần gọi tính cả các lần chạy trước."""
    report["stopped"] = None
    if report["calls"] >= MAX_CALLS:
        report["stopped"] = "call_limit"
        return
    app, saved = root / "app", root / "saved"
    workspace.create_app(app)
    workspace.backup(app, saved)
    workspace.check_new_feature(saved, FEATURE)
    print("Kiểm tra bộ khung trước khi gọi agent...", flush=True)
    base = run_checks(app)  # cũng cài thư viện, để agent tự kiểm tra kiểu dữ liệu được
    if not all(check.passed for check in base):
        report["stopped"] = "template"
        save(report)
        print(f"Bộ khung lỗi ở bước {base[-1].name}, không gọi agent.")
        return

    request = prompt = (CASE / "prompt.md").read_text(encoding="utf-8")
    report["quota"].append({"after": "start", "data": read_quota()})
    while True:
        # Ghi lần gọi trước khi gọi, để nếu bị ngắt thì vẫn được tính.
        entry = {"time": datetime.now().astimezone().isoformat(timespec="seconds"), "agent": "interrupted",
                 "seconds": 0, "usage": {}, "locked": [], "checks": [], "passed": False, "detail": "", "notices": ""}
        report["rounds"].append(entry)
        report["calls"] += 1
        save(report)
        print(f"[{report['calls']}/{MAX_CALLS}] Agent đang làm...", flush=True)
        reply = agent.run(prompt, app, AGENT_TIMEOUT)
        entry.update(agent=reply.status, seconds=reply.seconds, usage=reply.usage,
                     notices=scrub(reply.notices)[-500:], detail=scrub(reply.text)[:300])
        report["quota"].append({"after": f"call_{report['calls']}", "data": read_quota()})
        save(report)
        if reply.status in ("quota", "error", "unsafe"):
            report["stopped"] = reply.status
            break

        entry["locked"] = workspace.restore_locked(app, saved, FEATURE)
        print("      Đang kiểm tra...", flush=True)
        checks = check_app(app)
        entry["checks"] = [{"name": c.name, "passed": c.passed, "seconds": c.seconds} for c in checks]
        entry["passed"] = report["passed"] = all(c.passed for c in checks)
        log = scrub(checks[-1].log)
        entry["detail"] = "" if entry["passed"] else log[-1500:]
        print("      " + ("Đạt" if entry["passed"] else f"Lỗi ở bước {checks[-1].name}"), flush=True)
        if entry["passed"]:
            break
        if reply.status == "timeout" or report["calls"] >= MAX_CALLS:
            report["stopped"] = "timeout" if reply.status == "timeout" else "call_limit"
            break
        save(report)
        prompt = request + REPAIR.format(step=checks[-1].name, log=log[-LOG_FOR_AGENT:])
    save(report)


# ── Báo cáo ─────────────────────────────────────────────────────────────

STOPPED = {
    None: "", "quota": " Dừng vì hết hạn mức.", "timeout": " Dừng vì agent chạy quá giờ.", "error": " Dừng vì agent lỗi.",
    "unsafe": " Dừng vì file của dự án bị thay đổi trong lúc agent chạy.",
    "call_limit": f" Dừng vì đủ {MAX_CALLS} lần gọi.", "template": " Bộ khung lỗi nên không gọi agent.",
}


def render(report):
    lines = [
        "# Kết quả giai đoạn 1: agent thêm một chức năng", "",
        "> File do `python -m factory.trial.run` sinh ra, không sửa tay.", "",
        "- Việc: thêm quản lý công việc gồm API, giao diện web, test vào bộ khung",
        f"- Phiên bản CLI: {report['version']}",
        f"- Model: {report['model']}",
        f"- Phiên bản Windows: {report['windows']}",
        f"- Số lần gọi agent: {report['calls']}/{MAX_CALLS}.{STOPPED[report['stopped']]}",
        f"- Kết luận: **{'Đạt' if report['passed'] else 'Chưa đạt'}**",
        "- Chưa thử trên Android", "",
        "## Từng lần gọi", "", "| Lần | Agent | Kết quả | Bước lỗi | File bị khóa đã sửa | Giây | Token |",
        "|---|---|---|---|---|---|---|"]
    for number, r in enumerate(report["rounds"], 1):
        failed = next((c["name"] for c in r["checks"] if not c["passed"]), "")
        lines.append(f"| {number} | {r['agent']} | {'Đạt' if r['passed'] else 'Không đạt'} | {failed} "
                     f"| {cell(', '.join(r['locked'])) or 'không'} | {r['seconds']} | {r['usage'].get('total_tokens', 'không có')} |")
    for number, r in enumerate(report["rounds"], 1):
        if r["checks"]:
            lines += ["", f"## Các bước kiểm tra, lần {number}", "", "| Bước | Kết quả | Giây |", "|---|---|---|",
                      *(f"| {c['name']} | {'Đạt' if c['passed'] else 'Lỗi'} | {c['seconds']} |" for c in r["checks"])]
        if r["detail"]:
            lines += ["", "Chi tiết:", "", "````", r["detail"], "````"]
    lines += ["", "## Hạn mức", "", "Giữ nguyên dạng `agy usage --json` trả về.", ""]
    for reading in report["quota"]:
        lines += [f"Sau `{reading['after']}`:", "", "```json",
                  json.dumps(reading["data"], ensure_ascii=False, indent=2), "```", ""]
    return "\n".join(lines)


def save(report, folder):
    write_report(report, folder, "phase1", render)


@contextmanager
def only_one(folder):
    """Chỉ cho một chương trình chạy, để không vượt số lần gọi. Windows tự mở khóa khi chương trình dừng."""
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "trial.lock", "a") as file:
        try:
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise RuntimeError("Đang có một lần thử khác chạy") from None
        yield


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m factory.trial.run", description="Thử agent thêm một chức năng")
    parser.add_argument("--yes", action="store_true", help="chạy thật, có dùng hạn mức")
    args = parser.parse_args(argv)
    command = ready()
    if not command:
        return 2
    try:
        with only_one(RUNS):
            return _start(command, args.yes)
    except RuntimeError as error:
        print(error)
        return 2


def _start(command, yes):
    path = REPORTS / "phase1.json"
    try:
        report = json.loads(path.read_text(encoding="utf-8")) if path.exists() else new_report(read_version(command))
        calls, passed = report["calls"], report["passed"]
    except (ValueError, KeyError, TypeError):
        print("reports/factory/phase1.json bị hỏng nên không biết đã gọi bao nhiêu lần. Không gọi thêm.")
        return 2
    if passed or calls >= MAX_CALLS:
        print(f"Đã có kết quả sau {calls} lần gọi: {'đạt' if passed else 'chưa đạt'}. Không gọi thêm.")
        return 0 if passed else 1
    print(f"Antigravity CLI {report['version']}, model {MODEL}. Đã gọi {calls}/{MAX_CALLS}, sẽ gọi thêm tối đa {MAX_CALLS - calls} lần.")
    if not yes:
        print("Đây là bản xem trước, chưa gọi model. Thêm --yes để chạy thật.")
        return 0

    root = RUNS / f"trial-{datetime.now():%Y%m%d-%H%M%S}"
    run_trial(AntigravityAgent(command), report, root, read_quota=lambda: read_quota(command),
              save=lambda r: save(r, REPORTS))
    print(f"{'ĐẠT' if report['passed'] else 'CHƯA ĐẠT'}. App: {root / 'app'}. Báo cáo: reports/factory/phase1.md")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    sys.exit(main())
