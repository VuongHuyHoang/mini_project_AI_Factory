import json

import pytest

from src.evaluation import ROOT, load_samples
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


@pytest.mark.parametrize("text, expected", [
    # CCCD 12 số, các cách viết
    ("CCCD 001234567890", "CCCD [NATIONAL_ID]"),
    ("001234567890", "[NATIONAL_ID]"),
    ("001 234 567 890", "[NATIONAL_ID]"),
    ("CCCD: 001 234 567 890, cần gấp", "CCCD: [NATIONAL_ID], cần gấp"),
    ("CCCD 001.234.567.890", "CCCD [NATIONAL_ID]"),
    ("căn cước công dân số 001-234-567-890", "căn cước công dân số [NATIONAL_ID]"),
    ("can cuoc cong dan la 079203001234", "can cuoc cong dan la [NATIONAL_ID]"),
    ("CCCD_001234567890", "CCCD_[NATIONAL_ID]"),
    ("cccd = '079203001234'", "cccd = '[NATIONAL_ID]'"),
    ("CCCD của tôi là 0792 0300 1234", "CCCD của tôi là [NATIONAL_ID]"),
    # CMND 9 số
    ("CMND 025123456", "CMND [NATIONAL_ID]"),
    ("chứng minh nhân dân: 025 123 456", "chứng minh nhân dân: [NATIONAL_ID]"),
    ("sđt 84987654321", "sđt [PHONE]"),
    ("STK 0123456789012 ngân hàng", "STK [BANK_ACCOUNT] ngân hàng"),
    ("số tài khoản: 1234 5678 90", "số tài khoản: [BANK_ACCOUNT]"),
    ("mã nhân viên NV00123.", "mã nhân viên [EMPLOYEE_ID]."),
    ("employee_id = 'NV-00123'", "employee_id = '[EMPLOYEE_ID]'"),
    ("hộ chiếu B1234567", "hộ chiếu [PASSPORT]"),
    ("passport_no: C12345678", "passport_no: [PASSPORT]"),
    ("địa chỉ: 12 Lê Lợi, Quận 1, cần tính discount", "địa chỉ: [ADDRESS], cần tính discount"),
    ("địa chỉ 12/3A Nguyễn Trãi, phường 5, TP. Hồ Chí Minh. Viết hàm", "địa chỉ [ADDRESS]. Viết hàm"),
])
def test_personal_data_masked(text, expected):
    r = redact(text)
    assert (r.status, r.texts) == ("redacted", [expected])


@pytest.mark.parametrize("text", [
    "Viết hàm kiểm tra CCCD gồm 12 số", "CMND có 9 chữ số, CCCD có 12 chữ số", "len(cccd) == 12",
    "doanh thu 84987654321 đồng", "amount = 123456789", "amount = 123456789012", "đơn 123.456.789.012 đồng",
    "số tài khoản tối thiểu 10000000 đồng", "số dư tài khoản 10000000", "mã nhân viên gồm 6 ký tự",
    "employee_id: int64", "employee_id = get_id()", "kiểm tra hộ chiếu", "địa chỉ là số nguyên",
    "địa chỉ: 10.0.0.1", "địa chỉ 12 ký tự", "address = 0x1F", "address = get_address()",
    "api_key = 'your_api_key_here'", "token = 'YOURTOKENGOESHERE'", "token: abcdefghijklmnopqrst",
    "password: string", "password = user_input", "password = getpass()", "password: should have 8 characters",
])
def test_new_rules_no_false_positive(text):
    assert redact(text).status == "safe"


@pytest.mark.parametrize("text, kind", [
    ("API_KEY = 'abcdefghijklmnop'", "api_key"), ('{"secret": "abcdefghijklmnopqrst"}', "api_key"),
    ("password = hunter", "password"), ("pwd: hoanghon nhé", "password"),
])
def test_letter_only_secret_blocked(text, kind):
    r = redact(text)
    assert (r.status, r.texts, r.findings) == ("blocked", [], [{"type": kind, "count": 1}])


