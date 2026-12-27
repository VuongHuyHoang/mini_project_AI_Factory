"""Bước 4: đọc template có phiên bản trong prompts/, ví dụ generate_v1.md."""
import re
from pathlib import Path

PROMPTS = Path(__file__).resolve().parents[2] / "prompts"


def versions(task_type):
    """Các phiên bản của một loại yêu cầu, cũ trước mới sau."""
    names = [p.stem for p in PROMPTS.glob(f"{task_type}_v*.md")]
    names = [n for n in names if re.fullmatch(rf"{task_type}_v\d+", n)]
    return sorted(names, key=lambda n: int(n.rsplit("_v", 1)[1]))


def load(task_type, version=None):
    """Trả về (tên phiên bản, nội dung). Mặc định lấy bản mới nhất."""
    available = versions(task_type)
    if not available:
        raise ValueError(f"Chưa có template cho {task_type}")
    version = version or available[-1]
    if version not in available:
        raise ValueError(f"Không có template {version}. Đang có: {', '.join(available)}")
    return version, (PROMPTS / f"{version}.md").read_text(encoding="utf-8")
