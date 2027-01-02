"""agy giả để test mà không cần tài khoản. Chọn tình huống bằng biến FAKE_AGY. Hỗ trợ cả json và stream-json."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
scenario = os.environ.get("FAKE_AGY", "ok")
is_stream = "--output-format" in sys.argv and sys.argv[sys.argv.index("--output-format") + 1] == "stream-json"


def reply(status, code=0, **fields):
    print(json.dumps({"conversation_id": "x", "status": status, **fields}, ensure_ascii=False))
    sys.exit(code)


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False), flush=True)


if sys.argv[1:] == ["login", "--status"]:
    sys.exit(0 if scenario == "ok" else 1)
if sys.argv[1:] == ["--version"]:
    print("9.9.9")
    sys.exit(0)
if sys.argv[1:] == ["usage", "--json"] and scenario == "ok":
    print('{"limits": []}')
    sys.exit(0)

if is_stream:
    raw_in = sys.stdin.read()
    try:
        parsed_in = json.loads(raw_in.strip().splitlines()[0]) if raw_in.strip() else {}
    except ValueError:
        parsed_in = {}
    conv_id = "conv-resumed" if "--conversation" in sys.argv else "conv-001"
    if scenario == "stall":
        emit({"conversation_id": conv_id, "step_update": {"step_index": 1, "step_type": "tool", "tool_name": "read_file",
              "tool_info": {"parameters": {"Path": "HOP_DONG.md"}}, "state": "RUNNING"}})
        time.sleep(30)
    elif scenario == "quota":
        print("Rate limit exceeded for quota bucket", file=sys.stderr)
        emit({"event": "result", "conversation_id": conv_id, "result": {"status": "ERROR", "error": "Individual quota reached"}})
        sys.exit(1)
    elif scenario == "error":
        emit({"event": "result", "conversation_id": conv_id, "result": {"status": "ERROR", "error": "lỗi stream"}})
        sys.exit(1)
    else:
        emit({"conversation_id": conv_id, "step_update": {"step_index": 1, "step_type": "tool", "tool_name": "edit_file",
              "tool_info": {"parameters": {"Path": "api/src/features/tasks.ts"}}, "state": "RUNNING"}})
        emit({"conversation_id": conv_id, "step_update": {"step_index": 1, "step_type": "tool", "tool_name": "edit_file",
              "tool_info": {"parameters": {"Path": "api/src/features/tasks.ts"}}, "state": "DONE"}})
        payload = {"argv": sys.argv[1:], "cwd": os.getcwd(), "env": sorted(os.environ), "stdin": parsed_in}
        resp = json.dumps(payload, ensure_ascii=False)
        emit({"conversation_id": conv_id, "step_update": {"step_index": 2, "step_type": "agent_response", "text_delta": resp, "state": "DONE"}})
        emit({"event": "result", "conversation_id": conv_id, "result": {"status": "SUCCESS", "response": resp, "usage": {"total_tokens": 42}}})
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
