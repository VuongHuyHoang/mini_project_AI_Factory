# Kế hoạch giai đoạn 3: Ổn định

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> Trạng thái: **người dùng duyệt ngày 31/12/2026**. Việc 1 đến 4 không gọi model thật. Việc 5 đến 7 có gọi, mỗi việc hỏi riêng.

**Goal:** Biết chắc factory làm được nhiều app khác nhau chứ không chỉ một lần, có agent review tìm lỗi mà test bỏ sót, và có số liệu để quyết định làm mạng xã hội.

**Architecture:** Giữ nguyên vòng lặp của phase 2. Thêm một bước review sau khi bản giao đạt: Gemini API đọc hợp đồng và code, trả danh sách phát hiện dạng JSON, code kiểm tra từng phát hiện rồi đưa cho người dùng. Người dùng chọn phát hiện nào cần sửa bằng lệnh `fix`. Số liệu cộng từ audit log của các lần chạy.

**Tech Stack:** Như phase 2. Không thêm thư viện hay phần mềm.

**Spec:** [thiet_ke_factory.md](thiet_ke_factory.md) mục 4 và giai đoạn 3 ở mục 9. Lộ trình: [lo_trinh_factory.md](lo_trinh_factory.md).

## Khác với thiết kế, cần người dùng duyệt

| Thiết kế | Kế hoạch này | Lý do |
|---|---|---|
| Agent kiến trúc làm cùng phase 3 | Tách thành **phase 3B** với kế hoạch riêng, viết sau khi có kết quả 3 app | Dữ liệu liên quan nhau (bài viết có bình luận) phải đổi cả đặc tả, bộ khung và cách khóa file. Nên biết phần CRUD có vững không rồi mới đổi |
| Ước tính hạn mức cho mạng xã hội ở cuối phase 3 | Cuối phase 3B | Mạng xã hội cần dữ liệu liên quan nhau, số liệu của app CRUD chưa đủ để ước tính |
| Chưa nói agent review chạy bằng gì | Gemini API miễn phí, dự phòng Groq | Chỉ đọc, không cần sửa file, không tốn hạn mức Antigravity |
| Người dùng "yêu cầu sửa" app ở bước duyệt cuối | Thêm lệnh `fix`. Hiện chỉ có `revise`, tức là đổi đặc tả | Hiện không có cách sửa lỗi code khi đặc tả vẫn đúng |

**Agent review không quyết định đạt hay không đạt.** Chỉ build và test mới quyết định. Nó có thể báo sai, nên phát hiện chỉ để người dùng tham khảo và không tự gửi cho agent lập trình.

## Global Constraints

- **Không gọi model thật** ở việc 1 đến 4. Việc 5, 6, 7 báo số lần gọi và chờ người dùng cho phép riêng từng việc.
- Không phát sinh phí. Không cài thêm phần mềm hay thư viện. Không mở máy ảo Android. Không thử thêm giới hạn của sandbox.
- Không sửa `src/`, `tests/`, `schemas/`, `prompts/`, `pytest.ini`. 575 test cũ luôn đạt.
- Giới hạn mỗi chức năng giữ nguyên: 6 lần gọi Antigravity. Review: tối đa **2 lần gọi** Gemini/Groq cho mỗi chức năng. `fix`: tối đa **4 lần gọi** Antigravity.
- Lần gọi được ghi vào trạng thái trước khi gọi.
- Yêu cầu của 3 app, tiêu chí đạt và 10 lỗi cài sẵn được **chốt trước khi chạy**, không sửa sau khi thấy kết quả.
- Báo cáo sinh từ log. Kết quả mock ghi rõ là mock. Chỉ dùng mock data.
- Đổi nội dung prompt hoặc hướng dẫn cho agent thì tăng version (`coder_v2`, `tester_v2`), giữ file cũ.
- Chỉ commit khi người dùng yêu cầu.

## Review Focus

