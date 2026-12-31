import argparse
import sys

from factory.web.server import serve

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="python -m factory.web", description="Mở trang web để dùng factory")
    parser.add_argument("--port", type=int, default=3300)
    parser.add_argument("--open", action="store_true", help="mở luôn trang trong trình duyệt")
    args = parser.parse_args()
    sys.exit(serve(args.port, args.open))
