"""Nạp prompt có version trong factory/prompts/ và điền nội dung."""
import re
from pathlib import Path

FOLDER = Path(__file__).with_name("prompts")


def escape(text):
    """Dữ liệu trong prompt không được chứa thẻ đóng, vì có thể thoát ra ngoài và thành chỉ dẫn."""
    return re.sub(r"<(\s*/)", r"&lt;\1", text)


def fill(name, /, **values):
    """Trả về prompt đã điền. Thay một lượt để nội dung chứa {{...}} không bị thay tiếp."""
    template = (FOLDER / f"{name}.md").read_text(encoding="utf-8")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values[m[1]], template).strip() + "\n"