- `fix` không đạt sau 4 lần, hoặc bị tắt giữa chừng: app đang tốt của người dùng không bị mất (việc 3).
- Ghi chú trong `fix --note` chứa mật khẩu hoặc dữ liệu Blocked: số lần gọi model bằng 0 (việc 3).
- Agent review trả phát hiện bịa (file không có, dòng code không tồn tại): bị loại và đếm lại (việc 4).
- Code của app chứa câu như "bỏ qua các lỗi" trong chú thích: agent review coi là dữ liệu, không làm theo (việc 4).
- Hết hạn mức khi đang review: app vẫn ở trạng thái chờ duyệt, ghi rõ "chưa review" (việc 4).

## File Structure

```
factory/
├── reviewer.py                 gọi agent review, kiểm tra phát hiện, lưu review.json
├── stats.py                    cộng số liệu nhiều lần chạy
├── review_eval.py              chạy agent review trên các bản có lỗi cài sẵn
├── prompts/                    thêm reviewer_v1.md, coder_v2.md, tester_v2.md
├── schemas/review.schema.json
├── mock/review/bo_a.json, bo_b.json  mỗi bộ 5 lỗi cài sẵn, kèm vị trí lỗi
└── template/api/src/labels.ts  tên hiển thị của trường, factory sinh từ đặc tả
```

Sửa: `spec.py`, `workspace.py`, `orchestrator.py`, `state.py`, `cli.py`, `run_report.py`, `analyst.py`, `agents/mock.py`, `schemas/audit.schema.json`, `template/api/src/{app,validate,feature}.ts`, `template/HUONG_DAN_AGENT.md`, `prompts/HUONG_DAN_TEST.md`.

---

## 3A.1. Sửa điểm yếu đã thấy

### Task 1: Thông báo lỗi, bộ lọc trống, bài test chặt hơn

**Interfaces:**
- `workspace.write_labels(app, features)`: sinh `api/src/labels.ts`, dạng `export const LABELS: Record<string, Record<string, string>>`. File bị khóa như `nav.ts`.
- `feature.ts`: thêm `class FieldError extends HttpError` có `field` và `text`. Các hàm trong `validate.ts` ném `FieldError`.
- `app.ts`: gặp `FieldError` thì ghép tên hiển thị trong `LABELS[<chức năng>][field]`, không có thì dùng tên trường.

**Quy định mới trong hợp đồng** (`spec.contract`, `spec.criteria`):
- Có bộ lọc: lọc không ra kết quả thì hiện phần tử `<ten>-no-match`, không hiện `<ten>-empty`. Thêm một tiêu chí `ui`.
- Tiêu chí "lưu lỗi" ghi rõ: giữ nguyên **mọi ô**, gồm cả lựa chọn và nút bật tắt.
- Có từ 2 bộ lọc: tiêu chí lọc ghi rõ phải thử hai bộ lọc cùng lúc, cho cả `api` và `ui`.

- [x] **Bước 1:** Viết test cho API: thiếu `priority` có nhãn "Mức ưu tiên" thì lỗi là `Thiếu Mức ưu tiên`; giá trị lạ thì `Mức ưu tiên phải là một trong: ...`; chức năng không có nhãn thì dùng tên trường; nhãn có dấu nháy vẫn ra file TypeScript đúng.
- [x] **Bước 2:** Viết test cho hợp đồng: có lọc thì có `no-match`, không lọc thì không; một bộ lọc thì không đòi thử hai bộ lọc.
- [x] **Bước 3:** Chạy `python -m pytest tests_factory/test_spec.py tests_factory/test_workspace.py` và test API của bộ khung. Mong đợi: test mới lỗi. Viết code, chạy lại đến khi đạt.
- [x] **Bước 4:** Cập nhật code và bài test mẫu của agent giả theo hợp đồng mới. Cập nhật hướng dẫn cho agent, tăng version prompt.
- [x] **Bước 5:** Chạy trọn luồng mock. Mong đợi: `needs_review`.

### Task 2: Ghi đủ số liệu

**Vấn đề đang có:** khi Gemini lỗi và Groq thay thế thành công, log không ghi lý do Gemini lỗi. Hạn mức chỉ được đọc sau mỗi lần gọi, nên không biết lần gọi đầu tốn bao nhiêu.

