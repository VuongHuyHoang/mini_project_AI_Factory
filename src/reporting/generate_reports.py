"""Sinh báo cáo Markdown từ log trong reports/logs/. Không sửa tay các file sinh ra."""
import difflib
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from src.config import VIETNAM
from src.evaluation import LOGS, ROOT, load_samples
from src.prompt import library
from src.qa import discount_spec
from src.qa.code_runner import run_cases
from src.runner.mock_client import GOOD_CODE
from src.validator.json_validator import validate_output

REPORTS = ROOT / "reports"
NO_REAL_DATA = ("**Chưa có dữ liệu.** Cần chạy model thật: `python -m src.cli evaluate --tool gemini` và "
                "`python -m src.cli evaluate --tool groq`. Kết quả mock không được dùng để so sánh model.")


def load_logs(logs):
    """{"gemini-v2": [entry, ...]}"""
    return {p.stem: [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines()]
            for p in sorted(Path(logs).glob("*.jsonl"))}


def table(header, rows):
    def line(cells):
        return "| " + " | ".join(str(c).replace("|", "\\|").replace("\n", " ") for c in cells) + " |"
    return "\n".join([line(header), "|" + "---|" * len(header), *map(line, rows)])


def ratio(part, total):
    return f"{part}/{total}" + (f" ({part * 100 // total}%)" if total else "")


def model_row(name, entries):
    called = [e for e in entries if e["llm_called"]]
    # Bỏ các lần không nhận được câu trả lời, để lỗi mạng hay quota không tính là model làm sai.
    answered = [e for e in called if e["json_status"] != "not_run"]
    n = len(answered)
    decisions = Counter(e["decision"] for e in answered)

    def average(field):
        values = [e["usage"][field] for e in answered if e["usage"][field] is not None]
        return round(sum(values) / len(values)) if values else "không có"

    return [name, entries[0]["model"], n, len(called) - n,
            ratio(sum(e["json_status"] == "valid" and not e["json_errors"] for e in answered), n),
            ratio(sum(e["qa"]["logic"] == "pass" for e in answered), n),
            f"{decisions['Accept']} / {decisions['Fix']} / {decisions['Reject']}",
            average("latency_ms"), average("input_tokens"), average("output_tokens")]


MODEL_HEADER = ["Log", "Model", "Số yêu cầu có trả lời", "Lỗi API", "JSON đúng ngay lần đầu", "Logic đạt",
                "Accept / Fix / Reject", "Thời gian TB (ms)", "Token vào TB", "Token ra TB"]


def _real(logs):
    return {k: v for k, v in logs.items() if v and v[0]["tool"] != "mock"}


def _called_ids(entries):
    return {e["sample_id"] for e in entries if e["llm_called"]}


def model_comparison(logs):
    real = _real(logs)
    if not real:
        return NO_REAL_DATA
    latest = {}  # mỗi tool lấy log có prompt mới nhất
    for name in sorted(real, key=lambda k: int(k.rsplit("-v", 1)[1])):
        latest[real[name][0]["tool"]] = name
    parts = []
    if len(latest) < 2:
        parts.append(f"**Chưa đủ 2 model.** Mới có {', '.join(latest)}.")
    if len({frozenset(_called_ids(real[n])) for n in latest.values()}) > 1:
        parts.append("**Lưu ý:** các model chưa chạy trên cùng bộ mẫu, cần chạy lại evaluate trước khi so sánh.")
    if len({n.rsplit("-v", 1)[1] for n in latest.values()}) > 1:
        parts.append("**Lưu ý:** các model đang dùng phiên bản prompt khác nhau.")
    parts.append(table(MODEL_HEADER, [model_row(n, real[n]) for n in latest.values()]))
    parts.append("Mỗi yêu cầu chạy một lần nên số liệu chỉ có tính tham khảo. "
                 "Thời gian và token gồm cả các lần retry; token ra gồm cả token suy nghĩ.")
    rows = [[e["sample_id"], e["task_type"], n, e["decision"], e["reason"]]
            for n in latest.values() for e in real[n] if e["llm_called"]]
    parts.append("## Chi tiết từng yêu cầu\n\n" +
                 table(["Mẫu", "Loại", "Log", "Quyết định", "Lý do"], sorted(rows, key=lambda r: (r[0], r[2]))))
    return "\n\n".join(parts)


def redaction(logs, samples):
    name = max((k for k in logs if k.startswith("mock-")), default=next(iter(logs), None))
    if name is None:
        return "**Chưa có dữ liệu.** Chạy `python -m src.cli evaluate`."
    entries = {e["sample_id"]: e for e in logs[name]}
    rows, correct = [], 0
    for s in samples:
        e = entries.get(s["id"])
        if e is None:
            rows.append([s["id"], s["expected"], "chưa chạy", "", "", ""])
            continue
        actual = e["redaction"]["status"]
        correct += actual == s["expected"]
        found = ", ".join(f"{f['type']} x{f['count']}" for f in e["redaction"]["findings"]) or "không có"
        rows.append([s["id"], s["expected"], actual, found, "có" if e["llm_called"] else "không",
                     "đúng" if actual == s["expected"] else "**SAI**"])
    return "\n\n".join([
        f"Nguồn: `reports/logs/{name}.jsonl`. Phân loại đúng: {ratio(correct, len(samples))}.",
        table(["Mẫu", "Nhãn mong đợi", "Kết quả", "Dữ liệu phát hiện", "Gọi LLM", "Đánh giá"], rows),
        "Log chỉ ghi loại dữ liệu và số lượng, không ghi giá trị gốc."])


