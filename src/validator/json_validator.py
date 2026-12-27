"""Bước 6: parse JSON và kiểm tra theo schema, phân loại lỗi để ghi log và retry."""
import json
from dataclasses import dataclass, field
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schemas" / "llm_output.schema.json"
_VALIDATOR = Draft202012Validator(json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))

CATEGORIES = {
    "required": "missing_field",
    "enum": "enum",
    "minLength": "length",
    "maxLength": "length",
    "maxItems": "length",
}


@dataclass
class ValidationResult:
    data: dict | None                             # None nếu không hợp lệ
    errors: list = field(default_factory=list)    # loại lỗi, không trùng nhau
    messages: list = field(default_factory=list)  # mô tả để gửi lại cho model


def validate_output(raw, task_type):
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        return ValidationResult(None, ["syntax"], ["Không parse được JSON"])

    errors, messages = [], []
    for error in _VALIDATOR.iter_errors(data):
        kind = CATEGORIES.get(error.validator, "other")
        errors.append(kind)
        where = ".".join(str(p) for p in error.absolute_path) or "object gốc"
        # Không dùng error.message vì nó chép lại cả nội dung output.
        messages.append(f"{where}: vi phạm {error.validator} ({kind})")
    if not errors and data["task_type"] != task_type:
        errors.append("other")
        messages.append(f'task_type: phải là "{task_type}"')
    if errors:
        return ValidationResult(None, list(dict.fromkeys(errors)), messages)
    return ValidationResult(data)
