"""Phần chung khi ghi báo cáo: che thông tin cá nhân và lưu file an toàn."""
import json
import os
import re
from pathlib import Path


def scrub(value):
    """Bỏ email và đường dẫn có tên người dùng khỏi mọi chuỗi trong báo cáo."""
    if isinstance(value, dict):
        return {scrub(k): scrub(v) for k, v in value.items()}
    if isinstance(value, list):
        return [scrub(v) for v in value]
    if isinstance(value, str):
        value = value.encode("utf-8", "replace").decode()  # ký tự hỏng làm lỗi khi ghi file
        out_env = os.environ.get("AI_FACTORY_OUTPUT_DIR", "").strip()
        if out_env:
            out_path = Path(out_env).expanduser().resolve()
            if len(out_path.parts) >= 2:
                out_pat = r"[\\/]+".join(map(re.escape, out_path.parts[1:]))
                value = re.sub(r"([A-Za-z]:|/[A-Za-z](?=/))?[\\/]+" + out_pat + r"(?!\w)", "<OUTPUT_DIR>", value, flags=re.I)
        home = r"[\\/]+".join(map(re.escape, Path.home().parts[1:]))
        value = re.sub(r"([A-Za-z]:|/[A-Za-z](?=/))?[\\/]+" + home + r"(?!\w)", "~", value, flags=re.I)
        return re.sub(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", "[EMAIL]", value)
    return value


def cell(text):
    """Chữ đặt được trong một ô của bảng Markdown."""
    return " ".join(str(text).split()).replace("|", "\\|")


def write_report(report, folder, name, render):
    """Ghi <name>.json và <name>.md đã che thông tin cá nhân."""
    folder.mkdir(parents=True, exist_ok=True)
    clean = scrub(report)
    for file, text in ((f"{name}.json", json.dumps(clean, ensure_ascii=False, indent=2) + "\n"),
                       (f"{name}.md", render(clean))):
        draft = folder / f"{file}.partial"
        draft.write_text(text, encoding="utf-8", newline="\n")
        os.replace(draft, folder / file)  # không để lại file viết dở, vì file này giữ số lần đã gọi
