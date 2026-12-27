"""CLI của pipeline. Xem hướng dẫn: python -m src.cli --help"""
import argparse
import json
import re
import sys
from pathlib import Path

from src import evaluation, pipeline
from src.display import Progress, show_error, show_output, show_result, show_sent
from src.audit.audit_log import DEFAULT_LOG
from src.runner.base import RunnerError
from src.runner.mock_client import SCENARIOS
from src.runner.model_runner import TOOLS, get_runner


HELP_HINT = "Xem các tùy chọn: python -m src.cli --help"
# Lỗi gõ lệnh do argparse báo bằng tiếng Anh: (mẫu, câu tiếng Việt, cách sửa)
USAGE_ERRORS = [
    (r"the following arguments are required: task", "Chưa nhập loại yêu cầu",
     "Thêm debug, review, generate, demo, evaluate hoặc report sau python -m src.cli"),
    (r"argument (\S+): invalid choice: (.+?) \(choose from (.+)\)", r"{0} không nhận giá trị {1}", "Chọn một trong: {2}"),
    (r"argument (\S+): expected one argument", "{0} chưa có giá trị", "Thêm giá trị ngay sau {0}"),
    (r"argument (\S+): invalid int value: (.+)", "{0} phải là số nguyên, không phải {1}", "Ví dụ: {0} 2"),
    (r"unrecognized arguments: (.+)", "Không hiểu phần: {0}",
     "Đặt nội dung yêu cầu trong dấu ngoặc kép và kiểm tra tên tùy chọn. " + HELP_HINT),
]


class Parser(argparse.ArgumentParser):
    """Báo lỗi gõ lệnh cùng giao diện với phần kết quả."""

    def error(self, message):
        for pattern, text, hint in USAGE_ERRORS:
            if match := re.fullmatch(pattern, message, re.DOTALL):
                fail(text.format(*match.groups()), hint.format(*match.groups()))
        fail(message, HELP_HINT)


def fail(message, hint):
    show_error(message, hint)
    sys.exit(2)


def read_code(path):
    if path is None:
        return ""
    if not path.exists():
        fail(f"Không tìm thấy file code: {path}",
             "Kiểm tra lại tên và đường dẫn file, ví dụ: --code samples/buggy_discount.py")
    if not path.is_file():
        fail(f"Đây không phải là file: {path}", "Chỉ định một file code Python, không phải thư mục")
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        fail(f"File code không ở dạng UTF-8: {path}", "Mở file bằng editor rồi lưu lại với encoding UTF-8")


def demo(tool, log_path, show_prompt=False):
    samples = evaluation.load_samples()
    for label in ("safe", "redacted", "blocked"):
        sample = next(s for s in samples if s["expected"] == label)
        print()
        with Progress() as progress:
            result = pipeline.run(sample["task_type"], sample["request"], sample["code"],
                                  runner=get_runner(tool, sample["task_type"]), log_path=log_path,
                                  sample_id=sample["id"], on_step=progress.step)
        show_sent(result.sent, result.entry, show_prompt)
        show_result(result.entry, f"TÌNH HUỐNG {label.upper()} ({sample['id']})")


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = Parser(prog="python -m src.cli", description="Safe AI Coding Assistant Pipeline")
    # Không giới hạn choices, để loại yêu cầu sai vẫn đi qua Input Guard và được ghi log.
    parser.add_argument("task", help="debug, review, generate: xử lý một yêu cầu | "
                        "demo: chạy 3 tình huống mẫu | evaluate: chạy cả bộ samples | report: sinh báo cáo")
    parser.add_argument("--request", default="", help="nội dung yêu cầu")
    parser.add_argument("--code", type=Path, help="file code Python, bắt buộc với debug và review")
    parser.add_argument("--tool", choices=TOOLS, default="mock", help="model sử dụng, mặc định là mock")
    parser.add_argument("--usecase", choices=["auto", "discount", "none"], default="auto",
                        help="auto: tự nhận diện bài discount theo từ khóa")
    parser.add_argument("--scenario", choices=SCENARIOS, default="ok", help="tình huống giả lập của mock")
    parser.add_argument("--prompt-version", help="ví dụ generate_v1; mặc định là bản mới nhất")
    parser.add_argument("--prompt", type=int, help="chỉ dùng với evaluate: số phiên bản prompt, ví dụ 1")
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG, help="file audit log")
    parser.add_argument("--show-prompt", action="store_true",
                        help="in thêm toàn bộ prompt gửi tới model (dữ liệu đã che)")
    parser.add_argument("--json", action="store_true", help="in kết quả dạng JSON thay vì dạng dễ đọc")
    args = parser.parse_args(argv)

    try:
        if args.task == "demo":
            demo(args.tool, args.log, args.show_prompt)
            return 0
        if args.task == "evaluate":
            path, _ = evaluation.evaluate(args.tool, args.prompt)
            print(f"\nĐã lưu {path}. Sinh báo cáo bằng: python -m src.cli report")
            return 0
        if args.task == "report":
            from src.reporting.generate_reports import generate
            for path in generate():
                print(f"Đã sinh {path}")
            return 0
        code = read_code(args.code)
        runner = get_runner(args.tool, args.task, args.scenario)
        with Progress() as progress:
            result = pipeline.run(args.task, args.request, code, runner=runner, usecase=args.usecase,
                                  prompt_version=args.prompt_version, log_path=args.log, on_step=progress.step)
    except (OSError, ValueError, RunnerError) as error:
        fail(str(error), HELP_HINT)
    if args.json:
        sent = result.sent and {k: v for k, v in result.sent.items() if k != "prompt" or args.show_prompt}
        print(json.dumps({"result": result.entry, "sent": sent, "output": result.output}, ensure_ascii=False, indent=2))
        return 0
    show_sent(result.sent, result.entry, args.show_prompt)
    if result.output:
        show_output(result.output)
    show_result(result.entry)
    return 0


if __name__ == "__main__":
    sys.exit(main())