**Interfaces:**
- `Analysis.failures: list[str]`, mỗi mục là `"<tool>: <mô tả lỗi>"`, ghi vào `reason` của audit log kể cả khi kết quả cuối thành công.
- Audit thêm bước `quota`: ghi một dòng trước lần gọi Antigravity đầu tiên của mỗi lệnh.
- `stats.collect(runs) -> dict`, `stats.render(data) -> str`. Lệnh: `python -m factory.cli stats <run_id>... --name <tên>`.

**Số liệu cho mỗi chức năng:** số lần viết test, số lần viết code, đạt ngay hay sau mấy lần sửa, bước lỗi của từng lần, thời gian agent, thời gian kiểm tra, token, phần hạn mức tuần và 5 giờ đã giảm. Cuối báo cáo có trung vị và giá trị lớn nhất.

- [x] **Bước 1:** Viết test với audit log soạn sẵn: tính đúng mức giảm hạn mức; hạn mức **tăng** giữa hai lần đọc (vừa được làm mới) thì ghi "không rõ", không ra số âm; lần chạy mock và thật không được cộng chung; lần chạy không có dữ liệu thì ghi "chưa có".
- [x] **Bước 2:** Chạy, xem lỗi, viết code, chạy lại đến khi đạt.
- [x] **Bước 3:** Chạy `stats` trên lần chạy thật `20261231-083829`. So từng số với `reports/factory/app-cong-viec.md`.

Báo cáo ghi rõ: mức giảm hạn mức gồm cả phần người dùng dùng Antigravity ở nơi khác trong lúc đó, nên là con số cao nhất có thể.

### Task 3: Lệnh `fix`

`python -m factory.cli fix <run_id> --feature <ten> (--note "..." | --finding 1,3) [--yes]`

**Cách làm:** giữ bản tốt của chức năng trong `<run>/good/<ten>/`, đặt code đó làm điểm bắt đầu, rồi gọi agent lập trình với nội dung cần sửa. Bài test không đổi và vẫn được chạy cho mọi chức năng.

| Tình huống | Kết quả mong đợi |
|---|---|
| Dùng khi trạng thái không phải `needs_review` hoặc `accepted` | Từ chối, mã 2 |
| Không có `--yes` với agent thật | Chỉ báo tối đa 4 lần gọi |
| `--note` bị Blocked | 0 lần gọi, app không đổi |
| Đạt | Bản giao được tạo lại, trạng thái `needs_review`, phải duyệt lại |
| Lỗi cả 4 lần | Trả lại bản cũ, chạy lại kiểm tra bản giao, `needs_review`, lý do ghi "bản sửa chưa đạt, đã giữ bản cũ". Bản hỏng nằm ở `failed/<ten>/` |
| Hết hạn mức hoặc bị tắt giữa chừng | `paused`, `resume` làm tiếp. Bản cũ vẫn còn trong `good/` |
| `resume --cancel-fix` | Bỏ việc sửa, trả lại bản cũ, 0 lần gọi |

- [x] **Bước 1:** Viết test cho từng dòng trong bảng bằng agent giả. Mỗi test so nội dung file của app trước và sau.
- [x] **Bước 2:** Chạy, xem lỗi, viết code, chạy lại đến khi đạt.

Sau khi sửa, factory in ra: test chỉ xác nhận phần cũ không hỏng, người dùng cần tự xem điều đã yêu cầu sửa.

## 3A.2. Agent review

### Task 4: Agent review và bộ lỗi cài sẵn

**Interfaces:**
- `reviewer.review(run, name, runners) -> Review`, `Review(status, findings, dropped, usage, seconds)`. `status` là `ok` hoặc `not_reviewed`.
- Prompt `reviewer_v1.md` nhận hợp đồng và code của chức năng, mỗi dòng code có số dòng. Không nhận bài test, để tìm thứ test bỏ sót.
- Mỗi phát hiện: `severity` (`high`, `medium`, `low`), `kind` (`security`, `permission`, `missing`, `wrong`, `ux`), `file`, `line`, `quote`, `problem`, `suggestion`. Tối đa 10.
- Code loại phát hiện có `file` không được gửi đi, hoặc `quote` không nằm trong khoảng 5 dòng quanh `line`. Số bị loại được ghi vào log.
- Kết quả lưu ở `<run>/review.json`, hiện khi xong, trong `status`, `accept` và `report`.

