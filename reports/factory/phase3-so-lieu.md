# Số liệu các lần chạy factory

> File do `python -m factory.cli stats` sinh ra, không sửa tay.

| Lần chạy | Yêu cầu, đã che | Trạng thái | Gemini/Groq | Antigravity |
|---|---|---|---|---|
| 20261231-095536 | Làm app ghi chép chi tiêu cá nhân. Mỗi khoản có nội dung, số tiền, ngày chi, nhóm chi tiêu và ghi chú. Lọc được theo nhóm chi tiêu. | chờ người dùng dùng thử và duyệt | 3 | 2 |

## Từng chức năng

| Lần chạy | Chức năng | Việc | Viết test | Viết code | Kết quả | Bước lỗi | Giây agent | Giây kiểm tra | Token | Hạn mức tuần | Hạn mức 5 giờ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 20261231-095536 v1 | expenses | tạo mới | 1 | 1 | đạt ngay |  | 268.3 | 137.1 | 136166 | 1,0% | 2,9% |

## Một chức năng tạo mới, tính trên 1 chức năng đã đạt

| Số liệu | Trung vị | Lớn nhất |
|---|---|---|
| Lần gọi Antigravity | 2 | 2 |
| Giây agent | 268.3 | 268.3 |
| Token | 136166 | 136166 |
| Hạn mức tuần | 1,0% | 1,0% |
| Hạn mức 5 giờ | 2,9% | 2,9% |

Hạn mức chỉ tính các chức năng đọc được đủ số. 0 chức năng chưa đạt không được tính.

Mức giảm hạn mức gồm cả phần người dùng dùng Antigravity ở nơi khác trong lúc đó, nên là con số cao nhất có thể. "Không rõ" là lần gọi không đọc được hạn mức trước hoặc sau, hoặc hạn mức vừa được làm mới.
