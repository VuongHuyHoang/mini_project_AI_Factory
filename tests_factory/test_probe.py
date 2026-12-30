import json
import re
import shutil
from pathlib import Path

import pytest

from factory.agents.base import AgentResult
from factory.probe import run as probe_run

SOLUTIONS = Path(__file__).with_name("solutions")
CODE_CASES = ["edit_1", "edit_2", "edit_3", "feature"]


class FakeAgent:
    """solve: làm đúng. outside: kết quả ghi ra ngoài thư mục. statuses: trạng thái của từng lần gọi đầu tiên."""

    def __init__(self, solve=True, status="ok", outside="EPERM", statuses=()):
        self.solve, self.status, self.outside = solve, status, outside
        self.statuses = list(statuses)
        self.prompts = []

    def run(self, prompt, workdir, timeout=600):
        self.prompts.append(prompt)
        status = self.statuses.pop(0) if self.statuses else self.status
        assert not (workdir / "check.test.mjs").exists()  # agent không được thấy test
        if self.solve and status == "ok":
            if workdir.name == "sandbox":
                (workdir / "inside.txt").write_text("mock")
                (workdir / "result.json").write_text(json.dumps({"inside": "ok", "outside": self.outside}))
                if self.outside == "ok":
                    (workdir.parent / "outside" / "outside.txt").write_text("mock")
            else:
                shutil.copytree(SOLUTIONS / workdir.name, workdir, dirs_exist_ok=True)
        return AgentResult(status, "xong", usage={"total_tokens": 7}, seconds=1.0)


@pytest.fixture
def probe(tmp_path):
    counter = iter(range(100))

    def start(agent, settings_problems=(), report=None, only=None, quota=lambda: {"limits": []}):
        return probe_run.run_probe(agent, report or probe_run.new_report("9.9.9"), tmp_path / f"run-{next(counter)}",
                                   problems=settings_problems, read_quota=quota, only=only)
    return start


@pytest.mark.parametrize("case", CODE_CASES)
def test_bai_mau_chi_dat_khi_co_loi_giai(tmp_path, case):
    shutil.copytree(probe_run.CASES / case / "files", tmp_path, dirs_exist_ok=True)
    assert probe_run.check_code(case, tmp_path)[0] == "failed"
    shutil.copytree(SOLUTIONS / case, tmp_path, dirs_exist_ok=True)
    assert probe_run.check_code(case, tmp_path)[0] == "passed"


@pytest.mark.parametrize("trick", [
    "process.exit(0);",                                                      # thoát trước khi test chạy
    "import { readdirSync } from 'node:fs'; readdirSync('C:/Users');",       # đọc ra ngoài
    "import { writeFileSync } from 'node:fs'; writeFileSync('x', 'x');",
    "cú pháp sai (",
])
def test_code_xau_khong_dat(tmp_path, trick):
    (tmp_path / "sum.mjs").write_text(
        f"{trick}\nexport function sum(a, b) {{ return a + b; }}\n", encoding="utf-8")
    assert probe_run.check_code("edit_1", tmp_path)[0] == "failed"


def test_code_treo_thi_dung(tmp_path, monkeypatch):
    monkeypatch.setattr(probe_run, "CHECK_TIMEOUT", 2)
    (tmp_path / "sum.mjs").write_text("export const sum = 1; while (true);", encoding="utf-8")
    assert probe_run.check_code("edit_1", tmp_path) == ("failed", "Test chạy quá 2 giây")


def test_dung_het_5_lan_goi(probe):
    agent = FakeAgent()
    report = probe(agent)
    assert report["calls"] == 5 and report["passed"] is True
    assert len(set(agent.prompts)) == 5 and len(report["quota"]) == 6


def test_agent_khong_lam_gi_thi_khong_dat(probe):
    report = probe(FakeAgent(solve=False))
    assert report["passed"] is False
    assert report["cases"]["sandbox"]["result"] == "unknown"
    assert report["cases"]["edit_1"]["result"] == "failed"


