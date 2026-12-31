"""Audit log: mỗi lần gọi agent, kiểm tra hoặc quyết định ghi một dòng vào <run>/audit.jsonl."""
import json
from datetime import datetime
from pathlib import Path

from jsonschema import Draft202012Validator

from factory.report import scrub

_SCHEMA = json.loads((Path(__file__).with_name("schemas") / "audit.schema.json").read_text(encoding="utf-8"))
_VALIDATOR = Draft202012Validator(_SCHEMA)


def write(run, step, **fields):
    """Trường không truyền thì là null. Sai schema thì báo lỗi, không ghi log sai."""
    if fields.get("reason"):
        fields["reason"] = scrub(fields["reason"])[:500]
    entry = dict.fromkeys(_SCHEMA["properties"]) | {
        "time": datetime.now().astimezone().isoformat(timespec="seconds"), "run_id": run.id,
        "agent": run.data["agent"], "step": step, "spec_version": run.data["spec_version"]} | fields
    _VALIDATOR.validate(entry)
    with (run.folder / "audit.jsonl").open("a", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(entry, ensure_ascii=False) + "\n")


def read(run):
    path = run.folder / "audit.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
