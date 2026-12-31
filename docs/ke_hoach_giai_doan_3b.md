# Kế hoạch phase 3B: Dữ liệu liên quan nhau và agent kiến trúc

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> Trạng thái: **người dùng duyệt ngày 31/12/2026**. Việc 1 đến 5 không gọi model thật. Việc 6 có gọi và hỏi riêng.

**Goal:** Từ một câu yêu cầu, factory làm được app có dữ liệu gắn với nhau, ví dụ bài viết có bình luận và lượt thích, và có số liệu để quyết định làm mạng xã hội.

**Architecture:** Đặc tả có thêm hai kiểu chức năng gắn vào chức năng khác: mục con (bình luận) và bật tắt (lượt thích). Agent kiến trúc chỉ chọn chức năng nào gắn vào đâu, theo hai kiểu này. Bộ khung lo phần khó và dễ sai: kiểm tra quyền xem mục cha, và chỗ đặt phần giao diện của chức năng con trong màn hình của mục cha. Vòng lặp tester, coder, kiểm tra của phase 2 giữ nguyên.

**Tech Stack:** Như phase 3A. Không thêm thư viện hay phần mềm.

**Spec:** [thiet_ke_factory.md](thiet_ke_factory.md) mục 4 và giai đoạn 3 ở mục 9. Lộ trình: [lo_trinh_factory.md](lo_trinh_factory.md).

## Hiện tại thiếu gì

| Mạng xã hội cần | Factory hiện tại |
|---|---|
| Bình luận thuộc về một bài viết | Mỗi chức năng đứng riêng, đặc tả không có cách ghi quan hệ |
| Mở bài viết thì thấy bình luận | Mỗi agent chỉ được sửa file của chức năng mình, nên không đưa bình luận vào màn hình bài viết được |
| Thả tim, mỗi người một lần | Chỉ có thêm, xem, sửa, xóa |
| Thấy ai viết bài | API chỉ trả `ownerId`, là một con số |
| Đọc bài của người khác | Mở ra thấy biểu mẫu sửa, bấm lưu mới báo không có quyền |

## Cách làm

### Hai kiểu quan hệ

| Kiểu | Ví dụ | Trong đặc tả | API |
|---|---|---|---|
| Mục con | Bình luận của bài viết | `parent: "posts"` | Như chức năng thường, thêm trường bắt buộc `parentId`. Danh sách bắt buộc có `?parentId=` |
| Bật tắt | Thích bài viết | `parent: "posts"`, `kind: "toggle"`, `fields` rỗng | `GET /api/likes?parentId=1` trả `{ count, mine }`. `PUT` và `DELETE /api/likes/:parentId` để bật và tắt, gọi lại nhiều lần vẫn ra cùng kết quả |

- Chỉ **một tầng**: mục con không có mục con. Chức năng cha luôn làm trước.
- Xóa mục cha thì mục con và lượt bật tắt bị xóa theo, bằng `ON DELETE CASCADE` của SQLite. Đã thử với `node:sqlite`: tạo bảng con trước bảng cha vẫn được, xóa cha thì con mất, gắn vào cha không tồn tại bị từ chối.

### Quyền

Quyền xem mục con **theo mục cha**: không xem được bài viết thì không xem, thêm hay thích được gì ở bài đó, nhận 404. Quyền sửa và xóa bình luận như chức năng `shared`: người tạo, và admin nếu đặc tả cho phép.

Phần kiểm tra mục cha nằm trong bộ khung, ở hàm `requireParent`, có test riêng. Agent lập trình chỉ gọi hàm, không tự viết lại quy định quyền. Muốn vậy, bảng của mọi chức năng phải có tên trùng tên chức năng và có cột `id`, `owner_id`. Hợp đồng ghi rõ điều này và factory kiểm tra bằng code.

### Giao diện

Code sinh file `client/src/parts.tsx`, liệt kê phần giao diện của từng chức năng con. Màn hình của mục cha chỉ đặt `<Parts of="posts" id={id} />`. Khi làm bài viết, danh sách này trống. Khi làm bình luận, factory thêm một dòng, bình luận tự hiện trong bài viết mà **không ai sửa lại code bài viết**.

Với chức năng `shared`, màn hình của mục người khác hiện dạng đọc, có tên người tạo, không có nút lưu và xóa. Admin có quyền quản lý thì vẫn thấy biểu mẫu.

