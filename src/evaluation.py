"""Chạy bộ samples qua pipeline và lưu log vào reports/logs/ để sinh báo cáo."""
import json
from pathlib import Path

from src import pipeline
from src.display import Progress
from src.prompt import library
from src.runner.mock_client import SCENARIOS
from src.runner.model_runner import get_runner

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"
LOGS = ROOT / "reports" / "logs"
LABELS = ("safe", "redacted", "blocked")


def load_samples(folder=None):
    """Đọc 10 samples trong samples/s4_samples.json."""
    path = Path(folder or SAMPLES) / "s4_samples.json"
    samples = json.loads(path.read_text(encoding="utf-8-sig"))
    for s in samples:
        if s.get("expected") not in LABELS or not all(isinstance(s.get(k), str) for k in ("id", "task_type", "request")):
            raise ValueError(f"{path.name}: mẫu {s.get('id')} cần có id, task_type, request, "
                             f"và expected là một trong {', '.join(LABELS)}")
        s.setdefault("code", "")
    if len({s["id"] for s in samples}) != len(samples):
        raise ValueError(f"{path.name}: id bị trùng")
    return samples


def evaluate(tool, prompt_number=None, logs=None):
    """Chạy mọi mẫu. Trả về (đường dẫn log, danh sách entry)."""
    logs = Path(logs or LOGS)
    number = prompt_number or int(library.versions("generate")[-1].rsplit("_v", 1)[1])
    samples = [(s, "ok") for s in load_samples()]
    if tool == "mock":  # thêm các tình huống lỗi giả lập để kiểm tra đủ nhánh quyết định
        samples += [({"id": f"scenario_{name}", "task_type": "generate", "code": "",
                      "request": "Viết hàm tính discount cho đơn hàng"}, name)
                    for name in SCENARIOS if name != "ok"]
    real_runner = None if tool == "mock" else get_runner(tool)

    logs.mkdir(parents=True, exist_ok=True)
    target = logs / f"{tool}-v{number}.jsonl"
    partial = target.with_suffix(".partial")
    partial.unlink(missing_ok=True)
    entries = []
    for i, (sample, scenario) in enumerate(samples, 1):
        task = sample["task_type"]
        with Progress(transient=True) as progress:
            entry = pipeline.run(
                task, sample["request"], sample["code"],
                runner=real_runner or get_runner("mock", task, scenario),
                prompt_version=f"{task}_v{number}", log_path=partial, sample_id=sample["id"],
                on_step=lambda text, ok=True: progress.step(f"[{i}/{len(samples)}] {sample['id']}: {text}", ok)).entry
        entries.append(entry)
        print(f"{entry['sample_id']:<20} {entry['redaction']['status']:<9} {entry['decision']:<7} {entry['reason']}")
    called = [e for e in entries if e["llm_called"]]
    if called and all(e["json_status"] == "not_run" for e in called):
        partial.unlink()
        raise ValueError("Mọi lần gọi model đều thất bại, không lưu log. Xem lỗi ở trên")
    partial.replace(target)  # chỉ thay log cũ khi đã chạy xong
    return target, entries
