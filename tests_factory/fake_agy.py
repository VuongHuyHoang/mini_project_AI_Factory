"""agy giả để test mà không cần tài khoản. Chọn tình huống bằng biến FAKE_AGY."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
scenario = os.environ.get("FAKE_AGY", "ok")


def reply(status, code=0, **fields):
    print(json.dumps({"conversation_id": "x", "status": status, **fields}, ensure_ascii=False))
    sys.exit(code)


if sys.argv[1:] == ["login", "--status"]:
    sys.exit(0 if scenario == "ok" else 1)
if sys.argv[1:] == ["--version"]:
    print("9.9.9")
    sys.exit(0)
if sys.argv[1:] == ["usage", "--json"] and scenario == "ok":
    print('{"limits": []}')
    sys.exit(0)

if scenario == "hang":
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    Path("child.pid").write_text(str(child.pid))
    time.sleep(60)
elif scenario in ("orphan", "orphan_hang"):
    # Tiến trình trung gian thoát ngay, để lại tiến trình cháu vẫn giữ stdout.
    subprocess.run([sys.executable, "-c", "import subprocess, sys; from pathlib import Path\n"
                    "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
                    "Path('child.pid').write_text(str(p.pid))"])
    if scenario == "orphan_hang":
        time.sleep(30)
    reply("SUCCESS", response="xong")
elif scenario == "odd":
    reply("SUCCESS", response={"a": 1}, usage="nhiều")
elif scenario == "not_json":
    print("không phải JSON")
elif scenario == "error":
    reply("ERROR", 1, error="lỗi mạng")
elif scenario == "exit0_error":
    reply("ERROR", 0, error="bị từ chối quyền")
elif scenario == "quota":
    print("Individual quota reached", file=sys.stderr)
    reply("ERROR", 1, error="429")
elif scenario == "no_response":
    reply("SUCCESS")
else:
    seen = {"argv": sys.argv[1:], "cwd": os.getcwd(), "env": sorted(os.environ)}
    print("ghi chú tiếng Việt", file=sys.stderr)
    reply("SUCCESS", response=json.dumps(seen, ensure_ascii=False), usage={"total_tokens": 10})