def test_letter_only_password_not_blocked_in_code():
    assert redact("Sửa hàm đăng nhập", "password = hunter").status == "safe"


def test_every_type_is_in_audit_schema():
    schema = json.loads((ROOT / "schemas" / "audit_log.schema.json").read_text(encoding="utf-8"))
    allowed = schema["properties"]["redaction"]["properties"]["findings"]["items"]["properties"]["type"]["enum"]
    assert {"address", "bank_account", "employee_id", "passport", "national_id",
            "person_name", "date_of_birth", "personal_id"} <= set(allowed)


@pytest.mark.parametrize("text, kind", [
    ("mật khẩu của tôi là Demo98765", "password"), ("mật khẩu Demo98765", "password"),
    ("password is Demo98765", "password"), ("mk: Demo98765", "password"), ("DB_PASS=Demo98765", "password"),
    ("passphrase: Demo98765", "password"), ("mk: hoanghon", "password"),
    ("mã PIN 482915", "password"), ("mã OTP là 482915", "password"), ("CVV 123", "password"),
    ("AWS_SECRET_ACCESS_KEY=" + "abcd/" * 6 + "0123456789", "api_key"),
    ("sk_" + "live_0123456789abcdefabcd", "api_key"), ("github_" + "pat_0123456789abcdefabcdef", "api_key"),
    ("xoxb-" + "123456789012-abcdefghijkl", "api_key"), ("hf_" + "abcdefghijklmnopqrstuvwx", "api_key"),
    ("npm_" + "abcdefghijklmnopqrstuvwxyz0123456789", "api_key"),
    ("AccountKey=0123456789abcdef0123456789abcdef==;", "api_key"), ("access_key=0123456789abcdef", "api_key"),
    ("private_key = 0123456789abcdef", "api_key"), ("api key là 0123456789abcdef", "api_key"),
    ("key của tôi là 0123456789abcdef0123", "api_key"), ("https://x.com/?key=0123456789abcdef0123", "api_key"),
    ("sessionid=0123456789abcdef", "api_key"), ("Cookie: sid=0123456789abcdef", "api_key"),
    ("Authorization: Basic dXNlcjpwYXNzd29yZDEy", "api_key"),
    ("-----BEGIN PGP PRIVATE KEY BLOCK-----", "private_key"),
    ("mật khẩu admin là Demo98765", "password"), ("pass wifi: hoahong99", "password"),
    ("PASSWORD is: Demo98765", "password"), ("mã xác thực 482915", "password"),
    ("secret key: abcd1234efgh5678", "api_key"), ("token của tôi: abcd1234efgh5678", "api_key"),
    ("api-key abcd1234efgh5678", "api_key"),
    ("mat\u200b khau: Demo98765", "password"),  # ký tự vô hình
])
def test_more_secrets_blocked(text, kind):
    r = redact(text)
    assert (r.status, r.texts) == ("blocked", [])
    assert kind in {f["type"] for f in r.findings}


