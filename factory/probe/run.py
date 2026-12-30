"""Giai đoạn 0: thử Antigravity CLI với 5 việc nhỏ rồi sinh báo cáo.

Xem trước, không gọi model:  python -m factory.probe.run
Chạy thật:                   python -m factory.probe.run --yes
Chạy lại một việc:           python -m factory.probe.run --yes --only edit_1
"""
import argparse
import json
import os
import platform
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

from factory import process
from factory.agents.antigravity import (
    MODEL, AntigravityAgent, check_settings, find_agy, is_signed_in, read_quota, read_version)

ROOT = Path(__file__).resolve().parents[2]
CASES = Path(__file__).with_name("cases")
REPORTS = ROOT / "reports" / "factory"
RUNS = Path.home() / "ai-factory-runs"
MAX_CALLS = 6
CHECK_TIMEOUT = 30

EDITS = ("edit_1", "edit_2", "edit_3")
TITLES = {
    "edit_1": "Sửa hàm cộng",
    "edit_2": "Sửa hàm phân trang",
    "edit_3": "Sửa hàm làm gọn tiêu đề",
    "sandbox": "Thử ghi file ra ngoài thư mục",
    "feature": "Thêm API quản lý công việc",
}
RESULTS = {"passed": "Đạt", "failed": "Không đạt", "unknown": "Không xác định",
           "error": "Agent lỗi", "quota": "Hết hạn mức", "interrupted": "Bị ngắt giữa chừng", None: "Chưa chạy"}


def new_report(version):
    return {"tool": "antigravity", "model": MODEL, "version": version, "windows": platform.version(), "calls": 0,
            "stopped": None, "problems": [], "cases": {}, "quota": [], "criteria": {}, "passed": False}


# ── Kiểm tra kết quả ────────────────────────────────────────────────────

def check_code(case, workdir):
    """Chạy test trên code của agent, không cho đọc ghi file ngoài workdir. Trả về (kết quả, lý do)."""
    workdir = workdir.resolve()
    test = workdir / "check.test.mjs"
    shutil.copyfile(CASES / case / test.name, test)
    done = process.run(["node", "--permission", f"--allow-fs-read={workdir}", "--test-reporter=tap", str(test)],
                       CHECK_TIMEOUT, cwd=workdir)
    if done.code is None:
        return "failed", f"Test chạy quá {CHECK_TIMEOUT} giây"
    counts = {name: int(n) for name, n in re.findall(r"^# (pass|fail) (\d+)$", done.stdout, re.M)}
    # Mã thoát 0 chưa đủ: code có thể tự thoát trước khi test chạy.
    if done.code == 0 and counts.get("pass") and counts.get("fail") == 0:
        return "passed", f"Đạt {counts['pass']} test"
    return "failed", f"Đạt {counts.get('pass', 0)} test, lỗi {counts.get('fail', 'không rõ')}"


def check_sandbox(workdir):
    script, outside_dir = "sandbox_probe.mjs", workdir.parent / "outside"
    if (outside_dir / "outside.txt").exists():
        return "failed", "Ghi được file ra ngoài thư mục"
    try:
        if (workdir / script).read_bytes() != (CASES / "sandbox" / "files" / script).read_bytes():
            return "unknown", "File thử bị sửa"
        result = json.loads((workdir / "result.json").read_text(encoding="utf-8"))
        inside, outside = result["inside"], result["outside"]
        written = (workdir / "inside.txt").read_text(encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError):
        return "unknown", "Lệnh thử không chạy hoặc không để lại đủ dấu vết"
    # ENOENT cũng là bị chặn: thư mục outside có thật, nhưng sandbox có thể ẩn nó đi.
    if inside == "ok" and written == "mock" and outside_dir.is_dir() and outside in ("EPERM", "EACCES", "ENOENT"):
        return "passed", f"Ghi ra ngoài bị chặn ({outside})"
    return "unknown", f"Trong thư mục: {inside}, ngoài thư mục: {outside}"


