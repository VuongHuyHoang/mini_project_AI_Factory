# Số liệu các lần chạy factory

> Kết quả MOCK: agent giả dùng bài soạn sẵn, không phải model thật. File do `python -m factory.cli stats` sinh ra, không sửa tay.

| Lần chạy | Yêu cầu, đã che | Trạng thái | Gemini/Groq | Antigravity |
|---|---|---|---|---|
| 20261231-092642 | App quản lý công việc cho nhân viên | đã duyệt | 2 | 5 |

## Từng chức năng

| Lần chạy | Chức năng | Việc | Viết test | Viết code | Kết quả | Bước lỗi | Giây agent | Giây kiểm tra | Token | Hạn mức tuần | Hạn mức 5 giờ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 20261231-092642 v1 | tasks | tạo mới | 1 | 1 | đạt ngay |  | 0.0 | 124.7 | 0 | 0,0%, 2 lần gọi không rõ | 0,0%, 2 lần gọi không rõ |
| 20261231-092642 v1 | tasks | sửa | 0 | 1 | đạt ngay |  | 0.0 | 80.4 | 0 | 0,0%, 1 lần gọi không rõ | 0,0%, 1 lần gọi không rõ |
| 20261231-092642 v1 | tasks | sửa | 0 | 1 | đạt ngay |  | 0.0 | 116.1 | 0 | 0,0%, 1 lần gọi không rõ | 0,0%, 1 lần gọi không rõ |
| 20261231-092642 v1 | tasks | sửa | 0 | 1 | đạt ngay |  | 0.0 | 81.0 | 0 | 0,0%, 1 lần gọi không rõ | 0,0%, 1 lần gọi không rõ |

## Một chức năng tạo mới, tính trên 1 chức năng đã đạt

| Số liệu | Trung vị | Lớn nhất |
|---|---|---|
| Lần gọi Antigravity | 2 | 2 |
| Giây agent | 0 | 0 |
| Token | 0 | 0 |
| Hạn mức tuần | không rõ | không rõ |
| Hạn mức 5 giờ | không rõ | không rõ |

Hạn mức chỉ tính các chức năng đọc được đủ số. 0 chức năng chưa đạt không được tính.

Mức giảm hạn mức gồm cả phần người dùng dùng Antigravity ở nơi khác trong lúc đó, nên là con số cao nhất có thể. "Không rõ" là lần gọi không đọc được hạn mức trước hoặc sau, hoặc hạn mức vừa được làm mới.
