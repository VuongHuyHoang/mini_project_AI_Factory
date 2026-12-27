# Báo cáo JSON

> Sinh tự động lúc 27/12/2026 20:11 (giờ Việt Nam) bằng `python -m src.cli report`. Không sửa tay.

## Validator bắt 4 loại lỗi

| Output thử | Mong đợi | Validator trả về | Kết quả |
|---|---|---|---|
| Hợp lệ | không lỗi | không lỗi | đạt |
| Thiếu dấu đóng ngoặc | syntax | syntax | đạt |
| Thiếu trường `code` | missing_field | missing_field | đạt |
| `task_type` là `deploy` | enum | enum | đạt |
| `summary` dài 501 ký tự | length | length | đạt |

## Kết quả JSON trong các lần chạy

| Log | Yêu cầu gọi LLM | Hợp lệ | Vẫn lỗi sau retry | Lỗi API | Tổng retry | Lỗi đã gặp |
|---|---|---|---|---|---|---|
| gemini-v1 | 7 | 7 | 0 | 0 | 4 | syntax x2, other x1, length x1 |
| gemini-v2 | 7 | 7 | 0 | 0 | 1 | length x1 |
| groq-v2 | 7 | 7 | 0 | 0 | 1 | syntax x1 |
| mock-v2 | 11 | 10 | 1 | 0 | 3 | syntax x4 |

Log `mock` có 2 tình huống cố ý trả JSON lỗi để kiểm tra retry.
