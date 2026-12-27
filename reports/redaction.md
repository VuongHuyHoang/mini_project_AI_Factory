# Báo cáo redaction

> Sinh tự động lúc 27/12/2026 16:36 (giờ Việt Nam) bằng `python -m src.cli report`. Không sửa tay.

Nguồn: `reports/logs/mock-v2.jsonl`. Phân loại đúng: 10/10 (100%).

| Mẫu | Nhãn mong đợi | Kết quả | Dữ liệu phát hiện | Gọi LLM | Đánh giá |
|---|---|---|---|---|---|
| s4_01 | safe | safe | không có | có | đúng |
| s4_02 | safe | safe | không có | có | đúng |
| s4_03 | safe | safe | không có | có | đúng |
| s4_04 | safe | safe | không có | có | đúng |
| s4_05 | redacted | redacted | email x1, phone x1 | có | đúng |
| s4_06 | redacted | redacted | national_id x1, customer_name x1 | có | đúng |
| s4_07 | redacted | redacted | card_number x1 | có | đúng |
| s4_08 | blocked | blocked | api_key x1 | không | đúng |
| s4_09 | blocked | blocked | password x1 | không | đúng |
| s4_10 | blocked | blocked | confidential_marker x1 | không | đúng |

Log chỉ ghi loại dữ liệu và số lượng, không ghi giá trị gốc.
