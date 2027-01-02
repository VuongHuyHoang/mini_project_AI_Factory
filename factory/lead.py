"""Lead Advisor: chỉ đọc hợp đồng, code, test và log lỗi khi chức năng bị kẹt để quyết định fix_code / fix_test / ask_human."""
from dataclasses import dataclass
import json
from pathlib import Path

from jsonschema import Draft202012Validator

from factory import audit, workspace
from factory.agents.pool import WorkerPool
from factory.prompt import escape, fill
from factory.report import scrub
from factory.spec import contract, load_json

PROMPT = "lead_v1"
SCHEMA_PATH = Path(__file__).with_name("schemas") / "lead_advice.schema.json"
_SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
_VALIDATOR = Draft202012Validator(_SCHEMA)


@dataclass
class LeadAdvice:
    action: str       # fix_code | fix_test | ask_human
    diagnosis: str
    advice: str
    status: str = "ok"
    model: str = ""
    seconds: float = 0.0
    usage: dict = None


def _read_folder_files(folder, rels):
    parts = []
    for rel in sorted(rels):
        path = Path(folder) / rel
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="replace")
            parts.append(f"### {rel}\n{text[:8000]}")
    return "\n\n".join(parts) or "(không có)"


def _parse(raw):
    try:
        data = load_json(raw)
    except ValueError:
        return None
    if not isinstance(data, dict) or not _VALIDATOR.is_valid(data):
        return None
    return data


def advise(run, feature, agent, *, last_log="", work_folder=None, timeout=240):
    """Phân tích chức năng đang kẹt ở chế độ chỉ đọc. Không bao giờ ném lỗi làm sập vòng điều phối."""
    name = feature["name"]
    code_root = Path(work_folder) if work_folder else (run.folder / "work" / name)
    code_rels = workspace.feature_files(code_root, name) if code_root.is_dir() else []
    tests_dir = run.folder / "tests" / name
    test_rels = [p.name for p in sorted(tests_dir.glob("*.ts"))] if tests_dir.is_dir() else []

    prompt = fill(
        PROMPT,
        name=name,
        contract=escape(contract(feature)),
        code=escape(_read_folder_files(code_root, code_rels)),
        tests=escape(_read_folder_files(tests_dir, test_rels)),
        log=escape(scrub(last_log)[-5000:]),
    )
    scratch = run.folder / "lead-work"
    scratch.mkdir(parents=True, exist_ok=True)

    try:
        if isinstance(agent, WorkerPool):
            reply = agent.run_role("lead", prompt, scratch, timeout, read_only=True, json_schema=str(SCHEMA_PATH))
        else:
            reply = agent.run(prompt, scratch, timeout)
    except Exception as error:
        reply = None
        err = f"Lead Advisor gặp lỗi: {type(error).__name__}"
    else:
        err = "" if reply.status == "ok" else reply.text

    parsed = _parse(reply.text) if reply and reply.status == "ok" else None
    if parsed is None:
        result = LeadAdvice(
            action="ask_human",
            diagnosis=scrub(err or "Lead Advisor không trả về chẩn đoán hợp lệ")[:400],
            advice="Cần người dùng xem lại code trong failed/ và log lỗi gần nhất.",
            status="error",
            model=getattr(reply, "model", "") or getattr(agent, "model", ""),
            seconds=getattr(reply, "seconds", 0.0),
            usage=getattr(reply, "usage", {}) or {},
        )
    else:
        result = LeadAdvice(
            action=parsed["action"],
            diagnosis=scrub(parsed["diagnosis"]),
            advice=scrub(parsed["advice"]),
            status="ok",
            model=getattr(reply, "model", "") or getattr(agent, "model", ""),
            seconds=getattr(reply, "seconds", 0.0),
            usage=getattr(reply, "usage", {}) or {},
        )

    audit.write(
        run, "lead", feature=name,
        tool=getattr(agent, "tool", "antigravity"), model=result.model, prompt_version=PROMPT,
        status=result.status, seconds=result.seconds, usage=result.usage,
        decision=result.action, reason=result.diagnosis[:400],
    )
    return result
