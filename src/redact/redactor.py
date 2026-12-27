"""Bước 2: phân loại Safe / Redacted / Blocked và che dữ liệu nhạy cảm.

Kết quả chỉ chứa loại dữ liệu và số lượng, không chứa giá trị gốc.
Nhận diện bằng regex nên không bắt được mọi trường hợp. Quy tắc nằm trong rules.py và names.py.
"""
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass

from src.redact.names import ADDRESS_RULES, NAME_RULES
from src.redact.rules import (
    BLOCK_RULES, CARD, EMAIL, IBAN, LABELLED, NATIONAL_ID, PHONE, REQUEST_PASSWORD, UUID)

# Ký tự vô hình có thể chèn vào giữa để né bộ lọc, và số toàn khổ ０-９.
CLEAN = dict.fromkeys([0xAD, 0x2060, 0xFEFF, *range(0x200B, 0x2010), *range(0x202A, 0x202F)])
CLEAN |= {0xFF10 + i: str(i) for i in range(10)}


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


def _iban_ok(text):
    text = text.replace(" ", "")
    return int("".join(str(int(c, 36)) for c in text[4:] + text[:4])) % 97 == 1


def _is_phone(match):
    """Dãy số nằm trong UUID, hoặc trong chuỗi dài lẫn chữ như mã hash, không phải số điện thoại."""
    text = match.string
    left = re.search(r"[A-Za-z0-9-]*$", text[max(0, match.start() - 40):match.start()]).group()
    right = re.match(r"[A-Za-z0-9-]*", text[match.end():match.end() + 40]).group()
    if UUID.search(left + match.group() + right):
        return False
    left, right = left.rsplit("-", 1)[-1], right.split("-", 1)[0]
    return not (left or right) or len(left + match.group() + right) < 16


def _redact_one(text, counts):
    def mask(kind, accept=lambda match: True):
        def replace(match):
            if not accept(match):
                return match.group()
            counts[kind] += 1
            return f"[{kind.upper()}]"
        return replace

    def mask_labelled(kind):
        def replace(match):
            counts[kind] += 1
            return f"{match.group(1)}[{kind.upper()}]"
        return replace

    def mask_after(text, kind, label, measure):
        """Che phần ngay sau nhãn. measure trả về số ký tự cần che, 0 nếu không phải dữ liệu nhạy cảm."""
        parts, done = [], 0
        for match in label.finditer(text):
            start = match.end()
            length = measure(text, start) if start >= done else 0
            if length:
                counts[kind] += 1
                parts += [text[done:start], f"[{kind.upper()}]"]
                done = start + length
        return "".join(parts) + text[done:]

    text = EMAIL.sub(mask("email"), text)
    for kind, pattern in LABELLED:
        text = pattern.sub(mask_labelled(kind), text)
    text = IBAN.sub(mask("bank_account", lambda m: _iban_ok(m.group())), text)
    text = CARD.sub(mask("card_number", lambda m: _luhn_ok(m.group())), text)
    text = NATIONAL_ID.sub(mask("national_id"), text)
    text = PHONE.sub(mask("phone", _is_phone), text)
    # Địa chỉ trước tên người, để "12 Nguyễn Trãi" không bị coi là tên
    for rule in ADDRESS_RULES + NAME_RULES:
        text = mask_after(text, *rule)
    return text


def redact(request, *others):
    """`request` là nội dung yêu cầu; `others` là code kèm theo."""
    texts = [unicodedata.normalize("NFC", t.translate(CLEAN)) for t in (request, *others)]
    counts = Counter()
    for kind, patterns in BLOCK_RULES.items():
        starts = [{m.start() for p in patterns for m in p.finditer(t)} for t in texts]
        if kind == "password":
            starts[0] |= {m.start() for m in REQUEST_PASSWORD.finditer(texts[0])}
        found = sum(map(len, starts))
        if found:
            counts[kind] = found
    status = "blocked" if counts else None
    cleaned = [_redact_one(t, counts) for t in texts]
    findings = [{"type": k, "count": n} for k, n in counts.items()]
    if status == "blocked":
        return RedactResult("blocked", [], findings)
    return RedactResult("redacted" if findings else "safe", cleaned, findings)
