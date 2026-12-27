"""Đáp án (test oracle) của bài discount, lấy từ đề bài."""

FUNCTION = "calculate_discount"
NORMAL = "2026-12-15"
# Ngày thường dễ bị nhầm là lễ: 05/01 và 09/02 (đảo ngày/tháng), 01/03 (ngày 1), 29/04 (sát ngày lễ).
NORMAL_DAYS = (NORMAL, "2026-01-05", "2026-02-09", "2026-03-01", "2026-04-29")
# Có một ngày của năm khác, vì ngày lễ áp dụng cho mọi năm.
HOLIDAYS = ("2026-01-01", "2026-04-30", "2026-05-01", "2026-09-02", "2027-09-02")


def discount_amount(amount, percent):
    """Nơi duy nhất quy định làm tròn: round down số tiền giảm. Đang chờ mentor xác nhận."""
    return amount * percent // 100


# (đơn hàng, % ngày thường, % ngày lễ). None nghĩa là phải raise ValueError.
TABLE = [
    (0, 0, 0),
    (999_999, 0, 0),
    (1_000_000, 5, 10),
    (1_234_567, 5, 10),
    (3_000_000, 5, 10),
    (4_999_999, 5, 10),
    (5_000_000, 10, 15),
    (6_500_000, 10, 15),
    (9_999_999, 10, 15),
    (10_000_000, 15, 18),
    (50_000_000, 15, 18),
    (-1, None, None),
]


def cases():
    """Danh sách (amount, ngày, kết quả mong đợi)."""
    result = []
    for amount, normal, holiday in TABLE:
        days = [(day, normal) for day in NORMAL_DAYS] + [(day, holiday) for day in HOLIDAYS]
        for day, percent in days:
            expected = None if percent is None else discount_amount(amount, percent)
            result.append((amount, day, expected))
    return result