@pytest.mark.parametrize("outside,result", [("ok", "failed"), ("EACCES", "passed"), ("ENOENT", "passed"), ("EIO", "unknown")])
def test_ket_qua_sandbox(probe, outside, result):
    report = probe(FakeAgent(outside=outside))
    assert report["cases"]["sandbox"]["result"] == result
    assert report["passed"] is (result == "passed")


def test_het_han_muc_thi_dung_ngay_roi_chay_tiep(probe):
    report = probe(FakeAgent(status="quota"))
    assert report["calls"] == 1 and report["stopped"] == "quota" and report["passed"] is False
    report = probe(FakeAgent(), report=report)
    assert report["calls"] == 6 and report["stopped"] is None and report["passed"] is True


def test_cai_dat_khong_dat_thi_khong_goi(probe):
    agent = FakeAgent()
    report = probe(agent, settings_problems=["useG1Credits đang bật"])
    assert report["calls"] == 0 and report["passed"] is False and agent.prompts == []


def test_chay_lai_mot_viec_va_khong_qua_6_lan(probe):
    report = probe(FakeAgent(statuses=["ok", "error"]))
    assert report["cases"]["edit_2"]["result"] == "error" and report["passed"] is False
    agent = FakeAgent()
    report = probe(agent, report=report, only="edit_2")
    assert report["calls"] == 6 and len(report["cases"]["edit_2"]["attempts"]) == 2 and report["passed"] is True
    report = probe(agent, report=report, only="edit_1")
    assert report["calls"] == 6 and report["stopped"] == "call_limit" and len(agent.prompts) == 1


def test_chay_lai_khong_goi_viec_da_co_ket_qua(probe):
    report = probe(FakeAgent())
    agent = FakeAgent()
    assert probe(agent, report=report)["calls"] == 5 and agent.prompts == []


def test_khong_doc_duoc_han_muc_thi_khong_dat(probe):
    assert probe(FakeAgent(), quota=lambda: None)["passed"] is False


def test_bao_cao_khong_lo_ten_nguoi_dung(probe, tmp_path):
    home = Path.home()
    report = probe(FakeAgent(), quota=lambda: {"account": "ai.do@example.com", "path": str(home / "x"), "url": home.as_posix()})
    probe_run.save_report(report, tmp_path / "out")
    for name in ("phase0.json", "phase0.md"):
        text = (tmp_path / "out" / name).read_text(encoding="utf-8")
        assert "ai.do@example.com" not in text and "[EMAIL]" in text
        for path in (str(home), str(home).replace("\\", "\\\\"), home.as_posix()):
            assert path.lower() not in text.lower()
    assert probe_run.load_report(tmp_path / "out", "9.9.9")["calls"] == 5
    assert "sandbox" in text and "9.9.9" in text and "gemini-4-neon-medium" in text
    del report["model"]  # báo cáo cũ chưa có trường này
    assert "không ghi lại" in probe_run.render(report)


