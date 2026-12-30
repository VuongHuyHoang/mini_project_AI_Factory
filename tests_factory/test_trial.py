import json
import shutil
from pathlib import Path

import pytest

from factory import workspace
from factory.agents.base import AgentResult
from factory.checks import Check
from factory.trial import run as trial

SOLUTION = Path(__file__).with_name("solutions") / "tasks"
GOOD = [Check("api_tests", True, 1.0, ""), Check("e2e", True, 1.0, "")]
E2E_LOG = "Error: cần thấy nút\n\n  12 |   await page.goto('/bi-mat');\n> 13 |   await bai_an();\n     |         ^\n    at hidden.spec.ts:13"
BAD = [Check("api_tests", False, 1.0, f"lỗi ở {Path.home()}\\app: cần 404\nThoát với mã 1")]


class FakeAgent:
    def __init__(self, *statuses, solve=True, extra=()):
        self.statuses, self.solve, self.extra, self.prompts = list(statuses), solve, extra, []

    def run(self, prompt, workdir, timeout=600):
        self.prompts.append(prompt)
        for file in Path(workdir).parent.rglob("*"):
            if file.is_file() and "node_modules" not in file.parts:
                assert not file.name.startswith("hidden.") and b"bai_an" not in file.read_bytes(), file
        if self.solve:
            shutil.copytree(SOLUTION, workdir, dirs_exist_ok=True)
        for name in self.extra:
            (Path(workdir) / name).write_text("agent sửa", encoding="utf-8")
        status = self.statuses.pop(0) if self.statuses else "ok"
        return AgentResult(status, "xong", "", {"total_tokens": 7}, 1.5)


@pytest.fixture
def run(tmp_path, monkeypatch):
    seen = []

    def go(agent, *results, report=None, base=GOOD):
        queue = [base, *results]

        def checks(app, feature=None):
            seen.append((feature, sorted(p.relative_to(app).as_posix() for p in Path(app).rglob("hidden.*"))))
            if feature:  # Playwright để lại mã nguồn của test khi lỗi
                (app / "e2e/test-results/a").mkdir(parents=True)
                (app / "e2e/test-results/a/error-context.md").write_text("bai_an", encoding="utf-8")
                app.with_name("app-logs").mkdir(exist_ok=True)
                (app.with_name("app-logs") / "e2e.log").write_text(E2E_LOG, encoding="utf-8")
            return queue.pop(0)

        monkeypatch.setattr(trial, "run_checks", checks)
        report = report or trial.new_report("9.9.9")
        saved = []
        trial.run_trial(agent, report, tmp_path / f"lan-{len(list(tmp_path.iterdir()))}", read_quota=lambda: {"q": 1},
                        save=lambda r: saved.append(json.loads(json.dumps(r))))
        return report, saved
    go.seen = seen
    return go


def test_dat_ngay_lan_dau_thi_chi_goi_mot_lan(run):
    agent = FakeAgent()
    report, saved = run(agent, GOOD)
    assert report["passed"] and report["calls"] == len(agent.prompts) == 1
    assert run.seen == [(None, []), ("tasks", ["api/test/hidden.test.ts", "e2e/hidden.spec.ts"])]
    assert saved[0]["calls"] == 1 and saved[0]["rounds"][0]["agent"] == "interrupted"  # ghi trước khi gọi
    assert [q["after"] for q in report["quota"]] == ["start", "call_1"]


def test_loi_thi_gui_lai_log_va_sua(run):
    agent = FakeAgent()
    report, _ = run(agent, BAD, GOOD)
    assert report["passed"] and report["calls"] == 2
    assert "cần 404" in agent.prompts[1] and "api_tests" in agent.prompts[1] and "HUONG_DAN_AGENT.md" in agent.prompts[1]
    assert str(Path.home()) not in agent.prompts[1]


def test_toi_da_3_lan_goi_ke_ca_khi_chay_lai(run):
    agent = FakeAgent()
    report, _ = run(agent, BAD, BAD, BAD)
    assert report["calls"] == 3 and not report["passed"] and report["stopped"] == "call_limit"
    run(agent, report=report)
    assert len(agent.prompts) == 3


