"""Chấm agent review trên code có lỗi cài sẵn. Bộ bo_a dùng để chỉnh prompt, bo_b chỉ dùng để chấm.

Chạy: python -m factory.review_eval bo_a [--tool groq] [--yes]
"""
import argparse
import json
import sys
from dataclasses import dataclass, field

from factory import reviewer
from factory.agents.mock import FOLDER
from factory.cli import analyst_runners
from factory.probe.run import REPORTS
from factory.report import cell, write_report
from factory.state import RUNS, RunError, only_one

SETS = {"bo_a": "dùng để chỉnh prompt", "bo_b": "chỉ dùng để chấm"}
TARGET = 3


@dataclass
class Case:
    id: str
    title: str
    files: dict
    file: str = ""
    line: int = 0
    at: str = ""
    kinds: list = field(default_factory=list)


def clean_files():
    app = FOLDER / "app"
    return {p.relative_to(app).as_posix(): p.read_text(encoding="utf-8") for p in sorted(app.rglob("*"))
            if p.is_file() and p.relative_to(app).as_posix().startswith(("api/src/", "client/"))}


def load(name):
    """Mỗi lỗi nằm trong một bản riêng, cuối cùng là bản sạch."""
    cases = []
    for item in json.loads((FOLDER.parent / "review" / f"{name}.json").read_text(encoding="utf-8")):
        files = clean_files()
        text = files[item["file"]]
        for old, new in item["edits"]:
            if text.count(old) != 1:
                raise ValueError(f"{item['id']}: không đặt được lỗi vào code mẫu")
            text = text.replace(old, new)
        files[item["file"]] = text
        line = next(i for i, x in enumerate(text.splitlines(), 1) if item["at"] in x)
        cases.append(Case(item["id"], item["title"], files, item["file"], line, item["at"], item["kinds"]))
    return [*cases, Case("sach", "Bản sạch, không cài lỗi", clean_files())]


def hits(case, findings):
    return [f for f in findings if f["file"] == case.file and abs(f["line"] - case.line) <= reviewer.NEAR and f["kind"] in case.kinds]


def report_name(name, tool):
    """Mỗi prompt và model một file, để không ghi đè kết quả trước."""
    return f"review-{name}-{reviewer.PROMPT.removeprefix('reviewer_')}-{tool}".replace("_", "-")


def evaluate(name, runners, folder=REPORTS):
    [feature] = json.loads((FOLDER / "spec.json").read_text(encoding="utf-8"))["features"]
    report = {"set": name, "prompt": reviewer.PROMPT, "calls": 0, "found": 0, "false_alarms": 0, "not_reviewed": 0, "cases": []}
    for case in load(name):
        print(f"{case.id}...", flush=True)
        result = reviewer.review_code(feature, case.files, runners)
        report["calls"] += result.calls
        report["cases"].append({
            "id": case.id, "title": case.title, "file": case.file, "line": case.line, "status": result.status, "model": result.model,
            "calls": result.calls, "hits": hits(case, result.findings), "findings": result.findings, "dropped": result.dropped,
            "reason": result.reason, "failures": result.failures, "usage": result.usage, "seconds": result.seconds})
        report["found"] = sum(bool(c["hits"]) for c in report["cases"])
        report["not_reviewed"] = sum(c["status"] != "ok" for c in report["cases"])
        report["false_alarms"] = len(report["cases"][-1]["findings"]) if case.id == "sach" else 0
        write_report(report, folder, report_name(name, runners[0].tool), render)  # ghi sau mỗi bản, bị ngắt vẫn còn số lần gọi
    return report


def render(report):
    cases = report["cases"]
    total = sum(c["id"] != "sach" for c in cases)
    verdict = f"Tìm thấy **{report['found']}/{total}** lỗi, báo {report['false_alarms']} phát hiện trên bản sạch."
    if report["not_reviewed"] or len(cases) < 6:
        verdict += f" Kết quả **chưa đủ**: {report['not_reviewed']} bản không review được, đã chạy {len(cases)}/6 bản."
    lines = [
        f"# Chấm agent review, bộ {report['set'][-1].upper()}", "",
        "> File do `python -m factory.review_eval` sinh ra, không sửa tay.", "",
        f"Bộ này {SETS[report['set']]}. Prompt: `{report['prompt']}`. Số lần gọi: {report['calls']}.", "", verdict, "",
        f"Tìm thấy là có phát hiện đúng file, cách dòng cài lỗi không quá {reviewer.NEAR} dòng và đúng loại. "
        "Cách này có thể trúng tình cờ, nên cần đọc lại phần nội dung bên dưới. "
        "Lỗi do chính người viết prompt chọn và mỗi bộ chỉ có 5 lỗi, nên kết quả chỉ để ước lượng.", "",
        "| Bản | Lỗi cài sẵn | Model | Kết quả | Phát hiện khác | Bị loại | Token | Giây |", "|---|---|---|---|---|---|---|---|"]
    for c in cases:
        found = "không review được" if c["status"] != "ok" else "" if c["id"] == "sach" else "tìm thấy" if c["hits"] else "bỏ sót"
        lines.append("| " + " | ".join(cell(v) for v in (c["id"], c["title"], c["model"], found, len(c["findings"]) - len(c["hits"]), c["dropped"],
                                                          sum(c["usage"].values()) or "", c["seconds"])) + " |")
    lines += ["", "## Nội dung các phát hiện"]
    for c in cases:
        where = f" Lỗi thật ở `{c['file']}:{c['line']}`." if c["file"] else ""
        lines += ["", f"### {c['id']}", "", f"{c['title']}.{where} {cell('; '.join(c['failures']) or c['reason'])}".rstrip(), ""]
        lines += [f"- {'**Được tính.** ' if f in c['hits'] else ''}[{f['kind']}, {f['severity']}] `{f['file']}:{f['line']}`: {cell(f['problem'])}"
                  for f in c["findings"]] or ["Không có phát hiện."]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m factory.review_eval", description="Chấm agent review")
    parser.add_argument("set", choices=SETS)
    parser.add_argument("--tool", choices=("gemini", "groq"), default="gemini", help="agent review thật chỉ dùng gemini")
    parser.add_argument("--yes", action="store_true", help="đồng ý gọi model thật")
    args = parser.parse_args(argv)
    if not args.yes:
        print(f"Sẽ gọi {args.tool}, tối đa {len(load(args.set)) * reviewer.MAX_CALLS} lần. Đây là bản xem trước, thêm --yes để chạy thật.")
        return 0
    try:
        with only_one(RUNS):
            report = evaluate(args.set, analyst_runners("real", args.tool))
    except RunError as error:
        print(error)
        return 2
    print(f"Tìm thấy {report['found']}/5, báo {report['false_alarms']} phát hiện trên bản sạch. Báo cáo ở reports/factory/")
    return 0 if report["found"] >= TARGET and not report["not_reviewed"] else 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    sys.exit(main())
