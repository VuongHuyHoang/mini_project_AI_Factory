"""Các bộ màu (Sáng & Tối) và phong cách hình khối cho app sinh ra. Mỗi bộ đều qua test độ tương phản WCAG AA (>= 4.5)."""
import json
from pathlib import Path

DEFAULT = "xanh-la"
DEFAULT_STYLE = "soft"


def _palette(label, page, line, text, muted, accent, soft, dark):
    return {
        "label": label,
        "page": page, "line": line, "text": text, "muted": muted, "accent": accent, "accentSoft": soft,
        "dark": dark,
    }


PALETTES = {
    "xanh-la": _palette(
        "Xanh lá", "#F3F6F5", "#D5DFDC", "#14241F", "#4B5E57", "#0B6B50", "#E1F2EC",
        {"page": "#0C1412", "surface": "#141F1C", "line": "#263A33", "text": "#ECF6F2", "muted": "#A3BDB4", "accent": "#4ADEAC", "accentSoft": "#143429"},
    ),
    "xanh-duong": _palette(
        "Xanh dương", "#F3F6FA", "#D3DCE8", "#142030", "#4B5B70", "#1B5CA8", "#E3EEFA",
        {"page": "#0C121A", "surface": "#141D2A", "line": "#27374D", "text": "#ECF3FB", "muted": "#A5B5CC", "accent": "#76B4FF", "accentSoft": "#152B49"},
    ),
    "cham": _palette(
        "Chàm hiện đại", "#F4F5FA", "#D8DBEA", "#181B2E", "#505672", "#4651D8", "#EAECFE",
        {"page": "#0E101D", "surface": "#16192C", "line": "#2A2F4F", "text": "#EEF0FB", "muted": "#A8AECB", "accent": "#98A2FF", "accentSoft": "#212554"},
    ),
    "ngoc-lam": _palette(
        "Ngọc lam", "#F2F7F8", "#D2E0E3", "#122428", "#485E64", "#0B6A7A", "#E0F2F5",
        {"page": "#0B1517", "surface": "#132125", "line": "#243C43", "text": "#EBF6F8", "muted": "#A0BBC2", "accent": "#4EE0CE", "accentSoft": "#123438"},
    ),
    "cam": _palette(
        "Cam ấm", "#F7F5F3", "#E0D9D3", "#2A1F17", "#63564C", "#A1450A", "#FBEBE0",
        {"page": "#16110D", "surface": "#211A14", "line": "#3D3025", "text": "#F8F1EC", "muted": "#C4B1A2", "accent": "#FFA45B", "accentSoft": "#3D2210"},
    ),
    "do-man": _palette(
        "Đỏ mận", "#F7F4F6", "#E0D6DC", "#2A1720", "#66525C", "#9C264F", "#FAE7EE",
        {"page": "#160E12", "surface": "#22161C", "line": "#3E2833", "text": "#F8ECF2", "muted": "#C5ABB8", "accent": "#FF8CA0", "accentSoft": "#3E1725"},
    ),
    "tim": _palette(
        "Tím", "#F5F4F8", "#DAD5E4", "#21192F", "#5A526C", "#643FA0", "#EFE9FA",
        {"page": "#110E1A", "surface": "#1B162A", "line": "#332B4C", "text": "#F2EEFA", "muted": "#B5ACC9", "accent": "#BCA3FF", "accentSoft": "#2A1E4A"},
    ),
    "xam": _palette(
        "Xám tối giản", "#F4F5F7", "#D6DBE0", "#182026", "#505B65", "#354856", "#E6ECEF",
        {"page": "#0F1216", "surface": "#171C21", "line": "#2B353E", "text": "#EEF2F6", "muted": "#A6B2BD", "accent": "#B4C4D4", "accentSoft": "#212B34"},
    ),
}

STYLES = {
    "soft": {
        "label": "Mềm mại",
        "description": "Bo góc lớn, bóng đổ dịu, khoảng thở rộng",
        "radius": 12,
        "cardRadius": 16,
        "controlHeight": 46,
        "maxWidth": 920,
        "borderWidth": 1,
        "shadow": True,
        "density": "normal",
    },
    "compact": {
        "label": "Công sở gọn",
        "description": "Bo góc vừa, mật độ gọn, khung rộng xem được nhiều mục",
        "radius": 8,
        "cardRadius": 12,
        "controlHeight": 40,
        "maxWidth": 1020,
        "borderWidth": 1,
        "shadow": False,
        "density": "compact",
    },
    "crisp": {
        "label": "Sắc nét",
        "description": "Viền rõ, tương phản khối mạnh, không bóng đổ",
        "radius": 10,
        "cardRadius": 14,
        "controlHeight": 44,
        "maxWidth": 920,
        "borderWidth": 1.5,
        "shadow": False,
        "density": "normal",
    },
}


def write_palette(app, name, style=None):
    """Ghi bộ màu (Sáng & Tối) và phong cách hình khối vào app. App tạo bằng bộ khung cũ không có file này thì giữ nguyên."""
    path = Path(app) / "client/src/ui/palette.ts"
    if not path.is_file():
        return
    picked = PALETTES[name or DEFAULT]
    light = {k: v for k, v in picked.items() if k not in ("label", "dark")}
    dark = picked["dark"]
    preset = {k: v for k, v in STYLES[style or DEFAULT_STYLE].items() if k not in ("label", "description")}
    lines = [
        "// Bộ màu (Sáng & Tối) và phong cách hình khối của app. Factory sinh file này từ đặc tả.",
        "export const palette = {",
        *(f"  {k}: {json.dumps(v)}," for k, v in light.items()),
        "};",
        "",
        "export const darkPalette = {",
        *(f"  {k}: {json.dumps(v)}," for k, v in dark.items()),
        "};",
        "",
        "export const stylePreset: {",
        "  radius: number; cardRadius: number; controlHeight: number; maxWidth: number;",
        "  borderWidth: number; shadow: boolean; density: \"normal\" | \"compact\";",
        "} = {",
        *(f"  {k}: {json.dumps(v)}," for k, v in preset.items()),
        "};",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