@pytest.mark.parametrize("text, expected", [
    ("0123 4567 8901", "[NATIONAL_ID]"),
    ("0\u200b01234567890", "[NATIONAL_ID]"),
    ("０９１２３４５６７８", "[PHONE]"),
    ("(+84) 912345678", "[PHONE]"), ("0084912345678", "[PHONE]"), ("gọi (028) 3822 1234", "gọi [PHONE]"),
    ("028 3822 1234", "[PHONE]"), ("sđt0912345678", "sđt[PHONE]"),
    ("khách hàng Nguyễn Văn An cần gấp", "khách hàng [CUSTOMER_NAME] cần gấp"),
    ("khách hàng tên Kpa Thị Hồng", "khách hàng tên [CUSTOMER_NAME]"),
    ("họ tên là Nguyễn Văn An", "họ tên là [CUSTOMER_NAME]"),
    ("tôi là Kpa Thị Hồng, cần hàm", "tôi là [PERSON_NAME], cần hàm"),
    ("tên: Kpa Hồng", "tên: [PERSON_NAME]"),
    ("báo chị Kpa Hồng nhé", "báo chị [PERSON_NAME] nhé"),
    ("gửi cho Nguyễn Văn An nhé", "gửi cho [PERSON_NAME] nhé"),
    ("bài của Trần Bình", "bài của [PERSON_NAME]"), ("NGUYỄN VĂN AN", "[PERSON_NAME]"),
    ("ở 12 Lê Lợi, Quận 1", "ở [ADDRESS]"),
    ("giao tới số 5 ngõ 12 Trần Phú, Hà Nội", "giao tới [ADDRESS]"),
    ("gửi hàng đến 88 Trần Hưng Đạo", "gửi hàng đến [ADDRESS]"),
    ("nhà số 7 đường Hoa Mai, phường 2", "nhà [ADDRESS]"),
    ("sống tại 12/3 Nguyễn Trãi", "sống tại [ADDRESS]"),
    ("địa chỉ: 12 lê lợi, quận 1 cần gấp", "địa chỉ: [ADDRESS] cần gấp"),
    ("địa chỉ: Chung cư ABC, Quận 7", "địa chỉ: [ADDRESS]"),
    ("chuyển khoản 0123456789012", "chuyển khoản [BANK_ACCOUNT]"),
    ("tài khoản ngân hàng 0123456789012", "tài khoản ngân hàng [BANK_ACCOUNT]"),
    ("IBAN GB29NWBK60161331926819", "IBAN [BANK_ACCOUNT]"),
    ("4111.1111.1111.1111", "[CARD_NUMBER]"),
    ("sinh ngày 03/07/2005", "sinh ngày [DATE_OF_BIRTH]"), ("ngày sinh: 2005-07-03", "ngày sinh: [DATE_OF_BIRTH]"),
    ("MST: 0312345678-001", "MST: [PERSONAL_ID]"), ("BHXH 7912345678", "BHXH [PERSONAL_ID]"),
    ("số BHYT DN4790123456789", "số BHYT [PERSONAL_ID]"), ("GPLX 790123456789", "GPLX [PERSONAL_ID]"),
    ("biển số 51F-123.45", "biển số [PERSONAL_ID]"), ("visa số A1234567", "visa số [PERSONAL_ID]"),
])
def test_more_personal_data_masked(text, expected):
    r = redact(text)
    assert (r.status, r.texts) == ("redacted", [expected])


@pytest.mark.parametrize("text", [
    "ngày lễ 30/04 và 02/09/2026", "đơn phát sinh ngày 30/04/2026", "pin_count = 100000", "pin 5000 mAh",
    "OTP có hiệu lực 300 giây", "mã OTP 300 giây", "token = get_token()", "token = get_access_token_v2()",
    "mật khẩu băm bằng bcrypt", "mật khẩu SHA256-salted", "password is required", "passed = total100",
    "key = 'order_total_amount_1'", "sort(key=lambda x: x[0])", "basic understanding of python",
    "khách hàng VIP được giảm 5%", "khách hàng cần hàm Python", "customer Service", "Customer Order Manager",
    "discount cho Khách Hàng Thân Thiết", "Phạm Vi Biến", "password field: varchar255", "pass\nx = total100",
    "mật khẩu phải dài hơn 8 ký tự", "Hồ Chí Minh", "Hồ Sơ khách", "lưu ở thành phần chính", "so sánh ở 2 Model khác nhau", "ở 12 phần tử",
    "đơn 1.234.567.890.123 đồng", "md5 = d41d8cd98f00b2049800998ecf8427e", "thanh Toán Đơn Hàng",
    "mã số thuế gồm 10 số", "chuyển khoản 10000000 đồng", "x = 'AB12CDEF3456GHIJ7890'",
])
def test_more_rules_no_false_positive(text):
    r = redact(text)
    assert (r.status, r.texts) == ("safe", [text])