### Agent kiến trúc

| | |
|---|---|
| Chạy bằng | Gemini API, dự phòng Groq, như agent phân tích |
| Khi nào | Sau agent phân tích, chỉ khi đặc tả có từ 2 chức năng trở lên |
| Nhận | Yêu cầu đã che và danh sách chức năng |
| Trả | JSON: với mỗi chức năng là `standalone`, `child` hoặc `toggle`, gắn vào đâu, và một câu lý do |
| Giới hạn | 2 lần gọi. Sai cả hai lần thì dừng, báo lý do, không đoán |

Code kiểm tra kết quả rồi ghép vào đặc tả. Người dùng vẫn duyệt **một lần**, trên một bản đặc tả có cả quan hệ. Agent kiến trúc không viết API hay SQL tự do.

## Lựa chọn đã cân nhắc

| Vấn đề | Chọn | Không chọn, vì |
|---|---|---|
| Agent kiến trúc được quyết định gì | Chọn trong 2 kiểu có sẵn | Tự thiết kế API tùy ý: code không sinh được tiêu chí và không kiểm tra được quyền |
| Có cần agent riêng không | Có, việc nhỏ và rõ | Gộp vào agent phân tích: tiết kiệm 1 đến 2 lần gọi, nhưng đặc tả một chức năng đã từng sai 3 lần liền, thêm việc sẽ dễ sai hơn |
| Đưa bình luận vào bài viết | Danh sách phần giao diện do code sinh | Cho agent bình luận sửa file bài viết: có thể làm hỏng phần đã đạt |
| Kiểm tra quyền mục cha | Hàm của bộ khung | Mỗi agent tự viết: dễ sót, và là lỗi lộ dữ liệu |

## Global Constraints

- **Không gọi model thật** ở việc 1 đến 5. Việc 6 báo số lần gọi và chờ người dùng cho phép.
- Không phát sinh phí. Không cài thêm phần mềm hay thư viện. Không mở máy ảo Android. Không thử thêm giới hạn của sandbox.
- Không sửa `src/`, `tests/`, `schemas/`, `prompts/`, `pytest.ini`. 575 test cũ luôn đạt.
- Mỗi chức năng tối đa 6 lần gọi Antigravity, 2 lần gọi review. Agent phân tích tối đa 4 lần, agent kiến trúc tối đa 2 lần cho mỗi yêu cầu. Lần gọi được ghi vào trạng thái trước khi gọi.
- Đặc tả cũ không có `parent` vẫn đọc được và chạy như trước.
- Yêu cầu của app thí điểm và tiêu chí đạt **chốt trước khi chạy**, không sửa sau khi thấy kết quả.
- Đổi prompt thì tăng version, giữ file cũ. Báo cáo sinh từ log, kết quả mock ghi rõ là mock. Chỉ dùng mock data.
- Chỉ commit khi người dùng yêu cầu.

## Review Focus

- Người dùng khác gọi thẳng `/api/comments/:id` của bình luận trong bài riêng tư: phải trả 404, không chỉ ẩn trên giao diện (việc 1).
- Bấm thích hai lần thật nhanh, hoặc hai người cùng thích: số đếm vẫn đúng (việc 1, 2).
- Chuyển bình luận sang bài khác bằng cách gửi `parentId` khi sửa: bị từ chối 400 (việc 2).
- `fix` chức năng cha làm hỏng chức năng con: test của con phải chạy lại và báo không đạt, bản tốt được giữ (việc 4).
- Phần bình luận tải lỗi: bài viết vẫn đọc được, lỗi chỉ hiện ở phần bình luận (việc 1).

## File Structure

| File | Việc | Thay đổi |
|---|---|---|
| `factory/template/api/src/parent.ts` | 1 | Mới: `requireParent`, `ownerName` |
| `factory/template/api/src/relations.ts`, `factory/template/client/src/parts.tsx` | 1 | Mới, do code sinh, bị khóa |
| `factory/template/client/src/ui/index.tsx` | 1 | Thêm `ToggleCount`, `ReadOnly` |
| `factory/schemas/spec.schema.json`, `factory/spec.py` | 2 | `parent`, `kind`, hợp đồng và tiêu chí cho 2 kiểu |
| `factory/architect.py`, `factory/schemas/relations.schema.json`, `factory/prompts/architect_v1.md` | 3 | Mới |
| `factory/workspace.py`, `factory/checks.py`, `factory/orchestrator.py`, `factory/tester.py`, `factory/cli.py` | 4 | Sinh file quan hệ, cho phép file mới, thứ tự làm, xóa và khôi phục theo quan hệ |
| `factory/mock/gop_y/` | 5 | App soạn sẵn có 3 chức năng |