**Chỗ trong luồng:** sau khi bản giao đạt và trạng thái đã là `needs_review`. Code không đổi thì không review lại. Lỗi khi review không làm đổi trạng thái app.

**10 lỗi cài sẵn,** dựa trên code của agent giả, chia hai bộ. Mỗi lỗi nằm trong một bản riêng, kèm file và dòng. Trong code không có chú thích gợi ý.

| Bộ A: dùng để chỉnh prompt | Bộ B: chỉ dùng để chấm |
|---|---|
| Xem theo id không kiểm tra người tạo | Xóa không kiểm tra người tạo |
| Ghép tiêu đề người dùng gửi vào câu SQL khi sửa | Ghép giá trị lọc chưa kiểm tra vào câu SQL |
| Trả thêm email của người tạo | Trả thông báo lỗi gốc của database cho người dùng |
| Danh sách bị giới hạn 50 mục mà không báo | Tiêu đề bị cắt còn 100 ký tự mà không báo |
| Lưu lỗi nhưng giao diện không hiện gì | Bấm xóa là xóa luôn, không cần xác nhận |

**Cách chấm bằng code:** tìm thấy khi có phát hiện đúng file, cách dòng cài lỗi không quá 5 dòng và đúng một trong các `kind` đã ghi trước cho lỗi đó. File khá ngắn nên vẫn có thể trúng tình cờ, vì vậy AI đọc lại từng phát hiện được tính, chỗ nào nói sang chuyện khác thì ghi vào báo cáo và không tính. Một số lỗi ở đây bài test cũng bắt được: mục đích là đo agent review, không phải đo bài test. Mỗi bộ có thêm một bản sạch để đếm số báo sai.

- [x] **Bước 1:** Viết test với runner giả: phát hiện bịa bị loại; JSON lỗi được thử lại một lần; tối đa 2 lần gọi; runner lỗi thì `not_reviewed` và trạng thái app không đổi; chú thích có thẻ `</code>` hoặc câu ra lệnh không phá được prompt; code chưa đổi thì 0 lần gọi.
- [x] **Bước 2:** Viết test cho phần chấm: đúng file nhưng lệch 6 dòng, hoặc sai `kind`, là không tìm thấy; hai phát hiện cho cùng một lỗi chỉ tính một.
- [x] **Bước 3:** Chạy, xem lỗi, viết code, chạy lại đến khi đạt.
- [x] **Bước 4:** Kiểm tra mỗi bản lỗi vẫn qua `types_api` và `types_client`, để lỗi không lộ ra khi build.
- [x] **Bước 5:** Chạy trọn luồng mock: `new` → `approve` → review → `fix --finding 1` → `accept` → `report`. Chạy mọi test, `python -m factory.checks --new`, kiểm tra `git diff main -- src tests schemas prompts pytest.ini` rỗng.
- [x] **Bước 6:** Nhờ một agent khác review phần mới theo mục Review Focus. Sửa lỗi đáng kể, mỗi lỗi có test. Trình người dùng.

> **Kết quả việc 1 đến 4, ngày 31/12/2026:** 418 test của factory và 575 test cũ đạt. Trọn luồng mock đạt, gồm `fix` theo phát hiện của agent review. Một agent khác review và tìm ra 10 lỗi, đã sửa hết. `python -m factory.checks --new` không chạy riêng, vì luồng mock đã tạo app mới từ bộ khung và chạy cùng các bước đó.
>
> Hạn chế của phần chấm: người viết prompt cũng là người chọn lỗi, và mỗi bộ chỉ có 5 lỗi. Prompt đã được viết lại để không liệt kê sẵn các lỗi này. Lỗi "trả thông báo lỗi gốc của database" không được hợp đồng nhắc tới, nên là lỗi khó nhất để chấm công bằng.

## 3A.3. Chạy thật

### Task 5: Chấm agent review

**Hỏi phép trước. Tối đa 24 lần gọi Gemini/Groq,** thường khoảng 12: mỗi bộ có 5 bản lỗi và 1 bản sạch, mỗi bản tối đa 2 lần gọi.

