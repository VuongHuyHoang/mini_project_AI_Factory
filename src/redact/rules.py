"""Quy tắc regex cho khóa bí mật, tài liệu mật và các loại số định danh."""
import re

I = re.IGNORECASE

# --- Loại bị chặn: có một trong các loại này thì dừng pipeline ---

OWNER = r"(?:[ \t]+(?:của|cua)[ \t]+(?:tôi|toi|mình|minh|em|anh|chị|bạn|khách hàng|khách))?"
IS = r"(?:[:=]|(?:là|la|is)\b)"
# Dấu nối lỏng: khoảng trắng, xuống dòng, ngoặc, gạch nối. Chỉ dùng khi giá trị trông rõ là khóa hoặc mật khẩu.
LOOSE_SEP = r"[\"']?(?:\s*" + IS + r"\s*:?\s*|\s*[(\[]\s*|-|\s+)[\"']?"

KEY_LABEL = (r"(?:api[_ -]?key|access[_ -]?key|account[_ -]?key|private[_ -]?key|secret|token|khóa api|khoá api|"
             r"khoa api|khóa bí mật|mã bí mật|session[_ -]?id|\bsid)")
# Tên biến kiểu access_token_2024_v1, không phải khóa thật
NOT_IDENTIFIER = (r"(?!(?=[a-z_]*(?:token|key|secret|name|type|cache))"
                  r"[a-z]+(?:_(?:[a-z]+|v?\d{1,4}))+(?![\w-]))")

PASS_LABEL = r"(?:password|passwd|pwd|passphrase|passcode|(?<![a-z])pass|\bmk|mật khẩu|mat khau)"
ALGORITHM = r"(?!\S*(?:sha|md5|bcrypt|argon|pbkdf|base64|utf|char|int))"
# args.password1, min8chars: tham số hoặc ràng buộc, không phải mật khẩu
NOT_VALUE = r"(?!(?:args|self|request|config|os|settings|env|data|form|user|params|opts|options)\.|(?:min|max)\d)"
TYPE_WORDS = (r"(?!(?:string|required|optional|truong|should|cannot|contains?|length|minimum|maximum|varchar|boolean|"
              r"integer|hashed|encrypted|plaintext|validate|secretstr|password|passwd)\b)")

# "Viết hàm kiểm tra tài liệu mật" chỉ nói về chủ đề. Phải đứng cuối toàn bộ nội dung mới được bỏ qua.
TOPIC_ONLY = "(?!(?:" + "|".join(
    f"(?<={verb} tài liệu mật)" for verb in ("kiểm tra", "phát hiện", "nhận diện", "phân loại", "lọc")
) + r")[\s.?!]*\Z)"

