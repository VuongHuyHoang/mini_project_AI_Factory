"""Các bộ màu cho app sinh ra. Mỗi bộ đã qua test độ tương phản, nên app nào cũng đọc được."""
import json
from pathlib import Path

DEFAULT = "xanh-la"


def _palette(label, page, line, text, muted, accent, soft):
    return {"label": label, "page": page, "line": line, "text": text, "muted": muted, "accent": accent, "accentSoft": soft}


PALETTES = {
    "xanh-la": _palette("Xanh lá", "#F3F5F4", "#D5DCD9", "#16241F", "#54645E", "#0B6B50", "#E2F0EB"),
    "xanh-duong": _palette("Xanh dương", "#F3F5F8", "#D3DAE4", "#15202E", "#526072", "#1C5DA8", "#E3EDF9"),
    "cam": _palette("Cam", "#F6F5F4", "#DFDAD6", "#2A1F18", "#6A5D54", "#A3470B", "#FBEBE0"),
    "do-man": _palette("Đỏ mận", "#F6F4F5", "#DFD7DB", "#2A1820", "#6B5860", "#9C2750", "#F9E6ED"),
    "tim": _palette("Tím", "#F5F4F7", "#DAD6E2", "#211A2E", "#605870", "#64409E", "#EEE8F8"),
    "xam": _palette("Xám", "#F4F5F6", "#D6DADD", "#1A2126", "#566068", "#3A4C58", "#E5EAED"),
}


def write_palette(app, name):
    """Ghi bộ màu vào app. App tạo bằng bộ khung cũ không có file này thì giữ nguyên màu cũ."""
    path = Path(app) / "client/src/ui/palette.ts"
    if not path.is_file():
        return
    colors = {k: v for k, v in PALETTES[name or DEFAULT].items() if k != "label"}
    path.write_text("// Bộ màu của app. Factory sinh file này từ đặc tả.\nexport const palette = {\n"
                    + "".join(f"  {k}: {json.dumps(v)},\n" for k, v in colors.items()) + "};\n", encoding="utf-8", newline="\n")