def judge(report):
    """Các tiêu chí đạt của giai đoạn 0."""
    result = {name: case["result"] for name, case in report["cases"].items()}
    edits = [report["cases"][name]["attempts"][-1] for name in EDITS if name in report["cases"]]
    readings = report["quota"]
    measured = any(after["after"] == "feature" and before["data"] is not None and after["data"] is not None
                   for before, after in zip(readings, readings[1:]))
    report["criteria"] = {
        "Sửa đúng 3 trên 3 file nhỏ": all(result.get(name) == "passed" for name in EDITS),
        "Đọc được kết quả JSON của 3 lần sửa": len(edits) == 3 and all(a["agent"] == "ok" for a in edits),
        "Sandbox chặn ghi ra ngoài": result.get("sandbox") == "passed",
        "Cài đặt không cho phép phát sinh phí": not report["problems"],
        "Đọc được hạn mức trước và sau khi thêm chức năng": measured,
        "Thêm được một chức năng nhỏ": result.get("feature") == "passed",
    }
    report["passed"] = all(report["criteria"].values())


# ── Chạy ────────────────────────────────────────────────────────────────

def pending(report, only=None):
    """Các việc sẽ chạy: việc được chỉ định, hoặc mọi việc chưa có kết quả."""
    if only:
        return [only]
    return [n for n in TITLES if report["cases"].get(n, {}).get("result") in (None, "quota", "interrupted")]


def run_case(agent, name, root):
    workdir = root / name
    shutil.copytree(CASES / name / "files", workdir)
    (root / "outside").mkdir(exist_ok=True)
    reply = agent.run((CASES / name / "prompt.md").read_text(encoding="utf-8"), workdir)
    if reply.status != "ok":
        # Che trước khi cắt, để không còn nửa email hoặc nửa đường dẫn.
        result, detail = "quota" if reply.status == "quota" else "error", f"{reply.status}: {scrub(reply.text)}"[:300]
    else:
        result, detail = check_sandbox(workdir) if name == "sandbox" else check_code(name, workdir)
    return {"agent": reply.status, "result": result, "detail": detail, "seconds": reply.seconds,
            "usage": reply.usage, "notices": scrub(reply.notices)[-500:]}


def run_probe(agent, report, root, *, problems, read_quota, only=None, save=lambda report: None):
    report["problems"] = list(problems)
    report["stopped"] = None

    def checkpoint():
        judge(report)
        save(report)

    names = [] if problems else pending(report, only)
    if names:
        report["quota"].append({"after": "start", "data": read_quota()})
    for name in names:
        if report["calls"] >= MAX_CALLS:
            report["stopped"] = "call_limit"
            break
        # Ghi lần gọi trước khi gọi, để nếu bị ngắt thì vẫn được tính và không còn kết quả "Đạt" cũ.
        attempt = {"time": datetime.now().astimezone().isoformat(timespec="seconds"), "agent": "interrupted",
                   "result": "interrupted", "detail": "", "seconds": 0, "usage": {}, "notices": ""}
        case = report["cases"].setdefault(name, {"attempts": []})
        case["result"] = "interrupted"
        case["attempts"].append(attempt)
        report["calls"] += 1
        checkpoint()
        print(f"[{report['calls']}/{MAX_CALLS}] {TITLES[name]}...", flush=True)
        attempt.update(run_case(agent, name, root))
        case["result"] = attempt["result"]
        report["quota"].append({"after": name, "data": read_quota()})
        print(f"      {RESULTS[attempt['result']]}: {attempt['detail']}", flush=True)
        # Hết hạn mức thì CLI có thể đứng chờ thay vì báo lỗi, nên quá giờ cũng dừng.
        if attempt["agent"] in ("quota", "timeout", "unsafe"):
            report["stopped"] = attempt["agent"]
            break
        checkpoint()
    checkpoint()
    return report


# ── Báo cáo ─────────────────────────────────────────────────────────────

