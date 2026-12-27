"""Nhận diện tên người và địa chỉ.

Che nhầm thuật ngữ hay điều kiện nghiệp vụ sẽ làm model hiểu sai yêu cầu, nên tên và địa chỉ
chỉ được che khi câu có dấu hiệu rõ: có nhãn, có họ phổ biến, hoặc có số nhà.
"""
import re

I = re.IGNORECASE

# --- Tên người ---

SURNAMES = set("Nguyễn Nguyen Trần Tran Lê Phạm Pham Hoàng Huỳnh Huynh Phan Đặng Bùi Ngô Đinh Trương Vương Vuong "
               "Trịnh Trinh Quách".split())
# Họ trùng với từ thông thường (Hồ Sơ, Lưu File). Không có nhãn thì phải có chữ lót Thị, Văn mới coi là tên.
COMMON_WORD_SURNAMES = set("Hồ Lý Vũ Võ Đỗ Dương Mai Cao Lâm Đào Đoàn Le Lương Lưu Tạ Tô Châu Hà Thái Tôn".split())
MIDDLE_NAMES = {"thị", "văn", "thi", "van", "nữ"}

# Gặp các từ này thì tên dừng lại
STOP_WORDS = set((
    "cần can muốn muon với voi mua có co và va ở tại tai đang dang đã sẽ thì thi để de cho từ tu đến den trong ngoài "
    "được duoc không khong khi nếu neu mà vào vao ngày đơn don đặt dat hàng hang giảm giam giá gia tính tinh tổng "
    "là la của cua này nay hãy hay giúp giup nhé phải phai bắt bat chuỗi chuoi trường truong kiểu kieu tối toi tùy "
    "một nhập nhap khóa khoá kiểm danh lấy nhận gì gi rỗng rong thân tiềm doanh cá mới cũ vãng cao dài sau dưới trên họ tên đệm "
    "none null str string text varchar input vip").split())
# Từ hay gặp trong thuật ngữ, vai trò, tên class viết hoa
TECH_WORDS = set((
    "hàm lớp bảng tổng tiền đơn hàng khách liệu trình kỹ sản hệ phòng miền giáo sinh lịch "
    "class file json data order service engineer developer manager product user admin system api server online model "
    "team group department company taxi script test").split())
# "khách hàng thân thiết", "anh ta", "tôi là lập trình viên"
NOT_FIRST_WORDS = set("mua thân tiềm doanh cá mới cũ vãng vàng bạc đồng thường sỉ lẻ quen ta bé già ấy nội ngoại em "
                      "viết xã công nhân sạn quan mời".split())
NOT_NAMES = ("hồ chí minh", "phạm vi", "hoàng sa", "phan mem", "phan loai", "phan thiết", "phan rang", "vương quốc",
             "kim cương", "bạch kim", "duy nhất", "thái bình", "châu á")

IS = r"[ \t]*(?:[:=]|(?:là|la)\b[ \t]*:?)[ \t]*[\"']?"
KH = r"(?:khách|khach)(?: hàng| hang)?"
# Nhãn chắc chắn là tên người: che cả tên viết thường
NAME_LABEL = re.compile(
    r"\b(?:(?:" + KH + r"|người mua|nguoi mua)(?: nam| nữ| nu)?(?: có| co)?(?: họ| ho)? (?:tên|ten)|"
    r"(?:tên|ten) (?:người mua|nguoi mua|người nhận|người đặt|của khách|kh\b|" + KH + r")|"
    r"(?:họ|ho)(?: và| va)? (?:tên|ten)(?: " + KH + r")?)" + IS, I)
# Nhãn chỉ khách hàng, nhưng phía sau có thể là hạng khách hoặc điều kiện
CUSTOMER_SIGNED = re.compile(
    r"\b(?:" + KH + r"(?: nam| nữ)?|(?:họ|ho)(?: và| va)? (?:tên|ten)|(?:tên|ten) " + KH + r"|"
    r"customer(?:[_ ]name)?|full[_ ]?name|người (?:mua|đặt|nhận|gửi)|kh)[\"']?" + IS, I)
CUSTOMER = re.compile(
    r"\b(?:(?:khách|khach)(?: hàng| hang| quen| sỉ| lẻ)?(?: nam| nữ)?(?:(?: có| co)? (?:tên|ten))?|"
    r"(?:họ|ho)(?: và| va)? (?:tên|ten)|người (?:mua|đặt|nhận))(?:[ \t]*\(|[ \t]*\n[ \t]*|[ \t]+)", I)
