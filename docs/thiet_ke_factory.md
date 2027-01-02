# Thiết kế AI factory

> Trạng thái: **đã duyệt** ngày 30/12/2026, nhánh `nang-cap-factory`.
> Kế hoạch chi tiết: [giai đoạn 0](ke_hoach_giai_doan_0.md), [1](ke_hoach_giai_doan_1.md), [2](ke_hoach_giai_doan_2.md), [3](ke_hoach_giai_doan_3.md).
> Người dùng duyệt thay đổi ngày 30/12/2026: viết test trước, vai trò và màn hình do code sinh, menu do factory sinh, Android hoãn.

Nhãn trong file:

- **[Đã chốt]**: người dùng đã quyết định hoặc đã duyệt trong lúc trao đổi.
- **[Đề xuất]**: AI chọn, người dùng có thể sửa.
- **[Cần đo]**: chưa biết chắc, phải thử ở giai đoạn 0 hoặc 1.

## 1. Mục tiêu

Người dùng gõ một yêu cầu như "hãy xây dựng cho tôi 1 mạng xã hội cho doanh nghiệp". Factory trả về một app có web và mobile chạy được.

| Loại | Nội dung |
|---|---|
| Mục đích | Demo và học. AI hiểu như vậy, người dùng chưa phản đối [Đề xuất] |
| App đầu tiên | Quản lý công việc: đăng nhập, thêm, xem, sửa, xóa công việc [Đã chốt] |
| App sau | Mạng xã hội doanh nghiệp, làm từng chức năng [Đã chốt] |
| Chi phí | Chỉ dùng nguồn miễn phí và gói Google AI Pro sẵn có, không phát sinh phí [Đã chốt] |

**Không làm:** đưa app lên internet, đăng lên cửa hàng ứng dụng, iOS, nhiều người dùng factory cùng lúc, giao diện web cho factory.

**Coi là thất bại, dù app có chạy:**

- Factory báo đạt trong khi build hoặc test lỗi.
- Phát sinh phí mà người dùng không biết.
- Pipeline cũ hoặc nhánh `main` bị thay đổi.
- Dữ liệu nhạy cảm hoặc API key bị gửi đi hoặc ghi vào log.

## 2. Các hướng đã xem xét

### Cách phối hợp agent

| Cách | Đánh giá |
|---|---|
| Dây chuyền cố định | Dễ hiểu, nhưng không tự sửa lỗi |
| Agent trưởng nhóm tự điều phối | Linh hoạt, nhưng khó đoán và tốn hạn mức |
| **Kết hợp [Đã chốt]** | Code điều phối theo thứ tự cố định, agent chỉ làm bước cần suy luận, lỗi được trả về agent lập trình |

### Phần viết code

| Hướng | Đánh giá |
|---|---|
| OpenCode với model miễn phí | Dùng được, nhưng phần lớn model miễn phí chỉ có trong thời gian giới hạn. Giữ làm dự phòng |
| Tự viết agent bằng Gemini/Groq API | Học được nhiều, nhưng nhiều việc và hạn mức Groq quá nhỏ |
| Claude Code | Cần gói Claude trả phí |
| **Antigravity CLI với gói Google AI Pro [Đã chốt]** | Không thêm phí, có kết quả JSON và sandbox trên Windows |

## 3. Luồng hoạt động [Đã chốt]

```mermaid
flowchart TD
    A[Yêu cầu] --> B[1. Input Guard + Redact]
    B -->|Invalid hoặc Blocked| X[Dừng, không gọi model]
    B --> C[2. Agent phân tích]
    C --> D{3. Người dùng duyệt đặc tả}
    D -->|Yêu cầu sửa| C
    D -->|Duyệt| F[4. Agent kiểm thử: viết test từ hợp đồng]
    F --> E[5. Agent lập trình: một chức năng]
    E --> G[6. Code chạy build và test]
    G -->|Lỗi, sửa tối đa 3 lần| E
    G -->|Vẫn lỗi| Y[Dừng, báo người dùng]
    G -->|Đạt, còn chức năng| F
    G -->|Đạt hết| H{7. Người dùng duyệt cuối}
    H -->|Duyệt| I[Hoàn thành]
    H -->|Yêu cầu sửa| E
```

