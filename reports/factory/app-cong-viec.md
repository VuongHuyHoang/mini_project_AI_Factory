# Kết quả lần chạy 20261231-083829

> File do `python -m factory.cli report` sinh ra, không sửa tay.

- Yêu cầu, đã che dữ liệu nhạy cảm: Làm app quản lý công việc cho nhân viên. Mỗi người có danh sách công việc riêng, ghi tên việc, hạn chót và mức ưu tiên, đánh dấu được việc đã xong và lọc theo trạng thái.
- Trạng thái: **đã duyệt**
- Phiên bản đặc tả: 2
- Số lần gọi Gemini/Groq: 3
- Số lần gọi Antigravity: 2
- Chưa thử trên Android

## Chức năng

| Chức năng | Trạng thái | Lần viết test | Lần viết code |
|---|---|---|---|
| tasks | done | 1 | 1 |

## Từng bước

| Giờ | Bước | Chức năng | Lần | Model | Kết quả | Giây | Token | Ghi chú |
|---|---|---|---|---|---|---|---|---|
| 08:38:29 | guard |  |  |  | ok |  |  |  |
| 08:38:37 | analyst |  | 1 | gemini-3.5-flash-lite | ok | 8.2 | 3453 |  |
| 08:45:13 | guard |  |  |  | ok |  |  |  |
| 08:45:29 | revise |  | 1 | openai/gpt-oss-120b | ok | 13.3 | 2327 |  |
| 08:56:36 | approve |  |  |  | approved |  |  |  |
| 08:59:51 | tester | tasks | 1 | gemini-4-neon-medium | ok | 107.3 | 53241 |  |
| 09:00:48 | test_checks | tasks | 1 |  | pass | 56.4 |  |  |
| 09:02:58 | coder | tasks | 1 | gemini-4-neon-medium | ok | 125.9 | 66408 |  |
| 09:04:30 | checks | tasks | 1 |  | pass | 92.0 |  |  |
| 09:05:41 | release |  |  |  | pass | 69.8 |  |  |
| 09:12:43 | accept |  |  |  | accepted |  |  |  |

## Kết quả build và test

09:00:48 test_checks tasks: test_files đạt (0.0s), test_imports đạt (0.0s), test_coverage đạt (0.0s), test_types_api đạt (1.4s), test_types_web đạt (1.5s), test_red đạt (3.3s), test_red_ui đạt (50.2s)

09:04:30 checks tasks: files đạt (0.0s), imports đạt (0.0s), own_tests đạt (2.1s), install đạt (20.8s), install_e2e đạt (1.3s), types_api đạt (1.1s), types_client đạt (4.4s), api_tests đạt (9.4s), acceptance_tasks đạt (3.1s), build_web đạt (12.3s), e2e đạt (37.5s)

09:05:41 release : install đạt (24.0s), install_e2e đạt (1.3s), types_api đạt (1.1s), types_client đạt (4.6s), api_tests đạt (7.1s), build_web đạt (13.1s), e2e đạt (18.6s)

## Hạn mức còn lại sau mỗi lần gọi

| Giờ | gemini-weekly | gemini-5h | 3p-weekly | 3p-5h |
|---|---|---|---|---|
| 08:59:51 | 98.5% | 98.8% | 100% | 100% |
| 09:02:58 | 97.5% | 96.7% | 100% | 100% |
