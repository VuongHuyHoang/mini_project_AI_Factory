"""Đọc cấu hình từ biến môi trường, sau đó tới file .env. Không in giá trị ra màn hình hay log."""
import os
from datetime import timedelta, timezone
from pathlib import Path

# Dùng độ lệch cố định, không phụ thuộc múi giờ của máy đang chạy.
VIETNAM = timezone(timedelta(hours=7))
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def get(name, default=None):
    value = os.environ.get(name)
    if not value and ENV_FILE.exists():
        from dotenv import dotenv_values
        value = dotenv_values(ENV_FILE, encoding="utf-8-sig").get(name)
    return (value or "").strip() or default
