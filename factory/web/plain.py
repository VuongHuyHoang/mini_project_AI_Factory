"""Đổi chữ dành cho dòng lệnh và cho người viết code sang chữ dễ hiểu trên trang."""
import re

CHECKS = {
    "install": "cài thư viện", "install_e2e": "cài công cụ kiểm thử", "types_api": "kiểm tra cú pháp phần máy chủ", "types_client": "kiểm tra cú pháp phần giao diện",
    "api_tests": "test phần máy chủ", "build_web": "đóng gói trang web", "e2e": "test trên trình duyệt", "test_env": "chuẩn bị máy để test",
    "files": "kiểm tra file được phép sửa", "imports": "kiểm tra thư viện được dùng", "test_files": "tìm file bài test", "test_imports": "kiểm tra thư viện của bài test",
    "test_coverage": "đối chiếu bài test với yêu cầu", "test_types_api": "kiểm tra cú pháp bài test", "test_types_web": "kiểm tra cú pháp bài test", "test_red": "thử bài test phần máy chủ", "test_red_ui": "thử bài test giao diện",
    "proof_none": "viết test chứng minh", "proof_titles": "kiểm tra tên test chứng minh", "proof_red": "thử test chứng minh trên bản hiện tại",
    "timeout": "chờ agent, đã quá giờ",
}


def check_name(name):
    return "test yêu cầu phần máy chủ" if name.startswith("acceptance_") else CHECKS.get(name, name)


# Dòng chỉ có ích khi dùng dòng lệnh. Trang đã có nút cho các việc này.
COMMAND_LINE = re.compile(r"^(Lần chạy: |(Dùng thử|Duyệt|Sửa|Chạy tiếp): +python )")
WORDS = [
    ("Dùng resume --cancel-fix để bỏ việc sửa, rồi resume --redo-tests để làm lại", "Bấm \"Bỏ việc sửa\", rồi \"Viết lại cả bài test\""),
    ("Dùng resume --redo-tests để làm lại", "Bấm \"Viết lại cả bài test\" để làm lại"),
    ("Dùng resume hoặc revise", "Bấm \"Chạy tiếp\", hoặc sửa đặc tả"),
    ("Xem audit.jsonl", "Xem Nhật ký trong Chi tiết kỹ thuật"), ("Agent review", "Agent kiểm tra lại code"), ("để review phần chưa review", "để kiểm tra phần chưa xem"), ("để review", "để kiểm tra lại"),
    ("Review code", "Kiểm tra lại code"), ("Không review được", "Không kiểm tra lại code được"), ("spec.json", "file mô tả app"), ("Đặc tả", "Mô tả app"), ("đặc tả", "mô tả app"),
    ("Dữ liệu chỉnh sửa", "Nội dung sửa nhanh"),
]


def plain(text, titles=None):
    """titles: mã chức năng và tên người đọc hiểu, ví dụ {"posts": "Góp ý"}."""
    text = "\n".join(line for line in (text or "").split("\n") if not COMMAND_LINE.match(line))
    text = re.sub(r"\.? Bản (cuối|sửa) nằm trong failed/[\w-]+", "", text)
    for old, new in WORDS:
        text = text.replace(old, new)
    text = re.sub(r"ở bước `?(\w+)`?", lambda m: f"ở bước {check_name(m[1])}", text)
    if titles:
        names = "|".join(sorted(map(re.escape, titles), key=len, reverse=True))
        text = re.sub(rf"^\[({names})\]", lambda m: f"{titles[m[1]]}:", text, flags=re.M)
        # Không đụng tới tên file như posts.ts hay failed/posts.
        text = re.sub(rf"(?<![\w/.\-])({names})(?![\w/\-]|\.\w)", lambda m: titles[m[1]], text)
    return text