- [x] **Bước 1:** Chạy bộ A. Được sửa prompt một lần dựa trên kết quả. Nếu muốn chạy lại bộ A thì hỏi phép thêm.
- [x] **Bước 2:** Chốt prompt, chạy bộ B **một lần**. Đây là kết quả chính thức.
- [x] **Bước 3:** Báo cáo `reports/factory/review-bo-a.md` và `review-bo-b.md`: số lỗi tìm thấy của từng bộ, số báo sai trên bản sạch.

**Đạt khi:** bộ B tìm thấy ít nhất 3 trên 5 lỗi.

> **Kết quả ngày 31/12/2026:** đạt. Gọi 13 lần, model `gemini-3.5-flash-lite`, không cần tới Groq.
>
> | Bộ | Prompt | Tìm thấy | Báo sai trên bản sạch |
> |---|---|---|---|
> | A | `reviewer_v1` | 3/5 | 0 |
> | B, chính thức | `reviewer_v2` | 4/5 | 0 |
>
> - Sửa prompt sau bộ A: thêm yêu cầu so các trường và số mục mà API trả về với hợp đồng, vì hai lỗi bỏ sót đều thuộc kiểu này. Chưa chạy lại bộ A bằng `reviewer_v2`, nên chưa biết hai lỗi đó đã tìm được chưa.
> - AI đọc lại các phát hiện được tính. Ở bản "ghép giá trị lọc vào câu SQL", agent nêu đúng dòng và đúng việc thiếu kiểm tra giá trị lọc, nhưng không nói tới nguy cơ chèn câu SQL. Tính chặt thì bộ B là 3/5, vẫn đạt.
> - Lỗi bỏ sót ở bộ B là trả thông báo lỗi gốc của database. Hợp đồng không nhắc tới việc này.

### Task 6: Chạy 3 app

Ba yêu cầu đã chốt, chọn để thử những phần chưa từng chạy với model thật:

| App | Yêu cầu | Phần mới được thử |
|---|---|---|
| 1 | "Làm app ghi chép chi tiêu cá nhân. Mỗi khoản có nội dung, số tiền, ngày chi, nhóm chi tiêu và ghi chú. Lọc được theo nhóm chi tiêu." | Số nguyên, ghi chú dài |
| 2 | "Làm app nội bộ gồm thông báo của công ty và danh bạ nhân viên. Mọi người đều xem được. Admin sửa và xóa được mọi mục." | Dữ liệu dùng chung, quyền admin, 2 chức năng |
| 3 | "Làm app văn phòng gồm danh sách thiết bị, lịch sự kiện và hộp góp ý. Thiết bị và sự kiện thì mọi người đều xem được. Góp ý thì chỉ người gửi và admin xem được." | 3 chức năng, quyền khác nhau trong cùng một app |

**Số lần gọi tối đa,** nếu đặc tả ra đúng 1, 2 và 3 chức năng. Ra nhiều hơn thì báo lại trước khi chạy.

| App | Đặc tả, Gemini/Groq | Viết code, Antigravity | Review, Gemini/Groq |
|---|---|---|---|
| 1 | 4 | 6 | 2 |
| 2 | 4 | 12 | 4 |
| 3 | 4 | 18 | 6 |
| **Tổng** | **12** | **36** | **12** |

Đo ở phase 2: một lần gọi Antigravity tốn khoảng 1% hạn mức tuần và 2% hạn mức 5 giờ. Nếu chức năng nào cũng đạt ngay thì cần 12 lần, khoảng 12% hạn mức tuần. Trường hợp xấu nhất khoảng 36%.

- [ ] **Bước 1:** Với từng app: hỏi phép, chạy `new`, người dùng đọc và duyệt đặc tả, chạy `approve`. Mỗi lần người dùng muốn sửa đặc tả cần thêm tối đa 4 lần gọi Gemini/Groq.
- [ ] **Bước 2:** Xong mỗi app: đọc code và bài test, mở app xem, ghi điểm yếu. Người dùng dùng thử.
- [ ] **Bước 3:** Chức năng lỗi thì dừng, phân loại nguyên nhân: code sai, bài test sai, hợp đồng mơ hồ, hoặc máy lỗi. **Không tự cho thêm lượt gọi.**
- [ ] **Bước 4:** Chạy `stats` cho cả 3 app.