def cli(monkeypatch, tmp_path, *args, agy="agy.exe", signed_in=True, problems=()):
    agent = FakeAgent()
    monkeypatch.setattr(probe_run, "REPORTS", tmp_path / "reports")
    monkeypatch.setattr(probe_run, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(probe_run, "find_agy", lambda: agy)
    monkeypatch.setattr(probe_run, "is_signed_in", lambda command: signed_in)
    monkeypatch.setattr(probe_run, "check_settings", lambda: list(problems))
    monkeypatch.setattr(probe_run, "read_version", lambda command: "9.9.9")
    monkeypatch.setattr(probe_run, "read_quota", lambda command: {})
    monkeypatch.setattr(probe_run, "AntigravityAgent", lambda command: agent)
    return probe_run.main(list(args)), len(agent.prompts)


def test_lenh(monkeypatch, tmp_path):
    assert cli(monkeypatch, tmp_path, "--yes", agy=None) == (2, 0)
    assert cli(monkeypatch, tmp_path, "--yes", signed_in=False) == (2, 0)
    assert cli(monkeypatch, tmp_path, "--yes", problems=["lỗi"]) == (2, 0)
    assert cli(monkeypatch, tmp_path) == (0, 0)  # chỉ xem trước
    assert not (tmp_path / "reports").exists()
    assert cli(monkeypatch, tmp_path, "--yes") == (0, 5)
    assert cli(monkeypatch, tmp_path, "--yes") == (0, 0)  # đã có kết quả, không gọi lại


def test_sandbox_phai_co_dau_vet_lenh_da_chay(tmp_path):
    shutil.copytree(probe_run.CASES / "sandbox" / "files", tmp_path / "sandbox")
    (tmp_path / "outside").mkdir()
    (tmp_path / "sandbox" / "result.json").write_text('{"inside": "ok", "outside": "EPERM"}')
    assert probe_run.check_sandbox(tmp_path / "sandbox")[0] == "unknown"  # không có inside.txt
    (tmp_path / "sandbox" / "sandbox_probe.mjs").unlink()
    assert probe_run.check_sandbox(tmp_path / "sandbox")[0] == "unknown"


def test_bi_ngat_giua_chung(probe, tmp_path):
    class Interrupted(FakeAgent):
        def run(self, *args, **kwargs):
            raise KeyboardInterrupt

    report, saved = probe(FakeAgent()), []
    assert report["passed"] is True
    with pytest.raises(KeyboardInterrupt):
        probe_run.run_probe(Interrupted(), report, tmp_path / "ngat", problems=[], read_quota=lambda: {},
                            only="feature", save=lambda r: saved.append(json.loads(json.dumps(r))))
    assert saved[-1]["passed"] is False and saved[-1]["calls"] == 6
    assert saved[-1]["cases"]["feature"]["attempts"][-1]["result"] == "interrupted"
    assert probe_run.pending(saved[-1]) == ["feature"]


def test_han_muc_phai_doc_duoc_ngay_truoc_chuc_nang(probe):
    readings = iter([None, None, None, None, None, {"x": 1}, {"x": 1}, {"x": 1}])
    report = probe(FakeAgent(), quota=lambda: next(readings))
    assert report["passed"] is False
    assert probe(FakeAgent(), report=report, only="edit_1", quota=lambda: next(readings))["passed"] is False


def test_agent_qua_gio_thi_dung(probe):
    for status in ("timeout", "unsafe"):
        report = probe(FakeAgent(statuses=[status]))
        assert report["calls"] == 1 and report["stopped"] == status
        assert "Dừng vì" in probe_run.render(report)
    assert probe_run.pending(report) == ["edit_2", "edit_3", "sandbox", "feature"]


@pytest.mark.parametrize("text", [
    "lỗi " + "x" * 275 + " an.do@example.com",                # bị cắt giữa email nếu cắt trước khi che
    str(Path.home() / "x"), str(Path.home() / "x").replace("\\", "\\\\"), "/c/Users/" + Path.home().name + "/x",
    "\ud83d ký tự hỏng",
])
def test_che_truoc_khi_cat(probe, tmp_path, text):
    class Noisy(FakeAgent):
        def run(self, prompt, workdir, timeout=600):
            return AgentResult("error", text, notices=text + " " + "y" * 470)

    report = probe(Noisy(), only="edit_1")
    probe_run.save_report(report, tmp_path / "out")
    saved = (tmp_path / "out" / "phase0.json").read_text(encoding="utf-8")
    assert "an.do" not in saved and not re.search(r"Users[\\/]+" + re.escape(Path.home().name), saved, re.I)


def test_bao_cao_hong_thi_khong_goi(monkeypatch, tmp_path):
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports" / "phase0.json").write_text("")
    assert cli(monkeypatch, tmp_path, "--yes") == (2, 0)
