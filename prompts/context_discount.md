Quy tắc tính discount theo giá trị đơn hàng (đồng):
- Dưới 1.000.000: 0%
- Từ 1.000.000 đến dưới 5.000.000: 5%
- Từ 5.000.000 đến dưới 10.000.000: 10%
- Từ 10.000.000: 15%
- Ngày lễ 01/01, 30/04, 01/05, 02/09 (mọi năm): cộng thêm 5% nếu đơn từ 1.000.000
- Tổng discount tối đa 18%
- Số tiền giảm làm tròn xuống đến đồng, tính bằng số nguyên, không dùng float
- Giá trị đơn hàng âm: raise ValueError

Hàm phải có đúng tên và tham số sau, trả về số tiền giảm:

def calculate_discount(amount: int, order_date: datetime.date) -> int