Mỗi chức năng đi hết bước 4 đến 6 rồi mới tới chức năng tiếp theo, nhờ vậy luôn có một bản chạy được. Test được viết một lần cho mỗi chức năng và giữ nguyên trong các lần sửa. Trước khi dùng, factory chạy thử test khi chưa có chức năng, tiêu chí nào có mọi test đều đạt thì bài test bị trả lại.

**Hợp đồng:** từ đặc tả, code sinh ra quy định API, dữ liệu, `testID` và tiêu chí đạt có mã `A1`, `A2`,… Hai agent cùng nhận bản này nên khớp nhau mà không thấy bài của nhau.

## 4. Các agent

| Agent | Chạy bằng | Nhận vào | Trả ra | Quyền |
|---|---|---|---|---|
| Phân tích | Gemini API miễn phí, dự phòng Groq | Yêu cầu đã che | Đặc tả JSON theo schema | Không dùng tool |
| Lập trình | Antigravity CLI | Đặc tả của một chức năng, quy ước của bộ khung, log lỗi nếu có | Code trong app | Đọc và sửa file trong app, không sửa test và file bị khóa |
| Kiểm thử | Antigravity CLI | Đặc tả, quy ước API, test mẫu | File test | Chạy ở thư mục riêng không chứa code của app |
| Kiến trúc | Gemini API miễn phí, dự phòng Groq | Yêu cầu đã che, danh sách chức năng | Chức năng nào gắn vào đâu, theo hai kiểu có sẵn | Không dùng tool. Chỉ chạy khi có từ 2 chức năng |

Agent review được thêm ở phase 3A, agent kiến trúc ở phase 3B. Agent review chỉ dùng Gemini, chạy sau khi app đã đạt. Nó chỉ góp ý, không quyết định đạt hay không. API luôn do code sinh theo quy ước cố định của bộ khung, agent kiến trúc không tự thiết kế API.

**Quy tắc chung [Đề xuất]:**

- Mỗi lần giao việc mở một phiên mới, chỉ gửi phần cần thiết, để tiết kiệm hạn mức.
- Prompt nằm trong `factory/prompts/`, có version, theo cấu trúc Role / Context / Task.
- Agent trao đổi qua file, không đọc hội thoại của nhau.
- Agent nói "xong" không được tính là đạt. Chỉ kết quả build và test mới tính.

### Gọi Antigravity CLI

