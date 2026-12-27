"""Bước 8: ghi audit log dạng JSONL, mỗi lần chạy một dòng."""
import json
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LOG = ROOT / "logs" / "audit.jsonl"
_VALIDATOR = Draft202012Validator(
    json.loads((ROOT / "schemas" / "audit_log.schema.json").read_text(encoding="utf-8")))


def write_entry(entry, path=DEFAULT_LOG):
    """Entry sai schema thì báo lỗi, không ghi log sai."""
    _VALIDATOR.validate(entry)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