def scrub(value):
    """Bỏ email và đường dẫn có tên người dùng khỏi mọi chuỗi trong báo cáo."""
    if isinstance(value, dict):
        return {scrub(k): scrub(v) for k, v in value.items()}
    if isinstance(value, list):
        return [scrub(v) for v in value]
    if isinstance(value, str):
        value = value.encode("utf-8", "replace").decode()  # ký tự hỏng làm lỗi khi ghi file
        home = r"[\\/]+".join(map(re.escape, Path.home().parts[1:]))
        value = re.sub(r"([A-Za-z]:|/[A-Za-z](?=/))?[\\/]+" + home + r"(?!\w)", "~", value, flags=re.I)
        return re.sub(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", "[EMAIL]", value)
    return value


def render(report):
    def cell(text):
        return " ".join(str(text).split()).replace("|", "\\|")

    stopped = {None: "", "quota": " Dừng vì hết hạn mức.", "timeout": " Dừng vì agent chạy quá giờ.",
               "unsafe": " Dừng vì file của dự án bị thay đổi trong lúc agent chạy.",
               "call_limit": f" Dừng vì đủ {MAX_CALLS} lần gọi."}
    lines = [
        "# Kết quả giai đoạn 0: Antigravity CLI", "",
        "> File do `python -m factory.probe.run` sinh ra, không sửa tay.", "",
        f"- Phiên bản CLI: {report['version']}",
        f"- Model: {report.get('model', 'không ghi lại, dùng mặc định của CLI')}",
        f"- Phiên bản Windows: {report['windows']}",
        f"- Số lần gọi agent: {report['calls']}/{MAX_CALLS}.{stopped[report['stopped']]}",
        f"- Kết luận: **{'Đạt' if report['passed'] else 'Chưa đạt'}**", "",
        "## Tiêu chí", "", "| Tiêu chí | Kết quả |", "|---|---|",
        *(f"| {name} | {'Đạt' if ok else 'Chưa đạt'} |" for name, ok in report["criteria"].items()), "",
        "## Từng lần gọi", "", "| Việc | Lần | Kết quả | Chi tiết | Giây | Token |", "|---|---|---|---|---|---|"]
    for name, title in TITLES.items():
        attempts = report["cases"].get(name, {}).get("attempts", [])
        for number, a in enumerate(attempts, 1):
            lines.append(f"| {title} (`{name}`) | {number} | {RESULTS[a['result']]} | {cell(a['detail'])} "
                         f"| {a['seconds']} | {a['usage'].get('total_tokens', 'không có')} |")
        if not attempts:
            lines.append(f"| {title} (`{name}`) | 0 | {RESULTS[None]} | | | |")
    lines += ["", "## Hạn mức", "", "Giữ nguyên dạng `agy usage --json` trả về.", ""]
    for reading in report["quota"]:
        lines += [f"Sau `{reading['after']}`:", "", "```json",
                  json.dumps(reading["data"], ensure_ascii=False, indent=2), "```", ""]
    return "\n".join(lines)


def save_report(report, folder):
    folder.mkdir(parents=True, exist_ok=True)
    clean = scrub(report)
    for name, text in (("phase0.json", json.dumps(clean, ensure_ascii=False, indent=2) + "\n"),
                       ("phase0.md", render(clean))):
        draft = folder / f"{name}.partial"
        draft.write_text(text, encoding="utf-8", newline="\n")
        os.replace(draft, folder / name)  # không để lại file viết dở, vì file này giữ số lần đã gọi


def load_report(folder, version):
    path = folder / "phase0.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else new_report(version)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m factory.probe.run", description="Thử Antigravity CLI")
    parser.add_argument("--yes", action="store_true", help="chạy thật, có dùng hạn mức")
    parser.add_argument("--only", choices=list(TITLES), help="chạy lại đúng một việc")
    args = parser.parse_args(argv)

    agy = find_agy()
    if not agy:
        print("Chưa thấy Antigravity CLI. Cài theo docs/ke_hoach_giai_doan_0.md, Task 4.")
        return 2
    command = [agy]
    if not is_signed_in(command):
        print("Chưa đăng nhập. Chạy: agy login")
        return 2
    problems = check_settings()
    if problems:
        print("Cài đặt chưa đạt:", *(f"- {p}" for p in problems), sep="\n")
        return 2
    if not shutil.which("node"):
        print("Chưa thấy Node.js.")
        return 2

    try:
        report = load_report(REPORTS, read_version(command))
        names = pending(report, args.only)
    except (ValueError, KeyError, AttributeError):
        print("reports/factory/phase0.json bị hỏng nên không biết đã gọi bao nhiêu lần. Không gọi thêm.")
        return 2
    print(f"Antigravity CLI {report['version']}: đã đăng nhập, cài đặt đạt.")
    print(f"Đã gọi {report['calls']}/{MAX_CALLS} lần. Sẽ gọi thêm {min(len(names), MAX_CALLS - report['calls'])} lần:")
    print(*(f"- {name}: {TITLES[name]}" for name in names), sep="\n")
    if not args.yes:
        print("Đây là bản xem trước, chưa gọi model. Thêm --yes để chạy thật.")
        return 0

    root = RUNS / f"probe-{datetime.now():%Y%m%d-%H%M%S}"
    run_probe(AntigravityAgent(command), report, root, problems=problems, only=args.only,
              read_quota=lambda: read_quota(command), save=lambda r: save_report(r, REPORTS))
    print(f"{'ĐẠT' if report['passed'] else 'CHƯA ĐẠT'}. Báo cáo: reports/factory/phase0.md")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    sys.exit(main())
