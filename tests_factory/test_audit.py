import json
from pathlib import Path

import jsonschema
import pytest

from factory import audit, state


@pytest.fixture
def run(tmp_path):
    return state.Run.create(tmp_path, "mock", "App bí mật của tôi")


def lines(run):
    return [json.loads(x) for x in (run.folder / "audit.jsonl").read_text(encoding="utf-8").splitlines()]


def test_moi_lan_ghi_mot_dong(run):
    audit.write(run, "coder", feature="tasks", tool="mock", model="mock", attempt=1, status="ok", seconds=1.5)
    audit.write(run, "accept", decision="accepted")
    first, second = lines(run)
    assert first["run_id"] == run.id and first["agent"] == "mock" and first["feature"] == "tasks" and first["checks"] is None
    assert second["decision"] == "accepted" and first.keys() == second.keys()


def test_sai_schema_thi_bao_loi_va_khong_ghi(run):
    with pytest.raises(jsonschema.ValidationError):
        audit.write(run, "khong-co")
    with pytest.raises(jsonschema.ValidationError):
        audit.write(run, "coder", la="x")
    assert not (run.folder / "audit.jsonl").exists()


def test_khong_ghi_thong_tin_ca_nhan(run):
    audit.write(run, "checks", reason=f"lỗi ở {Path.home()}\\x của an@congty.vn " + "a" * 900)
    [line] = lines(run)
    assert str(Path.home()) not in line["reason"] and "congty" not in line["reason"] and len(line["reason"]) <= 500