---

### Task 1: Bộ khung hỗ trợ quan hệ

**Interfaces:**
- Produces, API: `requireParent(db: DatabaseSync, user: User, child: string, parentId: unknown): number` trả id hợp lệ, hoặc ném `FieldError` 400 khi thiếu hay sai kiểu, `HttpError` 404 khi không tồn tại hay không được xem.
- Produces, API: `ownerName(db: DatabaseSync, id: number): string`.
- Produces, dữ liệu sinh: `RELATIONS: Record<string, { parent: string; visibility: "private" | "shared"; adminManages: boolean }>`, trong đó hai giá trị sau là của chức năng cha.
- Produces, giao diện: `Parts({ of, id })`; mỗi phần là `export default function ({ parentId }: { parentId: number })` ở `client/src/parts/<ten>.tsx`. `ToggleCount({ testID, count, mine, label, onChange })`. `ReadOnly({ rows })`.

- [x] Viết test Node cho `requireParent`: cha `shared` thì mọi người qua, cha `private` thì người khác nhận 404, admin qua chỉ khi `adminManages`, `parentId` là `"1"`, `1.5`, `null` nhận 400, id không có nhận 404
- [x] Chạy, thấy lỗi vì chưa có hàm; viết `parent.ts`; chạy lại đạt
- [x] Thêm chức năng thử có quan hệ trong test: xóa cha thì con mất, tên bảng con đứng trước tên bảng cha theo bảng chữ cái vẫn mở được database
- [x] Viết `Parts`, `ToggleCount`, `ReadOnly`. Một phần bị lỗi khi tải thì chỉ phần đó hiện `ErrorText`
- [x] Chạy test API của bộ khung và build web, đạt

### Task 2: Đặc tả, hợp đồng, tiêu chí

**Interfaces:**
- Consumes: tên hàm và file của việc 1.
- Produces: `spec.children(spec, name) -> list[feature]`, `spec.ordered(spec) -> list[feature]` (cha trước con, còn lại giữ thứ tự), `contract(feature, spec)` và `criteria(feature, spec)` nhận thêm cả đặc tả.

- [x] Test đặc tả sai bị từ chối, mỗi trường hợp một thông báo riêng: cha không có, gắn vào chính mình, hai tầng, cha là `toggle`, `toggle` không có cha, `toggle` có trường, mục con đặt `visibility: private`
- [x] Test đặc tả cũ cho ra hợp đồng như trước, trừ phần tên bảng và cách hiện mục của người khác
- [x] Hợp đồng mục con ghi: `parentId` bắt buộc khi thêm, gửi khi sửa thì 400; danh sách thiếu `parentId` thì 400; tên bảng, cột và khóa ngoại; testID của phần nằm trong màn hình cha; cách tạo một mục cha trong test
- [x] Hợp đồng `toggle` ghi 3 đường dẫn, testID `<ten>-toggle` và `<ten>-count`
- [x] Hợp đồng `shared` ghi `ownerName` và cách hiện dạng đọc
- [x] Tiêu chí mới, mỗi cái một mã: không xem được cha thì mọi đường dẫn của con trả 404; xóa cha thì con mất; bình luận của bài này không hiện ở bài khác; bật hai lần vẫn đếm 1; hai người bật thì đếm 2; `mine` đúng với từng người
- [x] `describe` ghi quan hệ bằng lời, ví dụ "Bình luận: thuộc về Bài viết, xóa bài viết thì mất theo"

### Task 3: Agent kiến trúc

**Interfaces:**
- Produces: `architect.design(request: str, data: dict, runners, on_call) -> Design`, có `data` (đặc tả đã ghép), `calls`, `failures`, `reason`.

