"""Bước 2: phân loại Safe / Redacted / Blocked và che dữ liệu nhạy cảm.

Kết quả chỉ chứa loại dữ liệu và số lượng, không chứa giá trị gốc.
Nhận diện bằng regex nên không bắt được mọi trường hợp.
"""
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass

I = re.IGNORECASE

# Có một trong các loại này thì dừng pipeline.
BLOCK_RULES = {
    "private_key": [re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")],
    "api_key": [
        re.compile(r"\b(?:sk-[\w-]{16,}|AIza[\w-]{30,}|AKIA[0-9A-Z]{16}|gsk_\w{20,}|gh[pousr]_\w{20,})"),
        re.compile(r"\beyJ[\w-]{8,}\.[\w-]{8,}"),  # JWT
        re.compile(r"\bBearer\s+(?!eyJ)(?=\S*\d)[\w.~+/-]{16,}", I),
        re.compile(r"(?:api[_ -]?key|secret|token)[\"']?\s*[:=]\s*[\"']?(?=[\w-]*\d)[\w-]{12,}", I),
    ],
    "password": [
        # Giá trị nằm trong nháy, hoặc có chữ số. Không bắt `password = input()`.
        re.compile(
            r"(?:password|passwd|pwd|\bpass|mật khẩu|mat khau)[\"']?\s*(?:[:=]|là\b|la\b)\s*"
            r"(?:[\"'][^\"'\n]{4,}[\"']|(?=\S*\d)[^\s\"'()\[\]]{6,}(?![\w(\[.]))", I),
        # Mật khẩu toàn chữ không dấu: chỉ bắt sau nhãn tiếng Việt, vì `password: str` là code bình thường.
        re.compile(
            r"(?:mật khẩu|mat khau)\s*(?:[:=]|là\b|la\b)\s*"
            r"(?!(?:string|required|optional|truong)\b)[a-z]{6,}(?![\w(\[]|\.\w)", I),
        # Mật khẩu trong đường dẫn, ví dụ postgres://user:matkhau@host. Bỏ qua chỗ điền như {password}.
        re.compile(r"://[^\s:/@]*:(?![{<$*%\[])[^\s/@]+@"),
    ],
    "confidential_marker": [
        re.compile(r"\bconfidential\b|\binternal use only\b|tuyệt mật|tài liệu mật(?! khẩu)|lưu hành nội bộ", I),
    ],
}

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
CARD = re.compile(r"(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)")
NATIONAL_ID = re.compile(r"(?<![\w-])0\d{11}(?!\w)")
PHONE = re.compile(r"(?<!\d)(?:\+84|0)(?:[ .-]?\d){9}(?!\d)")
NAME = re.compile(
    r"((?:tên khách hàng|khách hàng|họ tên|họ và tên|customer(?:[_ ]name)?)[\"']?\s*[:=]\s*[\"']?)"
    r"([^\W\d_]+(?: [^\W\d_]+)+)", I)


@dataclass
class RedactResult:
    status: str
    texts: list      # đã che; rỗng nếu blocked
    findings: list   # [{"type": ..., "count": ...}]


def _luhn_ok(text):
    digits = [int(c) for c in text if c.isdigit()]
    for i in range(len(digits) - 2, -1, -2):
        digits[i] = digits[i] * 2 - 9 * (digits[i] > 4)
    return sum(digits) % 10 == 0


def _redact_one(text, counts):
    def mask(kind, accept=lambda value: True):
        def replace(match):
            if not accept(match.group()):
                return match.group()
            counts[kind] += 1
            return f"[{kind.upper()}]"
        return replace

    def mask_name(match):
        words = match.group(2).split(" ")
        n = 0
        while n < len(words) and words[n][0].isupper():
            n += 1
        if n < 2:  # tránh che nhầm một từ đơn trong code
            return match.group()
        counts["customer_name"] += 1
        return match.group(1) + " ".join(["[CUSTOMER_NAME]"] + words[n:])

    text = EMAIL.sub(mask("email"), text)
    text = CARD.sub(mask("card_number", _luhn_ok), text)
    text = NATIONAL_ID.sub(mask("national_id"), text)
    text = PHONE.sub(mask("phone"), text)
    return NAME.sub(mask_name, text)


def redact(*texts):
    texts = [unicodedata.normalize("NFC", t) for t in texts]
    counts = Counter()
    for kind, patterns in BLOCK_RULES.items():
        found = sum(len({m.start() for p in patterns for m in p.finditer(t)}) for t in texts)
        if found:
            counts[kind] = found
    status = "blocked" if counts else None
    cleaned = [_redact_one(t, counts) for t in texts]
    findings = [{"type": k, "count": n} for k, n in counts.items()]
    if status == "blocked":
        return RedactResult("blocked", [], findings)
    return RedactResult("redacted" if findings else "safe", cleaned, findings)
