# Số liệu các lần chạy factory

> File do `python -m factory.cli stats` sinh ra, không sửa tay.

| Lần chạy | Yêu cầu, đã che | Trạng thái | Gemini/Groq | Antigravity |
|---|---|---|---|---|
| 20261231-095536 | Làm app ghi chép chi tiêu cá nhân. Mỗi khoản có nội dung, số tiền, ngày chi, nhóm chi tiêu và ghi chú. Lọc được theo nhóm chi tiêu. | chờ người dùng dùng thử và duyệt | 4 | 2 |
| 20261231-111214 | App góp ý nội bộ cho nhân viên. Mọi người đăng góp ý gồm tiêu đề, nội dung và nhóm (môi trường làm việc, quy trình, phúc lợi), ai cũng đọc được. Mọi người bình luận dưới góp ý và bấm ủng hộ, mỗi người một lần. Admin xóa được góp ý và bình luận không phù hợp. | chờ người dùng dùng thử và duyệt | 6 | 6 |

## Từng chức năng

| Lần chạy | Chức năng | Việc | Viết test | Viết code | Kết quả | Bước lỗi | Giây agent | Giây kiểm tra | Token | Hạn mức tuần | Hạn mức 5 giờ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 20261231-095536 v1 | expenses | tạo mới | 1 | 1 | đạt ngay |  | 268.3 | 137.1 | 136166 | 1,0% | 2,9% |
| 20261231-111214 v1 | feedbacks | tạo mới | 1 | 1 | đạt ngay |  | 247.9 | 146.3 | 132568 | 1,0%, 1 lần gọi không rõ | 2,7% |
| 20261231-111214 v1 | comments | tạo mới | 1 | 1 | đạt ngay |  | 225.5 | 162.6 | 125661 | 2,0% | 4,0% |
| 20261231-111214 v1 | supports | tạo mới | 1 | 1 | đạt ngay |  | 192.3 | 165.2 | 104586 | 1,0% | 3,0% |

## Một chức năng tạo mới, tính trên 4 chức năng đã đạt

| Số liệu | Trung vị | Lớn nhất |
|---|---|---|
| Lần gọi Antigravity | 2 | 2 |
| Giây agent | 236.7 | 268.3 |
| Token | 129114 | 136166 |
| Hạn mức tuần | 1,0% | 2,0% |
| Hạn mức 5 giờ | 3,0% | 4,0% |

Hạn mức chỉ tính các chức năng đọc được đủ số. 0 chức năng chưa đạt không được tính.

Mức giảm hạn mức gồm cả phần người dùng dùng Antigravity ở nơi khác trong lúc đó, nên là con số cao nhất có thể. "Không rõ" là lần gọi không đọc được hạn mức trước hoặc sau, hoặc hạn mức vừa được làm mới.
