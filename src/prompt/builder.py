"""Bước 3: ghép prompt chuẩn Role / Context / Task."""
import re
from pathlib import Path

from src.prompt import library

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = (ROOT / "schemas" / "llm_output.schema.json").read_text(encoding="utf-8")
CONTEXTS = {
    "discount": (ROOT / "prompts" / "context_discount.md").read_text(encoding="utf-8"),
    "none": "Không có quy tắc nghiệp vụ kèm theo.",
}


# Thẻ đóng bọc dữ liệu trong template. Người dùng gõ các thẻ này có thể thoát ra ngoài và chèn chỉ dẫn.
CLOSING_TAG = re.compile(r"<(\s*/\s*(?:request|code|context|schema)\s*>)", re.IGNORECASE)


def escape_tags(text):
    return CLOSING_TAG.sub(r"&lt;\1", text)


def detect_usecase(request, code=""):
    found = re.search(r"discount|giảm giá|chiết khấu", request + "\n" + code, re.IGNORECASE)
    return "discount" if found else "none"


def build_prompt(task_type, request, code="", usecase="none", version=None):
    """Trả về (tên phiên bản, prompt). Chỉ truyền vào dữ liệu đã redact."""
    version, template = library.load(task_type, version)
    values = {
        "context": CONTEXTS[usecase].strip(),
        "request": escape_tags(request.strip()),
        "code": escape_tags(code.strip()) or "(không có)",
        "schema": SCHEMA.strip(),
    }
    # Thay một lượt để nội dung người dùng chứa {{...}} không bị thay tiếp.
    return version, re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], template)
