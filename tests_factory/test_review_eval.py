import json

import pytest

from factory import review_eval
from tests_factory.test_reviewer import Runner

CASES = {name: review_eval.load(name) for name in review_eval.SETS}


@pytest.mark.parametrize("name", review_eval.SETS)
def test_moi_bo_co_5_loi_va_mot_ban_sach(name):
    cases = CASES[name]
    assert len(cases) == 6 and cases[-1].id == "sach" and cases[-1].files == review_eval.clean_files()
    for case in cases[:-1]:
        assert case.at in case.files[case.file].splitlines()[case.line - 1], case.id
        assert case.files != review_eval.clean_files() and case.kinds


def found(case, **change):
    line = case.files[case.file].splitlines()[case.line - 1].strip()
    return {"severity": "high", "kind": case.kinds[0], "file": case.file, "line": case.line, "quote": line, "problem": "p", "suggestion": "s"} | change


def test_cach_cham():
    case = CASES["bo_a"][0]
    good = found(case)
    assert review_eval.hits(case, [good, good]) == [good, good]
    other = "missing"
    assert other not in case.kinds
    for change in ({"line": case.line + 6}, {"kind": other}, {"file": "khac.ts"}):
        assert review_eval.hits(case, [good | change]) == []
    assert review_eval.hits(case, [good | {"line": case.line + 5}])


def test_chay_va_bao_cao(tmp_path):
    replies = [[found(c), found(c)] if i < 3 else [] for i, c in enumerate(CASES["bo_b"][:-1])]
    clean = {"severity": "low", "kind": "ux", "file": "api/src/features/tasks.ts", "line": 1, "quote": "Quản lý công việc", "problem": "p", "suggestion": "s"}
    runner = Runner(*replies, [clean])
    report = review_eval.evaluate("bo_b", [runner], tmp_path)
    text = (tmp_path / f"review-bo-b-{review_eval.reviewer.PROMPT[9:]}-gemini.md").read_text(encoding="utf-8")
    assert report["found"] == 3 and report["false_alarms"] == 1 and len(runner.prompts) == 6 and report["calls"] == 6
    assert "3/5" in text and "gemini-x" in text
    assert all("cài" not in p.split("<code>")[1] for p in runner.prompts)


def test_khong_goi_duoc_thi_khong_tinh_la_bo_sot(tmp_path):
    from src.runner.base import RunnerError
    runner = Runner(*[RunnerError("HTTP 429")] * 6)
    report = review_eval.evaluate("bo_b", [runner], tmp_path)
    assert report["not_reviewed"] == 6 and "chưa đủ" in next(tmp_path.glob("*.md")).read_text(encoding="utf-8")


def test_can_yes(monkeypatch, capsys):
    monkeypatch.setattr(review_eval, "analyst_runners", lambda agent: pytest.fail("không được gọi model"))
    assert review_eval.main(["bo_a", "--tool", "groq"]) == 0
    out = capsys.readouterr().out
    assert "12" in out and "groq" in out and "gemini" not in out.lower()