BLOCK_RULES = {
    "private_key": [
        re.compile(r"-{4,5} ?BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)? ?-{4,5}|PuTTY-User-Key-File-\d"),
    ],
    "api_key": [
        re.compile(r"\b(?:sk-[\w-]{16,}|AIza[\w-]{30,}|AKIA[0-9A-Z]{16}|gsk_\w{20,}|gh[pousr]_\w{20,}|"
                   r"github_pat_\w{20,}|[sr]k_(?:live|test)_\w{10,}|xox[abeoprs]-[\w-]{10,}|"
                   r"hf_[A-Za-z0-9]{20,}|npm_[A-Za-z0-9]{30,})"),
        re.compile(r"\beyJ[\w-]{8,}\.[\w-]{8,}"),  # JWT
        re.compile(r"\bBearer\s+(?!eyJ)(?=\S*\d)[\w.~+/-]{16,}", I),
        re.compile(r"Authorization[\"']?\s*[:=]\s*[\"']?Basic\s+[A-Za-z0-9+/]{8,}", I),
        # Có nhãn và có chữ số. Không bắt lời gọi hàm như `token = get_token_v2()`.
        re.compile(KEY_LABEL + r"[\"']?\s*" + IS + r"\s*[\"']?" + NOT_IDENTIFIER +
                   r"(?=[\w+/-]*\d)[\w+/-]{12,}(?![\w+/(\[-])", I),
        # Dấu nối lỏng: "token của tôi abc123...", "api key (abc123...)"
        re.compile(KEY_LABEL + OWNER + LOOSE_SEP + r"(?=[a-z]*\d)(?=\d*[a-z])[a-z0-9]{12,}(?![\w(\[])", I),
        # Có vài từ xen giữa: "secret key: ..."
        re.compile(KEY_LABEL + r"(?![ \t]+(?:count|limit|length|type|size|usage)\b)(?:[ \t]+[^\W\d_]+){1,3}[ \t]*" + IS +
                   r"\s*[\"']?(?=[a-z]*\d)[a-z0-9]{12,}(?![\w(\[])", I),
        # Nhãn chỉ có chữ "key" thì giá trị phải dài và liền một khối.
        re.compile(r"(?<!api )(?<!cache )(?<!sort )(?<!primary )(?<!foreign )\bkey\b[^\n\d:=]{0,15}" + IS +
                   r"\s*[\"']?(?=[a-z]*\d)[a-z0-9]{20,}(?![\w(\[])", I),
        # Khóa toàn chữ trong nháy, trừ chuỗi mẫu như YOUR_API_KEY.
        re.compile(KEY_LABEL + r"[\"']?\s*[:=]\s*([\"'])"
                   r"(?![a-z]*(?:your|example|placeholder|changeme|replace|xxxx))[a-z]{16,}\1", I),
        # Khóa toàn chữ không có nháy: phải lẫn hoa thường và không phải tên class như BaseAuthToken.
        re.compile(r"(?i:" + KEY_LABEL + r")\s*[:=]\s*(?![a-z]*(?:[A-Z]+[a-z]+){2,}\b)"
                   r"(?=[a-z]*[A-Z])(?=[A-Z]*[a-z])[A-Za-z]{16,}(?![\w(\[.])"),
    ],
    "password": [
        # Giá trị nằm trong nháy, hoặc có chữ số. Không bắt `password = input()`.
        re.compile(PASS_LABEL + r"[\"']?\s*" + IS + r"\s*" + NOT_VALUE +
                   r"(?:[\"'][^\"'\n]{4,}[\"']|(?=\S*\d)[^\s\"'()\[\]]{6,}(?![\w(\[.]))", I),
        # Có vài từ xen giữa: "mật khẩu admin là ...", "pass wifi: ...", "password is: ...".
        re.compile(r"(?:password|passwd|passphrase|\bpass|mật khẩu|mat khau)(?:[ \t]+[^\W\d_]+){1,3}[ \t]*"
                   r"(?:[:=]|(?<= là)|(?<= la)|(?<= is))\s*" + ALGORITHM +
                   r"(?=\S*\d)(?=\S*[a-z])[^\s\"'()\[\]]{6,}(?![\w(\[.])", I),
        # Dấu nối lỏng: "mật khẩu Demo98765", "mật khẩu (Demo98765)", "mật khẩu 12345678"
        re.compile(r"(?:mật khẩu|mat khau|password|passcode|passphrase|\bmk|\bpwd)" + OWNER + LOOSE_SEP + ALGORITHM + NOT_VALUE +
                   r"(?:(?=\S*\d)(?=\S*[a-z])[\w@#$!%^&*-]{8,}|\d{6,12})"
                   r"(?![\w(\[]|\.\w|\s*(?:lần|vòng|ký tự|đồng))", I),
        # Mã PIN, OTP, CVV. Không bắt "pin 5000 mAh" hay "OTP 300 giây".
        re.compile(
            r"(?:\b(?:mã|ma) pin\b|\bmã xác (?:thực|minh)\b|\bpin\b(?=\s*(?:[:=]|là\b))|\botp\b|\bcvv2?\b|\bcvc\b)"
            r"[\"']?\s*" + IS + r"?\s*[\"']?\d{3,8}(?!\w|\.\d|\s*(?:giây|phút|ký tự|số|mah))", I),
        # Mật khẩu toàn chữ không dấu: chỉ bắt sau nhãn tiếng Việt, vì `password: str` là code bình thường.
        re.compile(r"(?:mật khẩu|mat khau)" + OWNER + r"\s*(?:[:=]|là\b|la\b)\s*" + TYPE_WORDS +
                   r"[a-z]{6,}(?![\w(\[]|\.\w)", I),
        # Mật khẩu trong đường dẫn, ví dụ postgres://user:matkhau@host. Bỏ qua {password} và user:pass.
        re.compile(r"://(?!user(?:name)?:pass(?:word)?@)[^\s:/@]*:(?![{<$*%\[])[^\s/@]+@"),
    ],
    "confidential_marker": [
        re.compile(
            r"\bconfidential\b(?!\s*(?:=|:\s*bool\b|computing\b))|\binternal (?:use )?only\b|\btop secret\b|"
            r"tuyệt mật|tuyet mat\b|tối mật|tài liệu mật(?! khẩu)" + TOPIC_ONLY + r"|tai lieu mat\b(?! khau)|"
            r"lưu hành nội bộ|luu hanh noi bo|tài liệu nội bộ|tai lieu noi bo|bí mật kinh doanh|bi mat kinh doanh|"
            r"không phổ biến ra ngoài", I),
    ],
}