def test_phone_rule_does_not_cut_long_tokens():
    assert redact("hash 0123456789abcdefabcd").status == "safe"


@pytest.mark.parametrize("text, expected", [
    ("tính discount cho khách có tên là Vương huy huy", "tính discount cho khách có tên là [CUSTOMER_NAME]"),
    ("khách có tên là vương huy huy cần hàm", "khách có tên là [CUSTOMER_NAME] cần hàm"),
    ("khách có tên là Vương Huy huy", "khách có tên là [CUSTOMER_NAME]"),
    ("khách tên vương huy huy", "khách tên [CUSTOMER_NAME]"),
    ("khách hàng vương huy huy", "khách hàng [CUSTOMER_NAME]"),
    ("khách hàng nữ tên Đỗ thu trang", "khách hàng nữ tên [CUSTOMER_NAME]"),
    ("tên người mua: vương huy huy", "tên người mua: [CUSTOMER_NAME]"),
    ("khách có tên là An", "khách có tên là [CUSTOMER_NAME]"),
    ("khach co ten la vuong huy huy mua hang", "khach co ten la [CUSTOMER_NAME] mua hang"),
    ("khách hàng: Vương huy huy", "khách hàng: [CUSTOMER_NAME]"),
    ("khách hàng: nguyễn văn an, đơn 5 triệu", "khách hàng: [CUSTOMER_NAME], đơn 5 triệu"),
    ("khách hàng tên Vương huy huy", "khách hàng tên [CUSTOMER_NAME]"),
    ("họ tên: kpa thị hồng", "họ tên: [CUSTOMER_NAME]"),
    ("tên khách hàng là lê văn an", "tên khách hàng là [CUSTOMER_NAME]"),
    ("khách Vương Huy Huy", "khách [CUSTOMER_NAME]"),
    ("cho khách Nguyễn huy huy với đơn 5 triệu", "cho khách [CUSTOMER_NAME] với đơn 5 triệu"),
    ("tôi tên là Nguyễn huy huy", "tôi tên là [PERSON_NAME]"),
    ("chị Trần thu hà", "chị [PERSON_NAME]"),
    ("bài của Vương Huy Huy", "bài của [PERSON_NAME]"),
])
def test_names_in_lowercase_masked(text, expected):
    r = redact(text)
    assert (r.status, r.texts) == ("redacted", [expected])


@pytest.mark.parametrize("text", [
    "hàm có tên là tính tổng", "biến tên là tổng tiền", "khách hàng: thân thiết", "khách hàng: mua trên 5 triệu",
    "khách hàng: cao cấp", "tên khách hàng là khóa chính", "tên khách hàng: kiểm tra độ dài",
    "khách hàng có tên là duy nhất", "Viết class Khách Hàng Mua Sỉ", "họ tên là bắt buộc", "họ tên: chuỗi ký tự", "họ tên: tối đa 50 ký tự", "họ tên: str",
    "khách có tên dài hơn 20 ký tự", "khách có tên là None", "khách hàng tên gì cũng được",
    "tính discount cho khách mua 5 triệu", "Khách Sạn Mường Thanh", "khách hàng là doanh nghiệp",
    "khách hàng cần giảm giá", "tên là tính_tổng", "Lương Tháng 13",
])
def test_name_rules_no_false_positive(text):
    r = redact(text)
    assert (r.status, r.texts) == ("safe", [text])