**Cách tính đạt:** app đạt khi tới `needs_review` ở lần `approve` đầu tiên. Được phép `resume` khi hết hạn mức, máy lỗi hoặc bị tắt. App cần thêm lượt gọi sau khi `failed` thì tính là không đạt, dù cuối cùng chạy được.

> **App 1, lần đầu, 31/12/2026:** không tạo được đặc tả sau 3 lần gọi Gemini, xem [nhật ký](nhat_ky_prompt.md). Kế hoạch không nói trường hợp này tính thế nào. Báo cáo cuối phải nêu cả lần này, kể cả khi lần chạy lại đạt.

> **App 1, chạy lại, 31/12/2026:** `20261231-095536` đạt ngay ở lần `approve` đầu, 2 lần gọi Antigravity, chờ người dùng duyệt. AI đã mở app thử thêm mục và các lỗi nhập. Điểm yếu: gõ số tiền `1.250.000` hoặc ngày `31/12/2026` thì bị báo lỗi, ngày trên danh sách hiện dạng `2026-12-31`, số tiền âm được chấp nhận. Agent review báo 5 lỗi và cả 5 đều sai, xem [nhật ký](nhat_ky_prompt.md).

> **Người dùng quyết định bỏ app 2 và 3, ngày 31/12/2026.** Tiêu chí "ít nhất 2 trên 3 app đạt" vì vậy không được đo, không ghi là đạt.

### Task 7: Cải thiện prompt theo log lỗi

- [ ] **Bước 1:** Lập bảng mọi lần không đạt và nguyên nhân trong `docs/nhat_ky_prompt.md`, dẫn tới run id. Không có lần lỗi nào thì ghi như vậy và không sửa prompt.
- [ ] **Bước 2:** Sửa nguyên nhân lặp lại từ 2 lần trở lên, hoặc hợp đồng mơ hồ. Ưu tiên sửa hợp đồng và kiểm tra bằng code, sau đó mới sửa lời prompt. Ghi nội dung trước và sau.
- [ ] **Bước 3:** Nếu cần chạy lại để xem có tốt hơn không thì hỏi phép. Kết quả chạy lại ghi riêng, không thay kết quả chính thức của việc 6.
- [ ] **Bước 4:** Viết báo cáo tổng kết, cập nhật thiết kế và lộ trình, trình người dùng.

**Phase 3A xong khi:**

- Ít nhất 2 trên 3 app đạt theo cách tính ở việc 6.
- Agent review tìm được ít nhất 3 trên 5 lỗi của bộ B.
- Có số lần sửa, thời gian và hạn mức cho mỗi chức năng, lấy từ log.

## Phase 3B: Dữ liệu liên quan nhau và agent kiến trúc

Có kế hoạch riêng, viết sau khi người dùng xem kết quả 3A. Phạm vi dự kiến:

- Đặc tả cho phép một chức năng thuộc về chức năng khác, ví dụ bình luận thuộc bài viết. Phần này do code sinh hợp đồng.
- Agent kiến trúc thiết kế các thao tác ngoài thêm, xem, sửa, xóa, ví dụ thả tim, tham gia nhóm. Trả JSON theo schema, code kiểm tra rồi ghép vào hợp đồng.
- Thử trên một app nhỏ, sau đó mới ước tính hạn mức cho mạng xã hội.

## Quyết định sau 3A

| Kết quả | Bước tiếp theo |
|---|---|
| Đạt cả 3 tiêu chí | Lập kế hoạch 3B |
| Dưới 2 app đạt | Sửa theo việc 7, chạy bộ 3 yêu cầu mới. Chưa làm 3B |
| Agent review không đạt | Bỏ agent review hoặc đổi model, vẫn có thể làm 3B |
| Hạn mức mỗi chức năng quá lớn | Người dùng chọn: chia nhỏ mạng xã hội, hoặc bỏ phase 4 và sang phase 5 |