Theo [tài liệu headless](https://antigravity.google/docs/cli/headless), factory gọi `agy -p` với `--output-format json` và `--sandbox`. Các điểm phải xử lý:

- **Kiểm tra trường `status`,** không chỉ mã thoát. Lệnh bị từ chối quyền vẫn có thể kết thúc với mã 0.
- **Không bao giờ dùng `--dangerously-skip-permissions`.**
- **Tự đặt timeout,** vì mặc định CLI không giới hạn thời gian.
- **Không truyền `GEMINI_API_KEY` và `GROQ_API_KEY`** vào tiến trình của agent.
- **Không dùng AI credits** khi hết hạn mức. Theo [tài liệu](https://antigravity.google/docs/plans), cài đặt `useG1Credits` mặc định là tắt. Factory kiểm tra lại trước mỗi lần chạy.
- **Đọc hạn mức bằng code** qua [`agy usage --json`](https://antigravity.google/docs/cli/commands/usage/).
- **Chỉ dùng CLI gốc của Google.** Không lấy đăng nhập Antigravity đưa vào công cụ khác, vì [điều khoản](https://antigravity.google/terms) cấm.

## 5. Đặc tả

Agent phân tích trả về JSON gồm:

| Trường | Nội dung |
|---|---|
| `app_name`, `summary` | Tên và mô tả ngắn |
| `features` | Danh sách chức năng theo thứ tự làm. Mỗi chức năng là một loại dữ liệu, có các trường, kiểu và quyền xem |
| `features[].parent`, `features[].kind` | Chức năng gắn vào chức năng khác: `child` là mục con như bình luận, `toggle` là bật tắt như lượt thích. Do agent kiến trúc ghi, chỉ một tầng |
| `features[].acceptance` | Tiêu chí riêng, viết theo hành vi kiểm tra được. Tiêu chí chung do code sinh |
| `features[].ui_notes` | Yêu cầu về hình thức, không kiểm tra tự động |
| `assumptions` | Điều AI tự giả định, để người dùng kiểm tra |
| `out_of_scope` | Phần không làm |

JSON sai schema thì retry tối đa 2 lần như pipeline cũ. Factory in đặc tả dạng dễ đọc. Người dùng duyệt, hoặc ghi yêu cầu sửa để agent làm lại. Nội dung yêu cầu sửa cũng phải qua Input Guard và Redact.

Vai trò (admin, nhân viên) và các màn hình do code sinh theo mẫu cố định.

Sau khi duyệt, đặc tả bị khóa bằng mã hash. Muốn đổi thì dùng `revise` rồi duyệt lại.

### Quan hệ giữa các chức năng

- Mục con hiện ngay trong màn hình của mục cha. Factory sinh `client/src/parts/index.tsx`, nên thêm bình luận không phải sửa code bài viết.
- Quyền xem mục con theo mục cha. Hàm `requireParent` trong bộ khung kiểm tra, agent chỉ gọi.
- Xóa mục cha thì mục con mất theo. Test `tables.test.ts` của bộ khung kiểm tra bảng và khóa ngoại của mọi chức năng.
- Mục cha được làm trước. Đặc tả của cha đổi thì chức năng con phải làm lại.
- App tạo trước phase 3B vẫn mở và dùng được, nhưng không dùng được `fix`, `revise`, `resume` và `approve` vì bộ khung cũ không khớp hợp đồng mới.

## 6. App sinh ra

### Công nghệ [Đề xuất]

| Phần | Chọn | Lý do |
|---|---|---|
| Ngôn ngữ | TypeScript | Dùng chung cho API, web, mobile |
| Web và mobile | Một bộ code Expo | Chỉ viết giao diện một lần. Đổi lại, web hơi giống giao diện mobile |
| API | Node, một API chung | Máy đã có Node 24 |
| Database | SQLite | Không cần cài server |
| Test | Test API tự động, test web bằng trình duyệt tự động, kiểm tra mở app trên Android | Kiểm tra được cả ba phần |

Tên và phiên bản thư viện được tra từ tài liệu chính thức ở giai đoạn 1 rồi khóa trong lockfile.

### Bộ khung có sẵn

Bộ khung do nhóm và AI làm một lần, có test riêng, gồm:

- Đăng ký, đăng nhập, đăng xuất, kiểm tra quyền.
- Kết nối database, xử lý lỗi, dữ liệu mẫu.
- Giao diện cơ bản: danh sách, biểu mẫu, thông báo lỗi.
- Một chức năng mẫu đủ API, giao diện và test để agent làm theo.
- Quy ước API: mỗi loại dữ liệu có đường dẫn thêm, xem, sửa, xóa theo cùng một mẫu.

**File bị khóa:** `package.json`, lockfile, file cấu hình, phần đăng nhập và thư mục test. Sau mỗi lần agent chạy, factory so sánh file với bản trước. Có thay đổi ngoài vùng cho phép thì khôi phục và tính là một lần lỗi.

### Vị trí

Mỗi lần chạy có một thư mục `%USERPROFILE%\ai-factory-runs\<run_id>\`:

```
<run_id>/
├── state.json     trạng thái để chạy tiếp
├── spec.json      đặc tả đã duyệt
├── app/           app sinh ra
├── saved/         bản app tốt gần nhất
├── tests-work/    nơi agent kiểm thử làm việc, không có code app
├── tests/         bài test đã được chấp nhận, agent lập trình không thấy
├── work/          code sau lần gọi gần nhất, để bị ngắt thì không mất
├── failed/        code chưa đạt, để xem lại
├── data/          database khi dùng thử, riêng cho mỗi bản đặc tả
└── logs/          log build, test
```

Đặt trong thư mục người dùng vì [sandbox trên Windows](https://antigravity.google/docs/sandbox) chỉ cho đọc các thư mục nằm ngoài đó.

## 7. Factory

### Cấu trúc code

```
factory/
├── cli.py            nhận lệnh
├── orchestrator.py   thứ tự bước, số lần sửa, quyết định
├── state.py          lưu và đọc trạng thái
├── analyst.py        gọi Gemini/Groq, kiểm tra đặc tả
├── agents/           interface chung: antigravity, mock
├── workspace.py      tạo app từ bộ khung, so sánh file bị khóa
├── checks.py         chạy build và test có timeout
├── audit.py          ghi log
├── prompts/          prompt có version
├── schemas/          schema đặc tả và audit log
└── template/         bộ khung app
tests_factory/        test của factory, chạy bằng mock
```

### Dùng lại từ pipeline cũ

| Phần | Cách dùng |
|---|---|
| `check_input` | Gọi nguyên trạng với loại `generate` |
| `redact` | Gọi nguyên trạng. Blocked thì dừng, không gọi model |
| `get_runner("gemini")`, `get_runner("groq")` | Gọi nguyên trạng cho agent phân tích |
| Validator có retry, audit log JSONL | Làm bản mới theo cùng cách, vì bản cũ gắn với schema cũ |
| `code_runner`, `gate`, mock runner | Không dùng, vì chỉ dành cho bài discount |

`factory/` được phép import từ `src/`. `src/` không import từ `factory/`.

### Lệnh dự kiến

| Lệnh | Tác dụng |
|---|---|
| `python -m factory.cli new --request "..."` | Tạo lần chạy mới, dừng lại chờ duyệt đặc tả. Yêu cầu còn thiếu thì AI hỏi lại tối đa 3 câu, `--no-ask` để bỏ qua |
| `python -m factory.cli answer <run_id> --answer "..."` | Trả lời câu hỏi của AI, mỗi câu một `--answer`, để trống là AI tự quyết định |
| `python -m factory.cli approve <run_id>` | Duyệt đặc tả và bắt đầu viết code |
| `python -m factory.cli revise <run_id> --note "..."` | Yêu cầu sửa đặc tả |
| `python -m factory.cli fix <run_id> --feature <tên> --note "..."` | Sửa code của app đã đạt, không đổi đặc tả. Viết test chứng minh lỗi trước khi sửa, `--no-proof` nếu chỉ là hình thức. Dùng `--finding 1,3` để chọn phát hiện của agent review |
| `python -m factory.cli resume <run_id>` | Chạy tiếp từ chỗ dừng. `--cancel-fix` để bỏ việc sửa đang dở |
| `python -m factory.cli status <run_id>` | Xem tiến độ |
| `python -m factory.cli start <run_id>` | Mở app để xem thử |
| `python -m factory.cli accept <run_id>` | Duyệt lần cuối |
| `python -m factory.cli report <run_id>` | Ghi báo cáo vào `reports/factory/` |
| `python -m factory.cli stats <run_id>... --name <tên>` | Cộng số liệu nhiều lần chạy |
| `python -m factory.cli review <run_id>` | Cho agent review đọc lại app đã đạt |
| `python -m factory.review_eval bo_a` | Chấm agent review trên code có lỗi cài sẵn |

Lệnh có gọi model thật (`new`, `answer`, `approve`, `revise`, `resume`, `fix`) cần thêm `--yes`. Không có thì chỉ báo số lần gọi tối đa.

Tùy chọn `--agent mock` chạy cả luồng mà không cần tài khoản. Kết quả mock luôn được ghi rõ là mock.

### Khi có lỗi

| Tình huống | Xử lý |
|---|---|
| Input invalid hoặc Blocked | Dừng, không gọi model |
| Đặc tả vẫn sai sau 2 lần retry | Dừng, báo lỗi |
| Build hoặc test lỗi | Gửi phần log liên quan cho agent lập trình, tối đa 3 lần cho mỗi chức năng |
| Vẫn lỗi sau 3 lần | Giữ bản chạy được gần nhất, báo chức năng lỗi. Người dùng xem code hay test sai |
| Hết hạn mức | Lưu trạng thái `paused`, chạy tiếp bằng `resume`. Không tính là lần sửa lỗi. Có `--wait` thì đợi tới giờ hồi rồi tự chạy tiếp, tối đa 3 lần, không đợi quá 6 giờ |
| Không viết được test chứng minh, hoặc agent không đổi gì khi sửa | Giữ bản cũ, báo lý do, không ghi là đã sửa |
| Agent chạy quá thời gian | Dừng tiến trình, tính là một lần lỗi |
| Cài thư viện lỗi, không build hay mở trình duyệt được khi thử bài test | Lưu `paused`, không tính là lỗi của agent. Chạy tiếp thì kiểm tra lại code đã có trước khi gọi agent |
| `spec.json` hoặc bài test đã cất bị sửa | Dừng, không gọi agent tiếp, nói rõ cách làm tiếp |
| Agent sửa file bị khóa | Khôi phục file, tính là một lần lỗi |

### Audit log

Mỗi lần gọi agent hoặc kiểm tra ghi một dòng JSONL: thời gian, run id, bước, chức năng, agent, tool, model, prompt version, lần thử, trạng thái, kết quả build và test, số file thay đổi, thời gian chạy, số token nếu tool có trả về, quyết định và lý do. Không ghi nội dung yêu cầu gốc hay giá trị nhạy cảm.

## 8. An toàn

| Rủi ro | Cách giảm |
|---|---|
| Agent chạy lệnh nguy hiểm | Sandbox của Antigravity, không cấp quyền bỏ qua kiểm tra |
| Code AI sinh ra chạy khi build và test | Chế độ `--permission` của Node cho API. Đã thử ngày 30/12/2026: chế độ này **không chặn** `node:sqlite` mở file ở nơi khác, nên factory kiểm tra danh sách `import` của code AI, và database chặn `ATTACH`, `VACUUM INTO`. Test API và server trong test giao diện chạy với chế độ này; kiểm tra kiểu, build web và trình duyệt test thì không. Chế độ này cũng không chặn mạng. Cài thư viện bằng `npm ci --ignore-scripts`. Không truyền API key, timeout, dừng cả tiến trình con, server chỉ mở trên máy |
| Thư viện độc hại | Khóa danh sách thư viện, cài từ lockfile, tắt install script nếu bộ khung vẫn build được [Cần đo] |
| Lộ dữ liệu | Redact trước khi gửi, chỉ dùng mock data, tắt thu thập dữ liệu trong Settings của Antigravity |
| Chỉ dẫn độc hại trong yêu cầu hoặc log | Agent chỉ có quyền hẹp, kết quả vẫn phải qua kiểm tra bằng code |

**Rủi ro còn lại:** sandbox chỉ áp dụng cho lệnh do agent chạy. Khi factory build và test, code AI sinh ra chạy với quyền của người dùng trên máy và có thể đọc file của người dùng. Các cách trên giảm rủi ro nhưng không cách ly hoàn toàn. Muốn cách ly tốt hơn cần bật WSL2 hoặc dùng máy ảo, việc này cần người dùng đồng ý riêng.

## 9. Kế hoạch theo giai đoạn

Mỗi giai đoạn kết thúc bằng việc người dùng xem kết quả rồi mới sang giai đoạn sau.

### Giai đoạn 0: Thử nghiệm

**Việc làm:** cài Antigravity CLI, người dùng tự đăng nhập, thử trên một thư mục mẫu.

**Số lần gọi model dự kiến:** tối đa 6 lần `agy`. Báo lại trước khi chạy.

| Tiêu chí đạt | Cách đo |
|---|---|
| Agent sửa đúng một file nhỏ | 3 trên 3 lần, kiểm tra bằng test có sẵn |
| Đọc được kết quả bằng code | JSON có `status` và nội dung trả lời ở cả 3 lần |
| Sandbox chạy thật | Lệnh ghi file ra ngoài thư mục cho phép bị chặn |
| Không phát sinh phí | Đã xác nhận cài đặt AI credits đang tắt |
| Biết mức tốn hạn mức | Ghi lại hạn mức trước và sau một việc cỡ một chức năng |

**Nếu không đạt:** dừng và chọn lại giữa OpenCode và tự viết agent.

### Giai đoạn 1: Bộ khung app

**Việc làm:** dựng API, web, mobile, đăng nhập, chức năng mẫu và test.

| Tiêu chí đạt | Cách đo |
|---|---|
| Cài, build và test bằng 1 lệnh | Đạt 100% test trên thư mục mới tạo |
| Web chạy được | Test tự động đăng nhập và dùng chức năng mẫu |
| Mobile chạy được | Mở trên máy ảo Android, đăng nhập và dùng chức năng mẫu, có ảnh chụp |
| Web và mobile dùng chung API | Dữ liệu tạo trên web hiện trên mobile |

### Giai đoạn 2: App CRUD đầu tiên

**Việc làm:** viết phần điều phối và 3 agent. Chạy trọn luồng bằng mock trước, sau đó chạy thật với app quản lý công việc.

| Tiêu chí đạt | Cách đo |
|---|---|
| Luồng mock chạy hết | Test tự động cho các tình huống ở bảng "Khi có lỗi" |
| Blocked không gọi model | Test xác nhận số lần gọi bằng 0 |
| App thật dùng được | Đăng nhập, thêm, xem, sửa, xóa công việc trên cả web và Android |
| Quyết định đúng | Mọi chức năng được báo đạt đều có log build và test đạt |
| Chạy tiếp được | Dừng giữa chừng rồi `resume`, không làm lại chức năng đã xong |
| Pipeline cũ không đổi | Test cũ vẫn đạt, `git diff main -- src tests` rỗng |

### Giai đoạn 3: Ổn định

**Việc làm:** thêm agent kiến trúc và agent review, cải thiện prompt theo log lỗi.

| Tiêu chí đạt | Cách đo |
|---|---|
| Làm được nhiều app | 3 yêu cầu CRUD khác nhau, ít nhất 2 yêu cầu ra app đạt toàn bộ test |
| Agent review có ích | Cài sẵn 5 lỗi vào app mẫu, phát hiện ít nhất 3 lỗi |
| Có số liệu | Báo cáo sinh từ log: số lần sửa, thời gian, hạn mức cho mỗi chức năng |

Sau giai đoạn này, người dùng quyết định có làm mạng xã hội không, dựa trên số liệu thật.

### Giai đoạn 4: Mạng xã hội doanh nghiệp

Làm lần lượt, mỗi chức năng đạt rồi mới làm chức năng sau:

1. Hồ sơ nhân viên.
2. Bài viết và bảng tin.
3. Bình luận.
4. Thả tim.
5. Nhóm và quyền xem bài trong nhóm.

| Tiêu chí đạt | Cách đo |
|---|---|
| Từng chức năng đạt | Build và test đạt trên API và web, thao tác chính chạy được trên Android |
| Chức năng cũ không hỏng | Chạy lại toàn bộ test sau mỗi chức năng |
| Đúng quyền xem | Test xác nhận người ngoài nhóm không đọc được bài trong nhóm |

Nhắn tin trực tiếp, thông báo đẩy và tải ảnh lên không nằm trong phạm vi này.

## 10. Hiện trạng máy

Kiểm tra ngày 30/12/2026:

| Mục | Tình trạng |
|---|---|
| Node 24, Python 3.13 | Có |
| Android Studio, SDK, `adb`, ảnh máy ảo Android | Có, nhưng chưa tạo máy ảo và `adb` chưa có trong PATH |
| Windows 11 26H2, bản vá tháng 12/2026 | Khớp yêu cầu phiên bản của sandbox, chưa chạy thử |
| Antigravity | Có vẻ đã có bản IDE, chưa thấy lệnh `agy` |
| Docker, WSL2 | Chưa dùng được |
| RAM | 16 GB, lúc kiểm tra còn trống khoảng 6 GB. Máy ảo Android có thể chạy chậm |

**Cần hỏi trước khi cài:** Antigravity CLI (giai đoạn 0), thư viện npm và trình duyệt để test (giai đoạn 1).

## 11. Điều chưa chắc chắn

| Vấn đề | Khi nào rõ |
|---|---|
| Hạn mức gói Pro. Google chỉ nói làm mới mỗi 5 giờ và có trần theo tuần, [không công bố con số](https://antigravity.google/docs/plans) | Giai đoạn 0 |
| Thông báo khi hết hạn mức có dạng gì để code nhận ra | Khi gặp lần đầu. Trước đó, lỗi lạ được xử lý như `paused` |
| Hạn mức Gemini API miễn phí của tài khoản | Người dùng xem trong AI Studio |
| Model có đủ sức làm mạng xã hội không | Sau giai đoạn 3 |

## 12. Việc của người dùng

- Đã duyệt bản thiết kế này ngày 30/12/2026.
- Tự đăng nhập Antigravity CLI, tắt thu thập dữ liệu trong Settings.
- Cho phép trước khi cài phần mềm hoặc chạy model thật.
- Duyệt đặc tả và duyệt app ở mỗi lần chạy.