PERSON = re.compile(
    r"\b(?:tôi là|toi la|mình là|em là|(?:tôi|mình|em) tên(?: là)?|gửi cho|gui cho|anh|chị|ông|bà|cô|chú|thầy|sếp|"
    r"bác sĩ|đồng nghiệp|mentor|liên hệ|bạn)(?:[ \t]*\(|(?:[ \t]*:)?[ \t]+)", I)
AUTHOR = re.compile(r"\bauthor[\"']?\s*[:=]\s*[\"']?", I)
# "tên" cũng hay dùng cho tên hàm, tên class nên yêu cầu có họ phổ biến hoặc chữ có dấu
TITLE = re.compile(r"\b(?:tên|ten)(?: tôi| toi)?" + IS, I)
# Xưng hô viết thường, theo sau là đúng một chữ viết hoa: "chị Hoa"
HONORIFIC = re.compile(r"(?<!tiếng )\b(?:anh|chị|ông|bà|cô|chú|thầy|sếp) ")
UNLABELLED = re.compile(r"\b(?=[A-ZĐÀ-Ỹ])")
WORD_RUN = re.compile(r"[^\W\d_]+\b(?!\w)(?: [^\W\d_]+\b(?!\w)){0,4}")


def _title_count(words, allow_upper):
    n = 0
    while n < len(words) and words[n].lower() not in TECH_WORDS and (
            words[n].istitle() or allow_upper and words[n].isupper()):
        n += 1
    return n


def _words(text, pos):
    match = WORD_RUN.match(text, pos)
    if not match:
        return []
    phrase = match.group().lower()
    words = match.group().split(" ")
    return [] if phrase.startswith(NOT_NAMES) or words[0].lower() in NOT_FIRST_WORDS else words


def _length(words, n):
    return len(" ".join(words[:n]))


def title_name(minimum=2, allow_upper=False, need_accent=False):
    """Tên viết hoa đầy đủ."""
    def measure(text, pos):
        words = _words(text, pos)
        n = _title_count(words, allow_upper)
        if n < minimum or need_accent and " ".join(words[:n]).isascii():
            return 0
        return _length(words, n)
    return measure


def loose_name(trusted=False, signed=False):
    """Tên có chữ viết thường. trusted: nhãn chắc chắn là tên người nên không cần họ phổ biến."""
    def measure(text, pos):
        words = _words(text, pos)
        if not words or words[0].lower() in STOP_WORDS | TECH_WORDS:
            return 0
        n = _title_count(words, allow_upper=True)
        if n < 3:  # đã có 2 từ viết hoa thì chỉ thêm 1 từ viết thường
            for word in words[n:3 if n == 2 else 4]:
                if not word.islower() or word in STOP_WORDS | TECH_WORDS:
                    break
                n += 1
        first = words[0].title()
        if trusted:
            # Một chữ viết thường thì chỉ nhận khi không có gì theo sau
            ok = n >= 2 or words[0].istitle() or n == 1 and len(words) == 1
        else:
            capital = words[0].istitle() or words[0].isupper()
            ok = n >= 2 and first in SURNAMES and (capital or signed or n >= 3) or (
                n >= 3 and capital and first in COMMON_WORD_SURNAMES)
        return _length(words, n) if ok else 0
    return measure


def single_name(text, pos):
    """Đúng một chữ viết hoa sau xưng hô."""
    words = _words(text, pos)
    return len(words[0]) if words and _title_count(words, False) == 1 and len(words[0]) > 1 else 0


def bare_name(text, pos):
    """Không có nhãn: phải bắt đầu bằng họ phổ biến."""
    words = _words(text, pos)
    if not words:
        return 0
    n = min(_title_count(words, words[0].isupper()), 4)
    first = words[0].title()
    ok = n >= 2 and first in SURNAMES or (
        n >= 3 and first in COMMON_WORD_SURNAMES and words[1].lower() in MIDDLE_NAMES)
    return _length(words, n) if ok else 0


# (loại, nhãn, hàm đo độ dài tên ngay sau nhãn), chạy theo thứ tự
NAME_RULES = [
    ("customer_name", NAME_LABEL, loose_name(trusted=True)),
    ("customer_name", CUSTOMER_SIGNED, loose_name(signed=True)),
    ("customer_name", CUSTOMER_SIGNED, title_name(allow_upper=True)),
    ("customer_name", CUSTOMER, loose_name()),
    ("customer_name", CUSTOMER, title_name()),
    ("person_name", TITLE, loose_name(signed=True)),
    ("person_name", TITLE, title_name(need_accent=True)),
    ("person_name", AUTHOR, title_name()),
    ("person_name", PERSON, loose_name()),
    ("person_name", PERSON, title_name()),
    ("person_name", HONORIFIC, single_name),
    ("person_name", UNLABELLED, bare_name),
]

# --- Địa chỉ ---

