"""Báo cáo một lần chạy, sinh từ state.json và audit.jsonl."""
from factory import audit, reviewer, ui_reviewer
from factory.report import cell
from factory.state import STATUS

MOCK_NOTE = "Kết quả MOCK: agent giả dùng bài soạn sẵn, không phải model thật."


def collect(run):
    return {"state": {k: v for k, v in run.data.items() if k not in ("prepared", "shown_spec", "previous_spec")}, "audit": audit.read(run), "review": reviewer.current(run),
            "ui_review": {k: v for k, v in ui_reviewer.current(run).items() if k != "digest"}}


def _tokens(usage):
    usage = usage or {}
    if "total_tokens" in usage:
        return usage["total_tokens"]
    counts = [usage[k] for k in ("input_tokens", "output_tokens") if k in usage]
    return sum(counts) if counts else ""


def _ui(ui):
    if not ui:
        return ["- Chưa chụp app"]
    lines = [f"- Chụp {len(ui['shots'])} ảnh, tràn ngang {sum(bool(p.get('overflow')) for p in ui['shots'])}, lỗi {sum('error' in p for p in ui['shots'])}",
             f"- Agent có {len(ui['findings'])} nhận xét, model {ui['model']}" if ui["prompt"] else "- Agent chưa xem ảnh"]
    lines += [f"  {i}. [{reviewer.SEVERITY[f['severity']]}] {f['feature']}, `{f['screen']}`: {cell(f['problem'])}" for i, f in enumerate(ui["findings"], 1)]
    return [*lines, "", ui_reviewer.NOTE]


def render(report):
    state, log = report["state"], report["audit"]
    mock = state["agent"] == "mock"
    lines = [
        f"# Kết quả lần chạy {state['run_id']}", "",
        f"> {MOCK_NOTE + ' ' if mock else ''}File do `python -m factory.cli report` sinh ra, không sửa tay.", "",
        f"- Yêu cầu, đã che dữ liệu nhạy cảm: {cell(state['request'] or 'không lưu vì bị chặn')}",
        f"- Trạng thái: **{STATUS[state['status']]}**" + (f". {cell(state['reason'])}" if state["reason"] else ""),
        f"- Phiên bản đặc tả: {state['spec_version']}",
        f"- Số lần gọi Gemini/Groq: {state['calls']['analyst'] + state['calls'].get('ask', 0)}" + (" (giả)" if mock else ""),
        f"- Số lần gọi Antigravity: {state['calls']['antigravity']}" + (" (giả)" if mock else ""),
        f"- Số lần gọi Gemini/Groq để review: {state['calls'].get('review', 0) + state['calls'].get('review_ui', 0)}" + (" (giả)" if mock else ""),
        "- Chưa thử trên Android", "",
        "## Chức năng", "", "| Chức năng | Trạng thái | Lần viết test | Lần viết code |", "|---|---|---|---|",
        *(f"| {f['name']} | {f['status']} | {f['tester_calls']} | {f['coder_calls']} |" for f in state["features"]), "",
        "## Từng bước", "", "| Giờ | Bước | Chức năng | Lần | Model | Kết quả | Giây | Token | Ghi chú |", "|---|---|---|---|---|---|---|---|---|",
    ]
    for x in log:
        seconds = x["seconds"] if x["checks"] is None else round(sum(c["seconds"] for c in x["checks"]), 1)
        note = [x["reason"] or "", f"file ngoài phạm vi: {', '.join(x['locked'])}" if x["locked"] else ""]
        lines.append("| " + " | ".join(cell("" if v is None else v) for v in (
            x["time"][11:19], x["step"], x["feature"], x["attempt"], x["model"], x["decision"] or x["status"], seconds,
            _tokens(x["usage"]), "; ".join(filter(None, note)))) + " |")
    lines += ["", "## Agent review", ""]
    for f in state["features"]:
        review = report["review"].get(f["name"])
        lines += [f"- {f['name']}: " + (f"{len(review['findings'])} phát hiện, model {review['model']}" if review else "chưa review")]
        lines += [f"  {i}. [{reviewer.SEVERITY[x['severity']]}] `{x['file']}:{x['line']}`: {cell(x['problem'])}" for i, x in enumerate((review or {}).get("findings", []), 1)]
    lines += ["", reviewer.NOTE, "", "## Soát giao diện", "", *_ui(report.get("ui_review"))]
    checked = [x for x in log if x["checks"]]
    if checked:
        lines += ["", "## Kết quả build và test"]
    for x in checked:
        lines += ["", f"{x['time'][11:19]} {x['step']} {x['feature'] or ''}: "
                  + ", ".join(f"{c['name']} {'đạt' if c['passed'] else '**lỗi**'} ({c['seconds']}s)" for c in x["checks"])]
    quota = [x for x in log if x["quota"]]
    if quota:
        lines += ["", "## Hạn mức còn lại sau mỗi lần gọi", "", "| Giờ | " + " | ".join(q["id"] for q in quota[0]["quota"]) + " |",
                  "|---|" + "---|" * len(quota[0]["quota"]),
                  *(f"| {x['time'][11:19]} | " + " | ".join(f"{q['remaining']:.1%}".replace(".0%", "%") for q in x["quota"]) + " |" for x in quota)]
    return "\n".join(lines) + "\n"