- [x] Test: đặc tả 1 chức năng thì không gọi model
- [x] Test: JSON sai hoặc quan hệ không hợp lệ thì gọi lại kèm lý do, sai lần hai thì dừng và lưu câu trả lời vào `dac-ta-loi/`
- [x] Test: tên chức năng lạ, thiếu chức năng, hoặc cố đổi trường của đặc tả thì bị từ chối
- [x] Viết prompt `architect_v1` theo Role / Context / Task, có ví dụ bình luận và lượt thích, dặn không gắn khi không chắc
- [x] Prompt phân tích `analyst_v4`: tách bình luận, lượt thích thành chức năng riêng, không tự ghi quan hệ
- [x] `new` và `revise` gọi agent kiến trúc, bản xem trước cộng đủ số lần gọi, audit log có bước `architect`

### Task 4: Vòng lặp nhiều chức năng

- [x] Test: làm theo thứ tự `ordered`; cha không đạt thì con không được làm và không tốn lần gọi nào
- [x] Factory sinh `relations.ts` và `parts.tsx` theo các chức năng **đã đạt cộng chức năng đang làm**, để bản giữa chừng luôn build được
- [x] `allowed` và kiểm tra import nhận `client/src/parts/<ten>.tsx`; file phần giao diện của chức năng khác vẫn bị khóa
- [x] Kiểm tra bằng code: bảng tên `<ten>` có cột `id`, `owner_id`, bảng con có khóa ngoại tới cha kèm `ON DELETE CASCADE`. Mở database trống rồi đọc bằng `PRAGMA`, không dò chữ trong code
- [x] Bài test của con phải không đạt khi app đã có cha nhưng chưa có con
- [x] `fix` chức năng cha: chạy lại test của mọi chức năng con, không đạt thì giữ bản cũ
- [x] Agent review nhận thêm mô tả của `parent.ts` và quan hệ của chức năng đang đọc

### Task 5: App mẫu bằng mock

- [x] Soạn `factory/mock/gop_y/`: bài góp ý, bình luận, lượt thích, có code và bài test đạt mọi tiêu chí
- [x] Chạy trọn luồng mock: `new`, `approve`, `fix` chức năng cha, `accept`, `report`
- [x] Cài 4 lỗi vào bản sao, bài test phải bắt được cả 4: đọc được bình luận của bài riêng tư, xóa bài không mất bình luận, thích hai lần đếm 2, bình luận hiện ở mọi bài
- [x] Chạy cả hai bộ test, và chạy lại app mẫu `tasks` để chắc phần CRUD không hỏng
- [x] Một agent độc lập đọc lại toàn bộ thay đổi của việc 1 đến 5, sửa các lỗi thật

### Kết quả việc 1 đến 5, ngày 31/12/2026

Chạy bằng mock, không gọi model thật. Kết quả này cho biết factory và bộ khung chạy đúng, chưa cho biết model thật viết được app loại này hay không.

- App góp ý có 3 chức năng (góp ý, bình luận, ủng hộ) đạt mọi kiểm tra. `fix` chức năng cha có chạy lại test của hai chức năng con.
- 4 lỗi cài sẵn đều bị bài test bắt. Các test này nằm trong `tests_factory/test_gop_y.py`.
- Agent độc lập tìm ra 9 lỗi, đã sửa. Hai lỗi nặng nhất: `revise` làm app cũ không mở được nữa, và chức năng tên `tables` ghi đè được test của bộ khung.
- Phần bật tắt luôn hiện trước mục con, để nút thích không nằm dưới danh sách bình luận dài.
- App tạo trước 3B chỉ mở và dùng được, không dùng được `fix`, `revise`, `resume`, `approve`.

### Task 6: App thí điểm bằng model thật

Yêu cầu, chốt từ bây giờ:

> App góp ý nội bộ cho nhân viên. Mọi người đăng góp ý gồm tiêu đề, nội dung và nhóm (môi trường làm việc, quy trình, phúc lợi), ai cũng đọc được. Mọi người bình luận dưới góp ý và bấm ủng hộ, mỗi người một lần. Admin xóa được góp ý và bình luận không phù hợp.

App này thử luôn những phần chưa từng chạy với model thật: dữ liệu dùng chung, quyền admin, nhiều chức năng.

| Agent | Tối đa | Thường |
|---|---|---|
| Phân tích, Gemini hoặc Groq | 4 | 1 đến 2 |
| Kiến trúc, Gemini hoặc Groq | 2 | 1 |
| Tester và lập trình, Antigravity | 18 | 6 |
| Review, Gemini | 6 | 3 |

