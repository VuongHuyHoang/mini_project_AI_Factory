// Bình luận, hiện dưới mỗi góp ý.
import { useState } from "react";
import { request } from "../api";
import { useSession } from "../session";
import { Button, DeleteButton, EmptyText, Entry, ErrorText, Field, Form, Loading, Section } from "../ui";
import { useLoad } from "../useLoad";

type Item = { id: number; parentId: number; ownerId: number; ownerName: string; createdAt: string; content: string };

export default function Comments({ parentId }: { parentId: number }) {
  const { user } = useSession();
  const { data: items, error: loadError, reload } = useLoad<Item[]>(`/api/comments?parentId=${parentId}`);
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
    const done = editing ? await send("PUT", `/api/comments/${editing.id}`, { content }) : await send("POST", "/api/comments", { content, parentId });
    if (done) open(null);
  }

  async function remove(item: Item) {
    if ((await send("DELETE", `/api/comments/${item.id}`)) && editing?.id === item.id) open(null);
  }

  return (
    <Section title="Bình luận">
      <Form>
        <Field label="Nội dung" testID="comments-content" value={content} onChangeText={setContent} maxLength={1000} multiline />
        <ErrorText name="comments" message={loadError ? null : error} />
        <Button title={editing ? "Lưu thay đổi" : "Gửi"} testID="comments-save" onPress={save} />
        {editing && <Button title="Thôi sửa" testID="comments-cancel" kind="secondary" onPress={() => open(null)} />}
      </Form>
      {(!items || loadError) && <Loading name="comments" error={loadError} onRetry={reload} />}
      {items?.length === 0 && <EmptyText testID="comments-empty" message="Chưa có bình luận nào." />}
      {items?.map((item) => (
        <Entry key={item.id} testID={`comments-item-${item.id}`} owner={item.ownerName} time={item.createdAt} lines={[item.content]}>
          {(item.ownerId === user?.id || user?.role === "admin") && (
            <>
              <Button title="Sửa" testID={`comments-edit-${item.id}`} kind="secondary" onPress={() => open(item)} />
              <DeleteButton title="Xóa" testID={`comments-delete-${item.id}`} onConfirm={() => remove(item)} />
            </>
          )}
        </Entry>
      ))}
    </Section>
  );
}
