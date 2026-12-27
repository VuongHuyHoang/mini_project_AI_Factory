"""In kết quả ra terminal cho dễ đọc. Chỉ hiển thị, không ảnh hưởng tới quyết định hay log."""
import os
import re
import shutil
import sys
import textwrap
import threading
import time

COLORS = {"red": 31, "green": 32, "yellow": 33, "cyan": 36, "gray": 90}
DECISION_COLORS = {"Accept": "green", "Fix": "yellow", "Reject": "red"}
REDACTION_COLORS = {"safe": "green", "redacted": "yellow", "blocked": "red"}
CHECKS = {"pass": ("✓", "green", ""), "fail": ("✗", "red", ""),
          "not_run": ("-", "gray", " (không chạy)"), "not_applicable": ("-", "gray", " (không áp dụng)")}
SEVERITY_COLORS = {"high": "red", "medium": "yellow", "low": "gray"}
MAX_REQUEST = 1000  # số ký tự của yêu cầu hiện trên màn hình


def _use_color(stream=None):
    return (stream or sys.stdout).isatty() and "NO_COLOR" not in os.environ


def paint(text, color, bold=False, stream=None):
    if not _use_color(stream):
        return text
    return f"\033[{'1;' if bold else ''}{COLORS[color]}m{text}\033[0m"


def clean(text):
    """Bỏ ký tự điều khiển trong output của model, để model không điều khiển được terminal."""
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", text)


def _width():
    return min(shutil.get_terminal_size((90, 20)).columns - 1, 100)


def heading(title, stream=None):
    print("\n" + paint(f"── {title} ".ljust(_width(), "─"), "cyan", bold=True, stream=stream), file=stream)


def ending(color, stream=None):
    """Đường kẻ và hàng KẾT THÚC. Màu theo kết quả, để nhìn hàng cuối là biết."""
    print(paint("─" * _width(), "cyan", bold=True, stream=stream), file=stream)
    print(paint("◆ ◆ ◆  KẾT THÚC  ◆ ◆ ◆".center(_width()).rstrip(), color, bold=True, stream=stream), file=stream)


def _wrap(text, first="", rest=""):
    return textwrap.fill(" ".join(clean(text).split()), _width(), initial_indent=first, subsequent_indent=rest)


def _highlight(text, labels):
    for label in labels:
        text = text.replace(label, paint(label, "yellow", bold=True))
    return text


def show_sent(sent, entry, full_prompt=False):
    """Nội dung đã che được gửi tới model. full_prompt: in thêm toàn bộ prompt."""
    heading("YÊU CẦU GỬI TỚI MODEL")
    if sent is None:
        print("Không gửi gì tới model")
        return
    request = clean(sent["request"].replace("\r\n", "\n"))
    for line in request[:MAX_REQUEST].split("\n"):
        print(_highlight(_wrap(line), sent["labels"]))
    if len(request) > MAX_REQUEST:
        print(paint(f"... còn {len(request) - MAX_REQUEST} ký tự, xem đủ bằng --show-prompt", "gray"))
    if sent["code_lines"]:
        print(paint(f"Kèm code: {sent['code_lines']} dòng, đã che {sent['masked_in_code']} chỗ", "gray"))
    if full_prompt:
        heading(f"PROMPT ĐẦY ĐỦ ({entry['prompt_version']})")
        print(_highlight(clean(sent["prompt"].replace("\r\n", "\n")).strip(), sent["labels"]))
        if entry["retry_count"]:
            print(paint("Đây là prompt của lần gọi đầu. Mỗi lần retry gửi thêm mô tả lỗi JSON.", "gray"))


def show_output(output):
    """Nội dung model trả về: tóm tắt, code, nhận xét."""
    heading("TÓM TẮT CỦA MODEL")
    print(_wrap(output["summary"]))
    if output["code"].strip():
        heading("CODE")
        print(clean(output["code"].replace("\r\n", "\n")).strip("\n"))
    heading(f"NHẬN XÉT ({len(output['issues'])})")
    for issue in output["issues"]:
        label = f"[{issue['severity']}] "
        body = _wrap(issue["description"], " " * len(label), " " * len(label))
        print(paint(label, SEVERITY_COLORS[issue["severity"]], bold=True) + body[len(label):])
    if not output["issues"]:
        print("Không có")


