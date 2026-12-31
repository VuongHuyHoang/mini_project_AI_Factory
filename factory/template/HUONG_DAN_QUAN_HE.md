# Hướng dẫn viết chức năng gắn vào chức năng khác

Đọc sau `HUONG_DAN_AGENT.md`. Có hai kiểu, hợp đồng ghi rõ là kiểu nào:

- **Mục con**, ví dụ bình luận của bài viết.
- **Bật tắt**, ví dụ thích bài viết: mỗi người một lần, có số đếm.

## File phải có

`api/src/features/<ten>.ts`, `api/test/<ten>.test.ts` và `client/src/parts/<ten>.tsx`. File cuối đang là file tạm, hãy thay toàn bộ nội dung. Không tạo màn hình trong `client/app/`. Không sửa chức năng cha: màn hình của nó đã tự hiện phần này.

## API

Mọi route phải kiểm tra mục cha bằng hàm trong `api/src/parent.ts`, vì không xem được mục cha thì phải trả 404:

| Route | Cách gọi |
|---|---|
| `GET /` có `?parentId=` | `const parentId = requireParent(context, "<ten>", "query");` |
| `POST /` | `const parentId = requireParent(context, "<ten>", "body");` |
| `/:parentId` của kiểu bật tắt | `const parentId = requireParent(context, "<ten>", "params");` |
| `/:id` của mục con | Đọc mục, không có thì 404, rồi `checkParent(context, "<ten>", item.parentId);`, sau đó mới kiểm tra người tạo và trả 403 |

`context` là tham số đầy đủ của `handler`. Khi sửa mục con, `body.parentId !== undefined` thì ném `new FieldError("parentId", "Không đổi được {field}")`. `FieldError` và `HttpError` lấy từ `../feature.ts`.

Bảng theo mẫu, `posts` thay bằng bảng của chức năng cha:

```sql
parent_id INTEGER NOT NULL REFERENCES "posts"(id) ON DELETE CASCADE
```

Kiểu bật tắt có thêm `UNIQUE (parent_id, owner_id)`, bật bằng `INSERT OR IGNORE` để gọi hai lần vẫn đúng, và đếm bằng `count(*)`.

## Giao diện

Mẫu cho mục con có một trường `content`. Hợp đồng có thêm trường nào thì thêm ô nhập và dòng chữ cho trường đó.

```tsx
import { useState } from "react";
import { request } from "../api";
import { useSession } from "../session";
import { Button, DeleteButton, EmptyText, Entry, ErrorText, Field, Form, Loading, Section } from "../ui";
import { useLoad } from "../useLoad";

type Item = { id: number; parentId: number; ownerId: number; ownerName: string; createdAt: string; content: string };

export default function Items({ parentId }: { parentId: number }) {
  const { user } = useSession();
  const { data: items, error: loadError, reload } = useLoad<Item[]>(`/api/<ten>?parentId=${parentId}`);
  const [editing, setEditing] = useState<Item | null>(null);
  const [content, setContent] = useState("");
  const [error, setError] = useState<string | null>(null);

  function open(item: Item | null) {
    setEditing(item);
    setContent(item?.content ?? "");
    setError(null);
  }

  async function send(method: "POST" | "PUT" | "DELETE", path: string, data?: unknown) {
    setError(null);
    try {
      await request(method, path, data);
    } catch (problem) {
      setError((problem as Error).message);
      return false;
    }
    await reload();
    return true;
  }

  async function save() {
    const done = editing ? await send("PUT", `/api/<ten>/${editing.id}`, { content }) : await send("POST", "/api/<ten>", { content, parentId });
    if (done) open(null);
  }

  async function remove(item: Item) {
    if ((await send("DELETE", `/api/<ten>/${item.id}`)) && editing?.id === item.id) open(null);
  }

  return (
    <Section title="...">
      <Form>
        <Field label="Nội dung" testID="<ten>-content" value={content} onChangeText={setContent} multiline />
        <ErrorText name="<ten>" message={loadError ? null : error} />
        <Button title={editing ? "Lưu thay đổi" : "Gửi"} testID="<ten>-save" onPress={save} />
        {editing && <Button title="Thôi sửa" testID="<ten>-cancel" kind="secondary" onPress={() => open(null)} />}
      </Form>
      {(!items || loadError) && <Loading name="<ten>" error={loadError} onRetry={reload} />}
      {items?.length === 0 && <EmptyText testID="<ten>-empty" message="..." />}
      {items?.map((item) => (
        <Entry key={item.id} testID={`<ten>-item-${item.id}`} owner={item.ownerName} time={item.createdAt} lines={[item.content]}>
          {item.ownerId === user?.id && (
            <>
              <Button title="Sửa" testID={`<ten>-edit-${item.id}`} kind="secondary" onPress={() => open(item)} />
              <DeleteButton title="Xóa" testID={`<ten>-delete-${item.id}`} onConfirm={() => remove(item)} />
            </>
          )}
        </Entry>
      ))}
    </Section>
  );
}
```

- Hợp đồng cho admin sửa, xóa mục của mọi người thì điều kiện hiện nút là `item.ownerId === user?.id || user?.role === "admin"`.
- `Entry` đã tự hiện avatar tròn chữ cái đầu từ `owner` và định dạng thời gian từ `time`. Nút `Sửa` nên thêm `icon="edit"`, nút `Lưu` thêm `icon="save"`.
- Kiểu bật tắt: tải `{ count, mine }` bằng `useLoad`, hiện bằng `ToggleCount` với `name="<ten>"`. Bọc trong `Form`, không dùng `Section`, vì chữ trên nút đã là tên chức năng. `onChange` gọi `PUT` khi bật, `DELETE` khi tắt, rồi `await reload()`. Bắt lỗi và hiện bằng `ErrorText` có `name`.
- Mỗi lúc chỉ có một phần tử lỗi: đang có lỗi tải thì không hiện lỗi khi lưu.
- Lỗi của phần này luôn dùng `name="<ten>"` ở `ErrorText` và `Loading`, để không lẫn với lỗi của mục cha.