def qa(logs):
    rows, total, complete = [], 0, 0
    for name, entries in logs.items():
        for e in entries:
            total += 1
            complete += all(e["qa"].get(k) for k in ("syntax", "safety", "logic")) and bool(e["decision"])
            rows.append([name, e["sample_id"], e["qa"]["syntax"], e["qa"]["safety"], e["qa"]["logic"],
                         e["decision"], e["reason"]])
    cases = discount_spec.cases()
    result = run_cases(GOOD_CODE, discount_spec.FUNCTION, cases)
    outcomes = result.outcomes or (False,) * len(cases)
    case_rows = [[amount, day, "error" if expected is None else expected, "đạt" if ok else "**KHÔNG ĐẠT**"]
                 for (amount, day, expected), ok in zip(cases, outcomes)]
    return "\n\n".join([
        f"Lần chạy có đủ kết quả Syntax / Safety / Logic và quyết định: {ratio(complete, total)}.",
        "`not_run`: pipeline dừng trước bước đó. `not_applicable`: không có gì để kiểm tra, "
        "ví dụ review không sinh code. Mẫu `scenario_*` là lỗi giả lập bằng mock.",
        table(["Log", "Mẫu", "Syntax", "Safety", "Logic", "Quyết định", "Lý do"], rows),
        "## Bộ test discount\n\n"
        f"Chạy trên code tham chiếu trong `src/runner/mock_client.py`: đạt {ratio(result.passed, result.total)}. "
        "Code do model sinh ra được kiểm tra bằng đúng bộ test này.",
        table(["Đơn hàng (đồng)", "Ngày", "Số tiền giảm mong đợi", "Kết quả"], case_rows)])


def json_report(logs):
    good = {"task_type": "generate", "summary": "ok", "code": "x = 1", "issues": []}
    probes = [
        ("Hợp lệ", json.dumps(good), []),
        ("Thiếu dấu đóng ngoặc", json.dumps(good)[:-1], ["syntax"]),
        ("Thiếu trường `code`", json.dumps({k: v for k, v in good.items() if k != "code"}), ["missing_field"]),
        ("`task_type` là `deploy`", json.dumps({**good, "task_type": "deploy"}), ["enum"]),
        ("`summary` dài 501 ký tự", json.dumps({**good, "summary": "x" * 501}), ["length"]),
    ]
    rows = []
    for label, raw, expected in probes:
        errors = validate_output(raw, "generate").errors
        rows.append([label, ", ".join(expected) or "không lỗi", ", ".join(errors) or "không lỗi",
                     "đạt" if errors == expected else "**KHÔNG ĐẠT**"])
    stats = []
    for name, entries in logs.items():
        called = [e for e in entries if e["llm_called"]]
        errors = Counter(kind for e in called for kind in e["json_errors"])
        stats.append([name, len(called), sum(e["json_status"] == "valid" for e in called),
                      sum(e["json_status"] == "invalid" for e in called),
                      sum(e["json_status"] == "not_run" for e in called),
                      sum(e["retry_count"] for e in called),
                      ", ".join(f"{k} x{n}" for k, n in errors.items()) or "không có"])
    return "\n\n".join([
        "## Validator bắt 4 loại lỗi", table(["Output thử", "Mong đợi", "Validator trả về", "Kết quả"], rows),
        "## Kết quả JSON trong các lần chạy",
        table(["Log", "Yêu cầu gọi LLM", "Hợp lệ", "Vẫn lỗi sau retry", "Lỗi API", "Tổng retry", "Lỗi đã gặp"], stats),
        "Log `mock` có 2 tình huống cố ý trả JSON lỗi để kiểm tra retry."])


def prompt_before_after(logs):
    parts = []
    real = _real(logs)
    pairs = {}
    for name in real:
        pairs.setdefault(real[name][0]["tool"], []).append(name)
    rows = [model_row(n, real[n]) for names in pairs.values() if len(names) > 1 for n in names]
    if rows:
        parts.append("## Kết quả theo phiên bản\n\n" + table(MODEL_HEADER, rows))
    else:
        parts.append("## Kết quả theo phiên bản\n\n**Chưa có dữ liệu.** Cần chạy cùng một model thật với cả hai bản: "
                     "`python -m src.cli evaluate --tool gemini --prompt 1` rồi `--prompt 2`.")
    for task in ("generate", "debug", "review"):
        before, after = library.versions(task)[0], library.versions(task)[-1]
        diff = difflib.unified_diff(library.load(task, before)[1].splitlines(), library.load(task, after)[1].splitlines(),
                                    before, after, lineterm="", n=1)
        parts.append(f"## {before} → {after}\n\n````diff\n" + "\n".join(diff) + "\n````")
    return "\n\n".join(parts)


def generate(logs_dir=LOGS, out_dir=REPORTS):
    logs, samples = load_logs(logs_dir), load_samples()
    now = datetime.now(VIETNAM).strftime("%d/%m/%Y %H:%M (giờ Việt Nam)")
    note = f"> Sinh tự động lúc {now} bằng `python -m src.cli report`. Không sửa tay."
    reports = {
        "model_comparison": ("So sánh model", model_comparison(logs)),
        "redaction": ("Báo cáo redaction", redaction(logs, samples)),
        "qa": ("Báo cáo QA/QC", qa(logs)),
        "json_validation": ("Báo cáo JSON", json_report(logs)),
        "prompt_before_after": ("Prompt before / after", prompt_before_after(logs)),
    }
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, (title, body) in reports.items():
        path = out_dir / f"{name}.md"
        path.write_text(f"# {title}\n\n{note}\n\n{body}\n", encoding="utf-8", newline="\n")
        paths.append(path)
    return paths
