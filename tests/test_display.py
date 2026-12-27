import io
import json
import time

import pytest

from src import display
from src.cli import main
from src.runner.mock_client import MockRunner

REQUEST = ["generate", "--request", "Viết hàm tính discount"]


@pytest.mark.parametrize("args, expected", [
    (REQUEST, "ACCEPT"),
    ([*REQUEST, "--scenario", "wrong_logic"], "FIX"),
    ([*REQUEST, "--scenario", "bad_json"], "REJECT"),
    (["generate", "--request", "mật khẩu: Demo12345"], "KHÔNG"),
    (["deploy", "--request", "x"], "input không hợp lệ"),
])
def test_readable_output(tmp_path, capsys, args, expected):
    assert main([*args, "--log", str(tmp_path / "a.jsonl")]) == 0
    text = capsys.readouterr().out
    assert expected in text
    assert "\\n" not in text and "\033" not in text  # code xuống dòng thật, không có mã màu khi ghi ra file


def test_json_option(tmp_path, capsys):
    main([*REQUEST, "--json", "--log", str(tmp_path / "a.jsonl")])
    data = json.loads(capsys.readouterr().out)
    assert data["result"]["decision"] == "Accept" and "def calculate_discount" in data["output"]["code"]


def test_model_cannot_control_terminal(capsys):
    display.show_output({"summary": "a\033[2Jb", "code": "x = 1\033[31m\n\ty = 2", "issues": [
        {"severity": "high", "description": "c\x07d"}]})
    text = capsys.readouterr().out
    assert "\033" not in text and "\x07" not in text and "\n\ty = 2" in text


def steps(tmp_path, capsys, *args):
    main([*args, "--log", str(tmp_path / "a.jsonl")])
    return capsys.readouterr().err.splitlines()


def test_progress_shows_every_step(tmp_path, capsys):
    lines = steps(tmp_path, capsys, *REQUEST)
    names = ["Kiểm tra input", "Phân loại", "Tạo prompt", "Gọi model", "Kiểm tra JSON", "Kiểm tra code", "Ghi audit log"]
    assert len(lines) == len(names)
    assert all(line.startswith("✓") and name in line for line, name in zip(lines, names))


def test_progress_marks_where_it_stopped(tmp_path, capsys):
    lines = steps(tmp_path, capsys, "generate", "--request", "mật khẩu: Demo12345")
    assert [line[0] for line in lines] == ["✓", "✗", "✓"] and "Phân loại" in lines[1]


def test_progress_shows_retries(tmp_path, capsys):
    lines = steps(tmp_path, capsys, *REQUEST, "--scenario", "bad_json")
    assert sum("Gọi model" in line for line in lines) == 3
    assert sum(line.startswith("✗ Kiểm tra JSON") for line in lines) == 3


def test_live_progress_stops_after_error(monkeypatch):
    class Terminal(io.StringIO):
        def isatty(self):
            return True
    screen = Terminal()
    monkeypatch.setattr("sys.stderr", screen)
    with pytest.raises(RuntimeError):
        with display.Progress() as progress:
            progress.step("Gọi model")
            time.sleep(0.15)
            raise RuntimeError
    assert not progress.thread.is_alive()
    assert "⠋ Gọi model" in screen.getvalue() and "✗ Gọi model" in screen.getvalue()


def test_result_ends_with_centered_line(tmp_path, capsys):
    main([*REQUEST, "--log", str(tmp_path / "a.jsonl")])
    rule, end = capsys.readouterr().out.splitlines()[-2:]
    left = len(end) - len(end.lstrip())
    right = len(rule) - len(end)
    assert set(rule) == {"─"} and "KẾT THÚC" in end and abs(left - right) <= 1