@pytest.mark.parametrize("text, kind", [
    ("mk Demo98765", "password"), ("mật khẩu (Demo98765)", "password"), ("mật khẩu-Demo98765", "password"), ("mật khẩu\nDemo98765", "password"),
    ("mật khẩu 12345678", "password"), ("passcode: Demo98765", "password"),
    ("mật khẩu của tôi là hoanghon", "password"), ("password của tôi là 12345678", "password"),
    ("khóa API: abcd1234efgh5678", "api_key"), ("mã token là abcd1234efgh5678", "api_key"),
    ("api key (abcd1234efgh5678)", "api_key"), ("token\nabcd1234efgh5678", "api_key"),
    ("token: ABCDEFGHabcdefgh", "api_key"), ("secret-abcd1234efgh5678", "api_key"),
    ("PuTTY-User-Key-File-3: ssh-rsa", "private_key"),
    ("---- BEGIN SSH2 ENCRYPTED PRIVATE KEY ----", "private_key"),
    ("tai lieu mat", "confidential_marker"), ("Hồ sơ tối mật", "confidential_marker"),
    ("TOP SECRET", "confidential_marker"), ("internal only", "confidential_marker"),
    ("tài liệu nội bộ", "confidential_marker"), ("bí mật kinh doanh", "confidential_marker"),
])
def test_other_ways_to_write_secrets(text, kind):
    r = redact(text)
    assert (r.status, r.texts, r.findings) == ("blocked", [], [{"type": kind, "count": 1}])


@pytest.mark.parametrize("text, expected", [
    ("CCCD\n025123456", "CCCD\n[NATIONAL_ID]"), ("số định danh 025123456", "số định danh [NATIONAL_ID]"),
    ("STK\n1234567890", "STK\n[BANK_ACCOUNT]"), ("tài khoản 19031234567890", "tài khoản [BANK_ACCOUNT]"),
    ("Vietcombank 19031234567890", "Vietcombank [BANK_ACCOUNT]"), ("tk: 19031234567890", "tk: [BANK_ACCOUNT]"),
    ("số thẻ 4111111111111112", "số thẻ [CARD_NUMBER]"),
    ("gọi 84912345678", "gọi [PHONE]"), ("di động: 912345678", "di động: [PHONE]"),
    ("sđt 0912/345/678", "sđt [PHONE]"),
    ("mã nhân viên của tôi là NV00123", "mã nhân viên của tôi là [EMPLOYEE_ID]"),
    ("mã nhân viên (NV00123)", "mã nhân viên ([EMPLOYEE_ID])"), ("staff id: nv.123", "staff id: [EMPLOYEE_ID]"),
    ("nhân viên NV00123", "nhân viên [EMPLOYEE_ID]"), ("MSNV A12", "MSNV [EMPLOYEE_ID]"),
    ("hộ chiếu AB1234567", "hộ chiếu [PASSPORT]"), ("passport: B 1234567", "passport: [PASSPORT]"),
    ("hộ chiếu 123456789", "hộ chiếu [PASSPORT]"),
    ("date_of_birth = '2005-07-03'", "date_of_birth = '[DATE_OF_BIRTH]'"),
    ("ngày sinh\n03/07/2005", "ngày sinh\n[DATE_OF_BIRTH]"), ("sinh năm 2005", "sinh năm [DATE_OF_BIRTH]"),
    ("ngày sinh: 3 tháng 7 năm 2005", "ngày sinh: [DATE_OF_BIRTH]"), ("DOB: July 3, 2005", "DOB: [DATE_OF_BIRTH]"),
    ("BKS 59-X1 123.45", "BKS [PERSONAL_ID]"), ("tax code: 0312345678", "tax code: [PERSONAL_ID]"),
    ("địa chỉ của tôi là 12 Lê Lợi, Quận 1", "địa chỉ của tôi là [ADDRESS]"),
    ("địa chỉ (12 Lê Lợi, Quận 1)", "địa chỉ ([ADDRESS])"),
    ("địa chỉ: ấp 3, xã Tân Phú, huyện Đức Hòa", "địa chỉ: [ADDRESS]"),
    ("ở thôn Đông, xã An Bình", "ở [ADDRESS]"), ("trụ sở: KCN Tân Bình, lô 5", "trụ sở: [ADDRESS]"),
    ("ship về 12 Lê Lợi, Quận 1", "ship về [ADDRESS]"),
    ("kiểm tra địa chỉ, địa chỉ: 12 Lê Lợi, Quận 1", "kiểm tra địa chỉ, địa chỉ: [ADDRESS]"),
    ("full_name = 'John Smith'", "full_name = '[CUSTOMER_NAME]'"), ("người nhận: Kpa Hồng", "người nhận: [CUSTOMER_NAME]"),
    ("tên KH: vương huy huy", "tên KH: [CUSTOMER_NAME]"), ("khách có tên: hoa", "khách có tên: [CUSTOMER_NAME]"),
    ("khách hàng (Kpa Thị Hồng)", "khách hàng ([CUSTOMER_NAME])"), ("khách hàng\nJohn Smith", "khách hàng\n[CUSTOMER_NAME]"),
    ("mình là Kpa Hồng", "mình là [PERSON_NAME]"), ("bác sĩ Nguyễn huy huy", "bác sĩ [PERSON_NAME]"),
    ("báo chị Hoa nhé", "báo chị [PERSON_NAME] nhé"), ("author = 'John Smith'", "author = '[PERSON_NAME]'"),
    ("Lý Thị Hoa", "[PERSON_NAME]"),
])
def test_other_ways_to_write_personal_data(text, expected):
    r = redact(text)
    assert (r.status, r.texts) == ("redacted", [expected])