_OWNER = r"(?: của (?:tôi|mình|em|anh|chị|khách hàng|khách))?"
ADDRESS_LABEL = re.compile(
    r"(?:địa chỉ|dia chi|\baddress|trụ sở)(?: (?:giao hàng|nhận hàng|khách hàng|công ty|nhà|giao hang|khach hang|nha))?"
    r"[\"']?" + _OWNER + r"\s*(?:[:=(-]|(?:là|la|ở|tại)\b)?\s*[\"']?", I)
# Nói rõ là nơi ở hoặc nơi giao: "12 Nguyễn Trãi" là đủ
ADDRESS_VERB = re.compile(
    r"\b(?:(?:sống|cư trú|thường trú|tạm trú|ngụ)(?: (?:tại|ở))?|(?:giao|ship|gửi)(?: hàng)? (?:tới|đến|về)|"
    r"nhà(?= số)|quê ở|nhà ở)[ \t]*:?[ \t]+", I)
# "ở" dùng cho mọi vị trí ("ở 3 chế độ") nên cần thêm quận, phường, hoặc số nhà có dấu /
ADDRESS_AT = re.compile(r"\bở[ \t]+", I)
HOUSE_NUMBER = re.compile(r"\d+[A-Za-z]?(?:[/-]\d+[A-Za-z]?)*,?|[Pp]\.?\d{2,}")
ADMIN_WORDS = {"ngõ", "ngách", "hẻm", "đường", "phố", "phường", "quận", "xã", "huyện", "thôn", "ấp", "xóm", "tp",
               "tp.", "p.", "q.", "kcn", "tòa", "toà", "lô"}
ADDRESS_WORDS = ADMIN_WORDS | {"nhà", "tỉnh", "thành", "thị", "trấn", "chung", "cư", "khu"}
ADMIN = re.compile(r"(?:^|[ ,])(?:" + "|".join(sorted(map(re.escape, ADMIN_WORDS), key=len, reverse=True)) +
                   r")(?:[ .]|\d)", I)
# Địa chỉ viết thường: số nhà, tên đường, rồi quận/phường...
LOWER_ADDRESS = re.compile(
    r"\d+[a-z]?(?:/\d+[a-z]?)*(?: [^\W\d_]+){1,4}(?:, ?(?:(?:tp\.?|thành phố|tỉnh) [^\W\d_]+(?: [^\W\d_]+){0,2}|"
    r"(?:quận|phường|huyện|xã|q\.|p\.) ?(?:\d+|[^\W\d_]+(?: [^\W\d_]+)?)))+")
ADDRESS_TEXT = re.compile(r"[^\n\"')]{1,200}")


def address(strength):
    """strength: "label" có nhãn địa chỉ, "verb" có động từ như giao tới, "at" chỉ có chữ "ở"."""
    def measure(text, pos):
        match = ADDRESS_TEXT.match(text, pos)
        if not match:
            return 0
        rest = match.group()
        lower = LOWER_ADDRESS.match(rest)
        if lower and (strength != "at" or "/" in lower.group() or ADMIN.search(lower.group())):
            return lower.end()
        words = rest.split(" ")
        start = words[0].lower()
        numbered = bool(HOUSE_NUMBER.fullmatch(words[0])) or start == "số"
        if not numbered and start not in ADDRESS_WORDS:
            return 0
        n = names = 0
        for word in words:
            bare = word.strip(".,;").lower()
            if bare in TECH_WORDS and bare not in {"phòng"}:
                break
            is_name = word[:1].isupper() or word.lower() in ADDRESS_WORDS
            if not (is_name or word[:1].isdigit() or word.lower() == "số"):
                break
            n += 1
            names += is_name
            if word.endswith((".", ";")) and word.lower() not in ADDRESS_WORDS:
                break
        found = " ".join(words[:n])
        # Chỉ có số ("địa chỉ 12 ký tự") hoặc chỉ có chữ thường ("ở thành phần") thì không phải địa chỉ
        if not names or found.islower() and not any(c.isdigit() for c in found):
            return 0
        if strength != "label":
            has_admin = bool(ADMIN.search(found))
            detailed = numbered or start in {"thôn", "ấp", "xóm", "kcn", "chung", "lô"} and "," in found
            # Chỉ có quận hoặc thành phố thì thường là điều kiện: "ship đến TP HCM giảm 5%"
            if not detailed or not (has_admin or "/" in words[0] or strength == "verb" and names >= 2):
                return 0
        return len(found.rstrip(".,; "))
    return measure


ADDRESS_RULES = [
    ("address", ADDRESS_LABEL, address("label")),
    ("address", ADDRESS_VERB, address("verb")),
    ("address", ADDRESS_AT, address("at")),
]
