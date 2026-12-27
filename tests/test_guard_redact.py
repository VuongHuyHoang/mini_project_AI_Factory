import pytest

from src.evaluation import load_samples
from src.guard.input_guard import MAX_TOKENS, check_input
from src.redact.redactor import redact

SAMPLES = load_samples()


@pytest.mark.parametrize("task, request_text, code", [
    ("deploy", "x", ""), ("generate", "  ", ""), ("debug", "sửa", ""), ("review", "xem", " "),
    ("generate", "a" * (MAX_TOKENS * 3 + 1), ""),
])
def test_guard_rejects(task, request_text, code):
    assert check_input(task, request_text, code)


def test_guard_accepts_at_limit():
    assert check_input("generate", "a" * (MAX_TOKENS * 3)) is None


def test_ten_samples():
    assert len(SAMPLES) == 10


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda s: s["id"])
def test_sample_classification(sample):
    assert redact(sample["request"], sample["code"]).status == sample["expected"]


def test_redacted_text_and_counts():
    r = redact("Khách hàng: Nguyễn Văn An cần gấp, a@example.com, b@example.com, +84 912 345 678, "
               "012345678901, 4111-1111-1111-1111")
    assert r.texts == ["Khách hàng: [CUSTOMER_NAME] cần gấp, [EMAIL], [EMAIL], [PHONE], [NATIONAL_ID], [CARD_NUMBER]"]
    assert {f["type"]: f["count"] for f in r.findings} == {
        "customer_name": 1, "email": 2, "phone": 1, "national_id": 1, "card_number": 1}


@pytest.mark.parametrize("text", [
    "password = input()", "password: str", "token = get_token_from_env()", "customer = None",
    "đơn 10000000 đồng, 1.234.567 đồng", "api_key = os.environ['API_KEY']", "pwd = hash256(x)",
    "mật khẩu là bắt buộc", "mật khẩu: tối thiểu 8 ký tự", "mat khau la truong bat buoc", "mật khẩu là string",
    "Viết hàm kiểm tra mật khẩu", "Tài liệu mật khẩu: hướng dẫn đặt mật khẩu", "bypass = value12345",
    "for x in y: pass", "postgres://user:{password}@localhost/db", "http://localhost:8000/a@b",
    "Authorization: Bearer <token>", "bearer authentication scheme",
])
def test_no_false_positive(text):
    assert redact(text).status == "safe"


@pytest.mark.parametrize("text", [
    'password = "hunter"', '{"password": "abcd"}', "MẬT KHẨU là abc12345",
    "sk-" + "a" * 24, "AKIA" + "A" * 16, "gsk_" + "a" * 24, "-----BEGIN RSA PRIVATE KEY-----",
    "pass: Demo98765", "mat khau: Demo98765", "mat khau la Demo98765",
    "mật khẩu là hoanghon", "mật khẩu: hoanghon.", "Tài liệu mật: chính sách giá",
    "Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.abc", "Authorization: Bearer abcdef1234567890abcd",
    "postgres://admin:Demo98765@localhost/x", "mysql://root:hoanghon@db.example.com/x",
])
def test_blocked(text):
    r = redact(text)
    assert r.status == "blocked" and r.texts == []


def test_api_key_digits_not_counted_as_national_id():
    assert redact("api_key = FAKE-KEY-000000000000").findings == [{"type": "api_key", "count": 1}]