# Mật khẩu toàn chữ sau nhãn tiếng Anh: chỉ bắt trong nội dung yêu cầu,
# vì trong code `password = something` thường là tên biến.
REQUEST_PASSWORD = re.compile(
    r"(?:password|passwd|pwd|passphrase|passcode|(?<![a-z])pass|\bmk)[\"']?(?:\s*[:=]|"
    r"[ \t]+(?:của|cua)[ \t]+(?:tôi|toi|mình|minh|em)[ \t]+(?:là|la)\b)\s*" + TYPE_WORDS + r"[a-z]{6,}(?![\w(\[]|\.\w)", I)

# --- Loại bị che ---

# Bỏ qua địa chỉ mẫu như user@example.com, vì đó là ví dụ trong yêu cầu chứ không phải người thật.
EMAIL = re.compile(
    r"(?<![\w.+-])(?!(?:user|username|name|ten|email|test|pass|password)@(?:example|domain|email|test)\.)(?!git@)"
    r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[^\W\d_]{2,}(?![\w-])", I)
CARD = re.compile(r"(?<!\d)(?:\d{4}(?:\.\d{4}){3}|\d(?:[ -]?\d){12,18})(?!\d)")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b")
# CCCD 12 số bắt đầu bằng 0, viết liền hoặc chia nhóm 3 số, 4 số.
NATIONAL_ID = re.compile(
    r"(?<![\w.-])0(?:\d{11}|\d{2}([ .-])\d{3}\1\d{3}\1\d{3}|\d{3}([ .-])\d{4}\2\d{4}(?!\2\d))(?!\w)")
# Di động 10 số, máy bàn 02x 11 số. Không bắt phần thập phân (0.0123456789), số hex và số tiền.
PHONE = re.compile(
    r"(?<!\d)(?<!\d\.)(?<!0x)(?:\(0\d{1,3}\)(?:[ .-]?\d){7,8}|02\d(?:[ .-]?\d){8}|"
    r"(?:\(\+84\)|\+84|0084|0)(?:[ .-]?\d){9})(?!\d)(?!\s*(?:đồng|vnd|vnđ)\b)", I)
UUID = re.compile(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", I)

# Các loại dưới đây chỉ là dãy số bình thường nên phải có nhãn đứng trước. Nhóm 1 là phần giữ lại.
GAP = r"(?:[^\d\n,;]{0,20}?|[ \t:=]*\n[ \t]*[\"']?)"
# Nhãn dễ trùng từ thông thường thì giá trị phải đứng ngay sau.
CLOSE = (r"[\"']?" + OWNER + r"(?:[ \t]+(?:số|so|no|number)\b\.?)?"
         r"(?:[ \t]*(?:[:=(\[-]|(?:là|la|is)\b[ \t]*:?)?[ \t]*|[ \t:=]*\n[ \t]*)[\"']?")
# Số tài khoản không kết thúc bằng nhiều số 0 và không đi kèm đơn vị tiền
NOT_MONEY_BEFORE = r"(?!\d*0{5}(?!\d))"
NOT_MONEY_AFTER = r"(?![ -]?\d)(?!\s*(?:đồng|dong|vnd|vnđ|đ)\b)"
BANKS = (r"vietcombank|vcb|techcombank|tcb|bidv|vietinbank|agribank|mb ?bank|acb|sacombank|vpbank|tpbank|vib|shb|"
         r"hdbank")
DATE = (r"(?<!\d)(?:\d{1,2} tháng \d{1,2}(?:,? năm)? \d{4}|\d{1,4}([/. -])\d{1,2}\2\d{1,4}|\d{8}|"
        r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* \d{1,2},? \d{4})(?!\d)")

LABELLED = [
    # CCCD 12 số hoặc CMND 9 số
    ("national_id", re.compile(
        r"((?:cccd|cmnd|căn cước|can cuoc|chứng minh (?:nhân dân|thư)|chung minh (?:nhan dan|thu)|"
        r"số định danh|so dinh danh|\bcc\b)" + GAP + r")(?<!\d)(?:\d(?:[ ./-]?\d){11}|\d(?:[ ./-]?\d){8})(?!\d)", I)),
    # Mã số thuế, bảo hiểm, bằng lái
    ("personal_id", re.compile(
        r"((?:mã số thuế|ma so thue|\bmst|\btax (?:code|id)|\bbhxh|\bbhyt|bảo hiểm (?:xã hội|y tế)|\bgplx|"
        r"bằng lái(?: xe)?|giấy phép lái xe)" + GAP + r")(?:\b[a-z]{2})?(?<!\d)\d(?:[ .-]?\d){7,14}(?!\d)", I)),
    ("personal_id", re.compile(
        r"((?:biển số|bien so|\bbks|license plate)" + GAP + r"|\bxe" + CLOSE + r")"
        r"\b(?:\d{2}[ -]?[a-z]{1,2}\d?[ -.]{0,3}\d{3}\.?\d{1,2}|\d{2}-[a-z]{2}-\d{3}-\d{2})(?!\d)", I)),
    ("personal_id", re.compile(r"(\bvisa" + GAP + r")\b[a-z]\d{7,8}\b", I)),
    ("card_number", re.compile(
        r"((?:\bthẻ|\bthe tin dung|\bcard)" + GAP + r")(?<!\d)\d(?:[ .-]?\d){12,18}(?!\d)", I)),
    ("bank_account", re.compile(
        r"((?:\bstk|số tài khoản|so tai khoan|tài khoản ngân hàng|tai khoan ngan hang|bank[_ ]account|"
        r"account[_ ]n(?:umber|o))" + GAP + r")" + NOT_MONEY_BEFORE + r"\d(?:[ -]?\d){7,15}" + NOT_MONEY_AFTER, I)),
    # "chuyển khoản", "tài khoản" hay đi với số tiền nên cần ít nhất 9 số
    ("bank_account", re.compile(
        r"((?:chuyển khoản|chuyen khoan|(?<!số dư )tài khoản|\btk\b|\b(?:" + BANKS + r")\b)" + GAP + r")" +
        NOT_MONEY_BEFORE + r"\d(?:[ -]?\d){8,15}" + NOT_MONEY_AFTER, I)),
    # Bỏ qua mốc mẫu như 2000-01-01
    ("date_of_birth", re.compile(
        r"((?:ngày sinh|ngay sinh|(?<!phát )sinh ngày|date[ _]of[ _]birth|birthday|(?<![a-z])dob)" + GAP +
        r"|(?:\bborn(?: on)?|(?<!phát )(?<!học )\bsinh)" + CLOSE + r")(?!(?:19|20)\d0-01-01)" + DATE, I)),
    # Năm sinh, trừ khi là điều kiện như "sinh năm 2005 trở lên"
    ("date_of_birth", re.compile(
        r"((?:năm sinh|sinh năm|nam sinh|sinh nam)" + CLOSE + r")(?:19|20)\d{2}(?!\d|[/.-]\d|\s*(?:trở|thì|được|đến))", I)),
    ("employee_id", re.compile(
        r"((?:mã (?:số )?nhân viên|ma (?:so )?nhan vien|mã (?:số )?nv|\bmsnv|employee[_ ]?(?:id|code)|staff[_ ]?id|"
        r"\bbadge)" + CLOSE + r")\b(?:[a-z]{0,6}[-_.]?\d{3,10}(?:-\d{1,6})?|[a-z]\d{2})(?![\w(\[])", I)),
    ("employee_id", re.compile(r"((?:nhân viên|nhan vien)" + CLOSE + r")\b[a-z]{2,6}[-_.]?\d{3,10}(?![\w(\[])", I)),
    ("passport", re.compile(
        r"((?:hộ chiếu|ho chieu|passport)" + GAP + r"|\bHC" + CLOSE + r")\b(?:[a-z]{1,2} ?\d{7,8}|\d{9})\b", I)),
    ("phone", re.compile(
        r"((?:sđt|sdt|\bđt\b|điện thoại|dien thoai|di động|phone|zalo|hotline|\bgọi|\btel\b|mobile)" + GAP + r")"
        r"(?<!\d)(?:84(?:[ .-]?\d){9}|0\d{3}/\d{3}/\d{3}|[35789]\d{8})(?!\d)(?!\s*(?:đồng|vnd|vnđ)\b)", I)),
]