def test_sua_file_bi_khoa_thi_khoi_phuc_va_ghi_lai(run, tmp_path):
    report, _ = run(FakeAgent(extra=("api/src/auth.ts", "ghi-chu.txt")), GOOD)
    assert report["rounds"][0]["locked"] == ["api/src/auth.ts", "ghi-chu.txt"]
    app = next(tmp_path.glob("lan-*/app"))
    assert (app / "api/src/auth.ts").read_bytes() == (workspace.TEMPLATE / "api/src/auth.ts").read_bytes()


def test_thieu_file_bat_buoc_thi_khong_dat(run):
    report, _ = run(FakeAgent(solve=False), GOOD, GOOD, GOOD)
    first = report["rounds"][0]
    assert not first["passed"] and first["checks"][0]["name"] == "files"
    assert "api/test/tasks.test.ts" in first["detail"]


@pytest.mark.parametrize("status", ["quota", "error", "unsafe"])
def test_agent_loi_thi_dung(run, status):
    agent = FakeAgent(status)
    report, _ = run(agent)
    assert report["stopped"] == status and len(agent.prompts) == 1 and not report["passed"]


def test_qua_gio_van_kiem_tra_nhung_khong_goi_tiep(run):
    agent = FakeAgent("timeout")
    report, _ = run(agent, BAD)
    assert report["stopped"] == "timeout" and report["rounds"][0]["checks"] and len(agent.prompts) == 1


def test_bo_khung_hong_thi_khong_goi_agent(run):
    agent = FakeAgent()
    report, _ = run(agent, base=BAD)
    assert report["stopped"] == "template" and report["calls"] == 0 and agent.prompts == []


def test_bao_cao(run, tmp_path):
    report, _ = run(FakeAgent(), BAD, GOOD)
    trial.save(report, tmp_path / "out")
    text = (tmp_path / "out" / "phase1.md").read_text(encoding="utf-8")
    assert "gemini-4-neon-medium" in text and "**Đạt**" in text and "2/3" in text
    assert str(Path.home()) not in text and Path.home().name not in (tmp_path / "out" / "phase1.json").read_text(encoding="utf-8")


def cli(monkeypatch, tmp_path, *args, command=("agy",)):
    agent = FakeAgent()
    monkeypatch.setattr(trial, "REPORTS", tmp_path / "reports")
    monkeypatch.setattr(trial, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(trial, "ready", lambda: list(command) if command else None)
    monkeypatch.setattr(trial, "read_version", lambda command: "9.9.9")
    monkeypatch.setattr(trial, "read_quota", lambda command: {})
    monkeypatch.setattr(trial, "AntigravityAgent", lambda command: agent)
    monkeypatch.setattr(trial, "run_checks", lambda app, feature=None: GOOD)
    return trial.main(list(args)), len(agent.prompts)


def test_lenh(monkeypatch, tmp_path):
    assert cli(monkeypatch, tmp_path, "--yes", command=None) == (2, 0)
    assert cli(monkeypatch, tmp_path) == (0, 0)  # chỉ xem trước
    assert cli(monkeypatch, tmp_path, "--yes") == (0, 1)
    assert cli(monkeypatch, tmp_path, "--yes") == (0, 0)  # đã đạt thì không gọi lại
    (tmp_path / "reports" / "phase1.json").write_text("hỏng", encoding="utf-8")
    assert cli(monkeypatch, tmp_path, "--yes") == (2, 0)


def test_khong_lo_ma_nguon_bai_an_khi_sua(run):
    agent = FakeAgent()
    run(agent, [Check("e2e", False, 1.0, E2E_LOG)], GOOD)
    assert "cần thấy nút" in agent.prompts[1] and "bai_an" not in agent.prompts[1] and "bi-mat" not in agent.prompts[1]


def test_hai_cua_so_cung_chay_thi_chi_mot_duoc_goi(monkeypatch, tmp_path):
    with trial.only_one(tmp_path / "runs"):
        assert cli(monkeypatch, tmp_path, "--yes") == (2, 0)
    assert cli(monkeypatch, tmp_path, "--yes") == (0, 1)