def show_result(entry, title="KẾT QUẢ KIỂM TRA"):
    """Kết quả từng bước và quyết định của pipeline."""
    e = entry
    heading(title)

    def row(label, value):
        print(f"{label:<11} {value}")

    row("Model", f"{e['model']} (tool: {e['tool']})")
    row("Prompt", e["prompt_version"] or "chưa tạo")
    status = e["redaction"]["status"]
    if status == "not_run":
        row("Dữ liệu", "không chạy vì input không hợp lệ")
    else:
        found = ", ".join(f"{f['type']} x{f['count']}" for f in e["redaction"]["findings"])
        note = {"safe": "không có dữ liệu nhạy cảm", "redacted": f"đã che: {found}",
                "blocked": f"phát hiện: {found}"}[status]
        row("Dữ liệu", f"{paint(status.upper(), REDACTION_COLORS[status], bold=True)} - {note}")
    if e["llm_called"]:
        json_note = {"valid": "JSON hợp lệ", "invalid": "JSON lỗi", "not_run": "không có câu trả lời"}[e["json_status"]]
        row("Gọi LLM", f"có, retry {e['retry_count']} lần, {json_note}")
    else:
        row("Gọi LLM", paint("KHÔNG", "red", bold=True))
    checks = []
    for name in ("syntax", "safety", "logic"):
        mark, color, note = CHECKS[e["qa"][name]]
        checks.append(paint(f"{mark} {name}{note}", color))
    row("QA", "   ".join(checks))
    row("Quyết định", f"{paint(e['decision'].upper(), DECISION_COLORS[e['decision']], bold=True)} - {clean(e['reason'])}")
    ending(DECISION_COLORS[e["decision"]])


def show_error(message, hint):
    """Lỗi khiến lệnh không chạy được, ví dụ gõ sai tùy chọn hoặc thiếu file. Ghi ra stderr."""
    err = sys.stderr
    heading("KHÔNG CHẠY ĐƯỢC LỆNH", err)
    for label, text, color in (("Lỗi", message, "red"), ("Cách sửa", hint, "yellow")):
        body = _wrap(text, " " * 12, " " * 12)
        print(paint(f"{label:<11}", color, bold=True, stream=err) + body[11:], file=err)
    ending("red", err)


class Progress:
    """Hiện bước đang chạy và số giây đã chờ. Ghi ra stderr để không lẫn vào kết quả ở stdout.

    transient=True: xóa dòng tiến trình khi xong, không để lại dấu vết.
    """
    FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"

    def __init__(self, transient=False):
        self.transient = transient
        self.stream = sys.stderr
        self.live = self.stream.isatty()
        self.text = None

    def __enter__(self):
        return self

    def __exit__(self, error_type, *_):
        self._finish(error_type is None)

    def step(self, text, previous_ok=True):
        """Kết thúc bước trước và bắt đầu bước mới."""
        self._finish(previous_ok)
        self.text, self.started = clean(text), time.perf_counter()
        if self.live:
            self.stop = threading.Event()
            self.thread = threading.Thread(target=self._animate, daemon=True)
            self.thread.start()

    def _line(self, mark):
        seconds = time.perf_counter() - self.started
        return f"{mark} {self.text}"[:_width() - 10] + (f"  {seconds:.1f}s" if seconds >= 0.1 else "")

    def _animate(self):
        i = 0
        while not self.stop.is_set():
            self.stream.write("\r" + self._line(self.FRAMES[i % len(self.FRAMES)]))
            self.stream.flush()
            i += 1
            self.stop.wait(0.1)

    def _finish(self, ok):
        if self.text is None:
            return
        if self.live:
            self.stop.set()
            self.thread.join()
            self.stream.write("\r" + " " * _width() + "\r")
        if not self.transient:
            line = self._line("✓" if ok else "✗")
            self.stream.write(paint(line, "gray" if ok else "red", stream=self.stream) + "\n")
        self.stream.flush()
        self.text = None
