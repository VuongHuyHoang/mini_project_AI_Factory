from datetime import date


def calculate_discount(amount: int, order_date: date) -> int:
    if amount < 0:
        raise ValueError("Giá trị đơn hàng không được âm")
    if amount < 1_000_000:
        return 0
    percent = 5 if amount < 5_000_000 else 10 if amount < 10_000_000 else 15
    if (order_date.day, order_date.month) in {(1, 1), (30, 4), (1, 5), (2, 9)}:
        percent += 5
    return amount * percent // 100
