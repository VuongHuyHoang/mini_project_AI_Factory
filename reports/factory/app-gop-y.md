# Kết quả lần chạy 20261231-111214

> File do `python -m factory.cli report` sinh ra, không sửa tay.

- Yêu cầu, đã che dữ liệu nhạy cảm: App góp ý nội bộ cho nhân viên. Mọi người đăng góp ý gồm tiêu đề, nội dung và nhóm (môi trường làm việc, quy trình, phúc lợi), ai cũng đọc được. Mọi người bình luận dưới góp ý và bấm ủng hộ, mỗi người một lần. Admin xóa được góp ý và bình luận không phù hợp.
- Trạng thái: **chờ người dùng dùng thử và duyệt**
- Phiên bản đặc tả: 1
- Số lần gọi Gemini/Groq: 3
- Số lần gọi Antigravity: 6
- Số lần gọi Gemini/Groq để review: 3
- Chưa thử trên Android

## Chức năng

| Chức năng | Trạng thái | Lần viết test | Lần viết code |
|---|---|---|---|
| feedbacks | done | 1 | 1 |
| comments | done | 1 | 1 |
| supports | done | 1 | 1 |

## Từng bước

| Giờ | Bước | Chức năng | Lần | Model | Kết quả | Giây | Token | Ghi chú |
|---|---|---|---|---|---|---|---|---|
| 11:12:14 | guard |  |  |  | ok |  |  |  |
| 11:12:30 | analyst |  | 2 | gemini-3.5-flash-lite | ok | 15.7 | 6850 |  |
| 11:12:30 | architect |  | 1 | gemini-3.5-flash-lite | ok | 0.8 | 888 |  |
| 11:12:41 | approve |  |  |  | approved |  |  |  |
| 11:14:01 | quota |  |  |  |  |  |  |  |
| 11:15:53 | tester | feedbacks | 1 | gemini-4-neon-medium | ok | 108.2 | 56985 |  |
| 11:16:46 | test_checks | feedbacks | 1 |  | pass | 52.8 |  |  |
| 11:19:09 | coder | feedbacks | 1 | gemini-4-neon-medium | ok | 139.7 | 75583 |  |
| 11:20:43 | checks | feedbacks | 1 |  | pass | 93.5 |  |  |
| 11:22:47 | tester | comments | 1 | gemini-4-neon-medium | ok | 118.9 | 60833 |  |
| 11:23:37 | test_checks | comments | 1 |  | pass | 50.4 |  |  |
| 11:25:27 | coder | comments | 1 | gemini-4-neon-medium | ok | 106.6 | 64828 |  |
| 11:27:20 | checks | comments | 1 |  | pass | 112.2 |  |  |
| 11:28:41 | tester | supports | 1 | gemini-4-neon-medium | ok | 76.0 | 42610 |  |
| 11:29:20 | test_checks | supports | 1 |  | pass | 39.6 |  |  |
| 11:31:22 | coder | supports | 1 | gemini-4-neon-medium | ok | 116.3 | 61976 |  |
| 11:33:28 | checks | supports | 1 |  | pass | 125.6 |  |  |
| 11:35:01 | release |  |  |  | pass | 92.7 |  |  |
| 11:35:14 | review | feedbacks | 1 | gemini-3.5-flash-lite | ok | 10.9 | 12403 | 0 phát hiện, loại 0 |
| 11:35:21 | review | comments | 1 | gemini-3.5-flash-lite | ok | 7.7 | 9812 | 0 phát hiện, loại 0 |
| 11:35:32 | review | supports | 1 | gemini-3.5-flash-lite | ok | 10.8 | 9455 | 0 phát hiện, loại 0 |

## Agent review

- feedbacks: 0 phát hiện, model gemini-3.5-flash-lite
- comments: 0 phát hiện, model gemini-3.5-flash-lite
- supports: 0 phát hiện, model gemini-3.5-flash-lite

Agent review có thể sai. Phát hiện chỉ để tham khảo, không ảnh hưởng kết quả đạt hay không.

## Kết quả build và test

11:16:46 test_checks feedbacks: test_files đạt (0.0s), test_imports đạt (0.0s), test_coverage đạt (0.0s), test_types_api đạt (1.1s), test_types_web đạt (1.2s), test_red đạt (2.9s), test_red_ui đạt (47.6s)

11:20:43 checks feedbacks: files đạt (0.0s), imports đạt (0.0s), own_tests đạt (2.1s), install đạt (20.4s), install_e2e đạt (1.3s), types_api đạt (1.1s), types_client đạt (4.6s), api_tests đạt (10.5s), acceptance_feedbacks đạt (3.1s), build_web đạt (12.5s), e2e đạt (37.9s)

11:23:37 test_checks comments: test_files đạt (0.0s), test_imports đạt (0.0s), test_coverage đạt (0.0s), test_types_api đạt (1.0s), test_types_web đạt (1.0s), test_red đạt (2.8s), test_red_ui đạt (45.6s)

11:27:20 checks comments: files đạt (0.0s), imports đạt (0.0s), own_tests đạt (1.7s), install đạt (19.2s), install_e2e đạt (1.3s), types_api đạt (1.2s), types_client đạt (4.7s), api_tests đạt (15.3s), acceptance_feedbacks đạt (3.1s), acceptance_comments đạt (3.1s), build_web đạt (12.6s), e2e đạt (50.0s)

11:29:20 test_checks supports: test_files đạt (0.0s), test_imports đạt (0.0s), test_coverage đạt (0.0s), test_types_api đạt (1.1s), test_types_web đạt (1.1s), test_red đạt (1.8s), test_red_ui đạt (35.6s)

11:33:28 checks supports: files đạt (0.0s), imports đạt (0.0s), own_tests đạt (1.8s), install đạt (19.9s), install_e2e đạt (1.3s), types_api đạt (1.5s), types_client đạt (4.8s), api_tests đạt (19.2s), acceptance_feedbacks đạt (3.1s), acceptance_comments đạt (3.2s), acceptance_supports đạt (2.0s), build_web đạt (13.6s), e2e đạt (55.2s)

11:35:01 release : install đạt (19.3s), install_e2e đạt (1.3s), types_api đạt (1.1s), types_client đạt (4.4s), api_tests đạt (15.3s), build_web đạt (12.6s), e2e đạt (38.7s)

## Hạn mức còn lại sau mỗi lần gọi

| Giờ | gemini-weekly | gemini-5h | 3p-weekly | 3p-5h |
|---|---|---|---|---|
| 11:14:01 | 97.4% | 94.6% | 100% | 100% |
| 11:15:53 | 96.4% | 92.8% | 100% | 100% |
| 11:19:09 | 96.8% | 91.8% | 100% | 100% |
| 11:22:47 | 96.1% | 89.5% | 100% | 100% |
| 11:25:27 | 94.8% | 87.8% | 100% | 100% |
| 11:28:41 | 93.8% | 86.8% | 100% | 100% |
| 11:31:22 | 93.8% | 84.8% | 100% | 100% |
