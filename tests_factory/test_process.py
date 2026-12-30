import os
import subprocess
import sys
import time

import pytest

from factory import process

# Tiến trình trung gian thoát ngay, để lại tiến trình cháu.
ORPHAN = ("import subprocess, sys; from pathlib import Path\n"
          "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
          "Path('child.pid').write_text(str(p.pid)); print('sẵn sàng')")


def pid_exists(pid):
    done = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True)
    return str(pid) in done.stdout


def test_run_them_bien_nhung_van_bo_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gia")
    code = "import os; print(os.environ.get('GEMINI_API_KEY'), os.environ.get('PORT'))"
    assert process.run([sys.executable, "-c", code], 20, env={"PORT": "5"}).stdout == "None 5\n"
    assert os.environ["GEMINI_API_KEY"] == "gia"


@pytest.mark.parametrize("fail", [False, True])
def test_background_dung_moi_tien_trinh(tmp_path, fail):
    log = tmp_path / "log.txt"
    try:
        with process.background([sys.executable, "-X", "utf8", "-c", ORPHAN], cwd=tmp_path, log=log):
            for _ in range(100):
                if log.exists() and "sẵn sàng" in log.read_text(encoding="utf-8"):
                    break
                time.sleep(0.1)
            child = int((tmp_path / "child.pid").read_text())
            assert pid_exists(child)
            if fail:
                raise RuntimeError
    except RuntimeError:
        assert fail
    time.sleep(0.3)
    assert not pid_exists(child)