# Che hoặc chặn các câu này sẽ làm model hiểu sai yêu cầu.
@pytest.mark.parametrize("text", [
    # Điều kiện nghiệp vụ
    "khách hàng Kim Cương giảm 10%", "Khách hàng: VIP, Vàng, Bạc", "Khách Hàng Doanh Nghiệp giảm 7%",
    "chuyển khoản 1000000000 thì giảm 15%", "số dư tài khoản 1000000000", "Đơn ở Quận 1 miễn phí ship",
    "ship đến TP HCM giảm 5%", "khách sinh ngày 01/01 giảm 5%", "khách sinh năm 2005 trở lên giảm 5%",
    "đơn 0123456789 đồng",
    # Thuật ngữ, vai trò, tên class, địa danh
    "Lý Thuyết Đồ Thị", "Lưu Dữ Liệu Khách", "Bảng Lương Nhân Viên", "Đào Tạo Nhân Viên", "Cao Đẳng Công Nghệ",
    "tôi là Data Engineer", "tôi là Lập Trình Viên", "gửi cho Service Order", "tên là Tổng Doanh Thu",
    "cho khách Đặt Hàng Online", "Thái Bình Dương", "Phan Thiết", "Vương Quốc Anh", "anh Ta Nói", "ông Già Noel",
    "Tách họ tên: họ, tên đệm, tên",
    # Vị trí trong bài
    "ở 3 Chế Độ Khác Nhau", "lỗi ở số 5 Trong Danh Sách", "lưu ở nhà Kho A", "ở tỉnh Nào cũng được",
    # Mã kỹ thuật
    "uuid 20150b82-4bcf-492c-8022-0594751793f5", "phase 0.0123456789", "0x0912345678", "git@github.com:user/repo.git",
    "pip install torch@2.1.0.post1", "Kiểm tra email user@example.com có hợp lệ không",
    "token = 'access_token_2024_v1'", "password=args.password1", "cache key: user123order456item789",
    "token count = 128000tokens", "https://user:pass@example.com", "password: min8chars",
    "hash mật khẩu 100000 lần",
    # Nói về chủ đề, không phải tài liệu mật
    "Viết hàm kiểm tra tài liệu mật", "confidential = True", "confidential computing là gì",
])
def test_meaning_is_kept(text):
    r = redact(text)
    assert (r.status, r.texts) == ("safe", [text])


def test_confidential_document_is_still_blocked():
    assert redact("Viết hàm kiểm tra tài liệu mật sau: doanh thu quý 4").status == "blocked"
    assert redact("Confidential: doanh thu quý 4").status == "blocked"