@pytest.mark.parametrize("args, expected", [
    (["review", "--request", "x", "--code", "khong_co.py"], "Không tìm thấy file code: khong_co.py"),
    (["review", "--request", "x", "--code", "samples"], "không phải là file"),
    ([], "Chưa nhập loại yêu cầu"),
    (["generate", "--tool", "claude"], "--tool không nhận giá trị 'claude'"),
    (["generate", "--request"], "--request chưa có giá trị"),
    (["evaluate", "--prompt", "moi"], "--prompt phải là số nguyên"),
    (["generate", "--request", "Viết", "hàm"], "Không hiểu phần: hàm"),
    ([*REQUEST, "--prompt-version", "generate_v9"], "Không có template generate_v9"),
])
def test_errors_use_same_layout(tmp_path, capsys, args, expected):
    log = tmp_path / "a.jsonl"
    with pytest.raises(SystemExit) as stopped:
        main([*args, "--log", str(log)] if args else [])
    out, err = capsys.readouterr()
    assert stopped.value.code == 2 and out == "" and not log.exists()
    assert expected in err and "Cách sửa" in err and "usage:" not in err
    assert "KẾT THÚC" in err.splitlines()[-1]


def test_code_file_not_utf8(tmp_path, capsys):
    path = tmp_path / "a.py"
    path.write_bytes(b"\xff\xfe\x00")
    with pytest.raises(SystemExit):
        main(["review", "--request", "x", "--code", str(path)])
    assert "UTF-8" in capsys.readouterr().err


def run(tmp_path, capsys, *args):
    log = tmp_path / "a.jsonl"
    main([*args, "--log", str(log)])
    return capsys.readouterr().out, log.read_text(encoding="utf-8")


def test_shows_request_after_redaction(tmp_path, capsys):
    out, log = run(tmp_path, capsys, "generate", "--request", "Viết hàm tính discount cho khách hàng: Trần Thị Lan")
    assert "YÊU CẦU GỬI TỚI MODEL" in out and "khách hàng: [CUSTOMER_NAME]" in out
    assert "Trần Thị Lan" not in out + log
    assert "[CUSTOMER_NAME]" not in log and "Viết hàm" not in log  # nội dung yêu cầu không vào log


@pytest.mark.parametrize("extra", [[], ["--show-prompt"], ["--json", "--show-prompt"]])
def test_blocked_shows_nothing_from_request(tmp_path, capsys, extra):
    out, _ = run(tmp_path, capsys, "generate", "--request", "Viết hàm login, mật khẩu: Demo12345", *extra)
    assert "Demo12345" not in out and "login" not in out and "# Role" not in out
    assert "--json" in extra or "Không gửi gì tới model" in out


def test_shows_how_many_values_masked_in_code(tmp_path, capsys):
    code = tmp_path / "x.py"
    code.write_text("# lan@example.com, binh@example.com, [EMAIL]\nx = 1\n", encoding="utf-8")
    out, _ = run(tmp_path, capsys, "debug", "--request", "Sửa giúp", "--code", str(code))
    assert "Kèm code: 2 dòng, đã che 2 chỗ" in out


def test_show_prompt_is_exactly_what_model_receives(tmp_path, capsys, monkeypatch):
    sent = []
    generate = MockRunner.generate
    monkeypatch.setattr(MockRunner, "generate", lambda self, prompt: sent.append(prompt) or generate(self, prompt))
    out, log = run(tmp_path, capsys, *REQUEST, "--show-prompt")
    assert "PROMPT ĐẦY ĐỦ (generate_v" in out and sent[0].strip() in out
    assert "# Role" not in log
    out, _ = run(tmp_path, capsys, *REQUEST)
    assert "# Role" not in out
    out, _ = run(tmp_path, capsys, *REQUEST, "--json", "--show-prompt")
    data = json.loads(out)
    assert data["sent"]["request"] == "Viết hàm tính discount" and data["sent"]["prompt"] == sent[0]
    out, _ = run(tmp_path, capsys, *REQUEST, "--json")
    assert "prompt" not in json.loads(out)["sent"]


def test_long_request_is_shortened(tmp_path, capsys):
    out, _ = run(tmp_path, capsys, "generate", "--request", "Viết hàm. " * 300)
    assert "còn 1999 ký tự" in out


def test_request_cannot_control_terminal(tmp_path, capsys):
    out, _ = run(tmp_path, capsys, "generate", "--request", "Viết hàm\033[2J discount", "--show-prompt")
    assert "\033" not in out
