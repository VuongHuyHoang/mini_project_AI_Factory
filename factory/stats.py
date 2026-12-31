"""Cộng số liệu của nhiều lần chạy từ audit log: số lần sửa, thời gian, token, hạn mức của từng chức năng."""
from statistics import median

from factory import audit
from factory.orchestrator import MAX_CODER, MAX_TESTER, PAUSED
from factory.report import cell
from factory.run_report import MOCK_NOTE, _tokens
from factory.state import STATUS, RunError

QUOTAS = {"gemini-weekly": "Hạn mức tuần", "gemini-5h": "Hạn mức 5 giờ"}
UPPER = ("Mức giảm hạn mức gồm cả phần người dùng dùng Antigravity ở nơi khác trong lúc đó, nên là con số cao nhất có thể. "
         "\"Không rõ\" là lần gọi không đọc được hạn mức trước hoặc sau, hoặc hạn mức vừa được làm mới.")


def _row(run, entry, kind):
    return {"run_id": run.id, "spec_version": entry["spec_version"], "feature": entry["feature"], "kind": kind,
            "tester_calls": 0, "coder_calls": 0, "result": "chưa đạt", "failed_steps": [], "agent_seconds": 0.0,
            "check_seconds": 0.0, "tokens": 0, "quota": {q: {"used": 0, "unknown": 0} for q in QUOTAS}}


def _result(row):
    extra = row["coder_calls"] > MAX_CODER or row["tester_calls"] > MAX_TESTER
    fixes = row["coder_calls"] - 1
    return "đạt sau khi cho thêm lượt" if extra else "đạt ngay" if fixes < 1 else f"đạt sau {fixes} lần sửa"


def _rows(run):
    rows, before, fixing, fixes = {}, {}, set(), 0
    for x in audit.read(run):
        name = x["feature"]
        if x["step"] == "fix":
            fixes += x["decision"] == "requested"  # mỗi lần fix là một dòng riêng
            (fixing.add if x["decision"] == "requested" else fixing.discard)(name)
        if x["step"] == "quota":
            before = {q["id"]: q["remaining"] for q in x["quota"] or []}
        if x["step"] not in ("tester", "test_checks", "coder", "checks"):
            continue
        kind = "sửa" if name in fixing else "tạo mới"
        row = rows.setdefault((x["spec_version"], name, fixes if name in fixing else 0), _row(run, x, kind))
        if x["step"] in ("tester", "coder"):
            row[f"{x['step']}_calls"] += x["status"] not in PAUSED
            row["agent_seconds"] = round(row["agent_seconds"] + (x["seconds"] or 0), 1)
            row["tokens"] += _tokens(x["usage"]) or 0
            after = {q["id"]: q["remaining"] for q in x["quota"] or []}
            for quota, total in row["quota"].items():
                used = before.get(quota, -1) - after.get(quota, 2)  # thiếu một trong hai số thì ra số âm
                if used < 0:
                    total["unknown"] += 1
                else:
                    total["used"] = round(total["used"] + used, 6)
            before = after
        else:
            row["check_seconds"] = round(row["check_seconds"] + sum(c["seconds"] for c in x["checks"]), 1)
            if x["decision"] == "fail":
                row["failed_steps"] += [c["name"] for c in x["checks"] if not c["passed"]]
            if x["step"] == "checks":
                row["result"] = _result(row) if x["decision"] == "pass" else "chưa đạt"
    return list(rows.values())


def collect(runs):
    if len({run.data["agent"] for run in runs}) > 1:
        raise RunError("Không cộng chung lần chạy mock với lần chạy thật")
    return {"agent": runs[0].data["agent"],
            "runs": [{"run_id": r.id, "request": r.data["request"], "status": r.data["status"], "calls": r.data["calls"]} for r in runs],
            "rows": [row for run in runs for row in _rows(run)]}


def _percent(value):
    return f"{value:.1%}".replace(".", ",")


def _quota(item):
    return _percent(item["used"]) + (f", {item['unknown']} lần gọi không rõ" if item["unknown"] else "")


def render(report):
    rows = report["rows"]
    lines = [
        "# Số liệu các lần chạy factory", "",
        f"> {MOCK_NOTE + ' ' if report['agent'] == 'mock' else ''}File do `python -m factory.cli stats` sinh ra, không sửa tay.", "",
        "| Lần chạy | Yêu cầu, đã che | Trạng thái | Gemini/Groq | Antigravity |", "|---|---|---|---|---|",
        *(f"| {r['run_id']} | {cell(r['request'] or '')} | {STATUS[r['status']]} | {r['calls']['analyst'] + r['calls'].get('review', 0) + r['calls'].get('review_ui', 0)} | {r['calls']['antigravity']} |"
          for r in report["runs"]), "", "## Từng chức năng", ""]
    if not rows:
        return "\n".join(lines + ["Các lần chạy này chưa có chức năng nào được làm."]) + "\n"
    lines += [
        "| Lần chạy | Chức năng | Việc | Viết test | Viết code | Kết quả | Bước lỗi | Giây agent | Giây kiểm tra | Token | "
        + " | ".join(QUOTAS.values()) + " |", "|" + "---|" * (10 + len(QUOTAS))]
    for r in rows:
        lines.append("| " + " | ".join(cell(v) for v in (
            f"{r['run_id']} v{r['spec_version']}", r["feature"], r["kind"], r["tester_calls"], r["coder_calls"], r["result"],
            ", ".join(r["failed_steps"]), r["agent_seconds"], r["check_seconds"], r["tokens"], *(_quota(r["quota"][q]) for q in QUOTAS))) + " |")
    made = [r for r in rows if r["kind"] == "tạo mới"]
    new = [r for r in made if r["result"] != "chưa đạt"]
    if new:
        def line(title, values, show=str):
            values = list(values)
            return f"| {title} | {show(median(values))} | {show(max(values))} |" if values else f"| {title} | không rõ | không rõ |"

        number = lambda v: f"{v:g}" if v < 1e6 else str(round(v))
        lines += ["", f"## Một chức năng tạo mới, tính trên {len(new)} chức năng đã đạt", "", "| Số liệu | Trung vị | Lớn nhất |", "|---|---|---|",
                  line("Lần gọi Antigravity", (r["tester_calls"] + r["coder_calls"] for r in new), number),
                  line("Giây agent", (r["agent_seconds"] for r in new), number),
                  line("Token", (r["tokens"] for r in new), number),
                  *(line(title, (r["quota"][q]["used"] for r in new if not r["quota"][q]["unknown"]), _percent) for q, title in QUOTAS.items()),
                  "", f"Hạn mức chỉ tính các chức năng đọc được đủ số. {len(made) - len(new)} chức năng chưa đạt không được tính."]
    return "\n".join([*lines, "", UPPER]) + "\n"
