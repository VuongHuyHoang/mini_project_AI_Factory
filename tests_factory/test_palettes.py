import json

import pytest

from factory import cli, spec, workspace
from factory.analyst import build_prompt
from factory.palettes import DEFAULT, PALETTES, write_palette
from tests_factory.test_factory_cli import factory, new  # noqa: F401


def light(color):
    parts = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    high, low = sorted((light(a), light(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("name", PALETTES)
def test_chu_doc_duoc(name):
    p, white = PALETTES[name], "#FFFFFF"
    pairs = [(p["text"], p["page"]), (p["text"], white), (p["text"], p["accentSoft"]), (p["muted"], white), (p["muted"], p["page"]), (p["muted"], p["accentSoft"]),
             (p["accent"], white), (p["accent"], p["page"]), (p["accent"], p["accentSoft"]), ("#B3261E", white), ("#B3261E", "#FBEAE8")]
    assert min(contrast(a, b) for a, b in pairs) >= 4.5


def test_schema_va_prompt_co_du_cac_bo_mau():
    schema = json.loads(spec.SCHEMA.read_text(encoding="utf-8"))
    assert schema["properties"]["color"]["enum"] == list(PALETTES) and all(f"`{name}`" in build_prompt("x") for name in PALETTES)


def test_ghi_mau_vao_app(tmp_path):
    write_palette(tmp_path, "cam")  # app cũ không có palette.ts
    assert not list(tmp_path.iterdir())
    path = tmp_path / "client/src/ui/palette.ts"
    path.parent.mkdir(parents=True)
    path.write_text("cũ", encoding="utf-8")
    write_palette(tmp_path, "cam")
    assert PALETTES["cam"]["accent"] in path.read_text(encoding="utf-8") and "label" not in path.read_text(encoding="utf-8")
    write_palette(tmp_path, None)
    assert path.read_bytes() == (workspace.TEMPLATE / "client/src/ui/palette.ts").read_bytes(), DEFAULT


def test_doi_mau_khi_dang_duyet(factory):  # noqa: F811
    run = new(factory)[2]
    assert "Màu của app: Xanh lá" in spec.describe(run.spec())
    code, out = factory("color", run.id, "tim")
    changed = factory.runs()[0]
    assert code == 0 and "Tím" in out and changed.spec()["color"] == "tim" and changed.data["spec_version"] == 2
    assert changed.data["calls"] == run.data["calls"] and changed.todo() == run.todo()
    assert cli.audit.read(changed)[-1]["decision"] == "tim"
    changed.set("building")
    assert factory("color", run.id, "cam")[0] == 2
    with pytest.raises(SystemExit):
        factory("color", run.id, "hong")