Ước tính hạn mức Antigravity: app chi tiêu dùng 1% hạn mức tuần cho 2 lần gọi. Nếu mỗi lần gọi tương đương thì app này dùng khoảng 3%, tối đa khoảng 9%. Đây là ước tính từ **một** app, chức năng có quan hệ có thể tốn hơn.

- [x] Báo số lần gọi, chờ người dùng cho phép
- [x] Tạo đặc tả. Người dùng giao toàn bộ việc, nên Claude Code đọc và duyệt đặc tả thay
- [x] Chạy, không sửa code của app bằng tay
- [x] Mở app, thử bằng 3 tài khoản: người viết, người khác, admin
- [x] Sinh báo cáo app và số liệu
- [ ] Người dùng dùng thử và duyệt app

**Đạt khi:**

- Agent kiến trúc xác định đúng cả 3: góp ý đứng riêng, bình luận là mục con, ủng hộ là bật tắt.
- Cả 3 chức năng đạt toàn bộ test, không cần sửa tay.
- Thử tay không thấy ai làm được việc vượt quyền.

### Kết quả việc 6, ngày 31/12/2026

Lần chạy `20261231-111214`, model thật. Số liệu ở [báo cáo app](../reports/factory/app-gop-y.md) và [số liệu 3B](../reports/factory/phase3b-so-lieu.md).

- Đạt cả 3 tiêu chí. Agent kiến trúc chọn đúng cả 3 quan hệ. Cả 3 chức năng đạt ngay lần đầu, không sửa tay.
- Dùng 6 lần gọi Antigravity, 3 lần Gemini/Groq cho đặc tả và 3 lần Gemini để review. Agent review không nêu phát hiện nào.
- Thử trên trình duyệt và gọi thẳng API bằng 3 tài khoản: không ai làm được việc vượt quyền.
- Khác yêu cầu một điểm: admin sửa được cả nội dung góp ý và bình luận của người khác, trong khi yêu cầu chỉ nói xóa. Đặc tả chỉ có một quyền chung `admin_manages`.

### Task 7: Số liệu để quyết định phase 4

- [x] Từ log, tính số lần gọi, thời gian và hạn mức của mỗi chức năng, tách riêng kiểu thường, mục con và bật tắt
- [x] Ước tính hạn mức cho 5 chức năng của mạng xã hội, ghi rõ khoảng thấp và cao, và dựa trên bao nhiêu mẫu
- [x] Cập nhật lộ trình, thiết kế, nhật ký prompt

### Kết quả việc 7: ước tính cho mạng xã hội

Dựa trên **4 chức năng** đã làm bằng model thật, mỗi chức năng 2 lần gọi và tốn 1% đến 2% hạn mức tuần:

| 5 chức năng của phase 4 | Lần gọi Antigravity | Hạn mức tuần |
|---|---|---|
| Đạt ngay lần đầu | 10 | khoảng 5% đến 10% |
| Mọi chức năng đều dùng hết số lần sửa | 30 | khoảng 15% đến 30% |

Dòng thứ hai giả định mỗi lần sửa tốn như một lần viết mới. Chưa có số liệu thật về lần sửa, vì cả 4 chức năng đều đạt ngay. Phần nhóm và quyền xem trong nhóm khó hơn các chức năng đã thử, nên có thể tốn hơn.

## Không làm ở 3B

| Phần | Lý do |
|---|---|
| Nhóm và quyền xem bài trong nhóm | Cần thêm một quy định quyền mới: chỉ thành viên xem được. Đây là phần dễ lộ dữ liệu nhất, làm riêng ở phase 4, sau khi `requireParent` đã chạy đúng với model thật |
| Bình luận trả lời bình luận | Chỉ hỗ trợ một tầng |
| Số bình luận và lượt thích ngay ở bảng tin | Lấy theo từng bài nên chỉ hiện khi mở bài. Ghi lại cho phase 4 |
| Tin nhắn, thông báo, tải ảnh | Người dùng chưa quyết định có cần không |

## Quyết định sau 3B

| Kết quả việc 6 | Làm tiếp |
|---|---|
| Đạt cả 3 tiêu chí | Lập kế hoạch phase 4, mạng xã hội |
| Agent kiến trúc sai, phần còn lại đạt | Cho người dùng sửa quan hệ bằng `revise`, vẫn làm được phase 4 |
| Mục con hoặc bật tắt không đạt | Đưa thêm phần đó vào bộ khung, thử lại. Chưa làm phase 4 |
