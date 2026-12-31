// Thêm ghi chú khi id là "new", ngược lại là xem và sửa.
import { useLocalSearchParams } from "expo-router";
import { useState } from "react";
import { request } from "../../../src/api";
import { Parts } from "../../../src/parts";
import { ActionRow, Button, DeleteButton, ErrorText, Field, Form, Loading, Screen } from "../../../src/ui";
import { useLeave } from "../../../src/useLeave";
import { useLoad } from "../../../src/useLoad";
import type { Note } from "./index";

export default function NoteScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const isNew = id === "new";
  return (
    <Screen title={isNew ? "Thêm ghi chú" : "Sửa ghi chú"} back={{ href: "/notes", title: "Ghi chú" }}>
      {isNew ? <NoteForm /> : <ExistingNote id={id} />}
    </Screen>
  );
}

function ExistingNote({ id }: { id: string }) {
  const { data: note, error, reload } = useLoad<Note>(`/api/notes/${id}`);
  if (!note) return <Loading error={error} onRetry={reload} />;
  return (
    <>
      <NoteForm note={note} />
      <Parts of="notes" id={note.id} />
    </>
  );
}

function NoteForm({ note }: { note?: Note }) {
  const [title, setTitle] = useState(note?.title ?? "");
  const [body, setBody] = useState(note?.body ?? "");
  const [error, setError] = useState<string | null>(null);
  const leave = useLeave("/notes");

  /** Gửi lên API rồi về danh sách. Lỗi thì ở lại và giữ nội dung đang viết. */
  async function send(method: "POST" | "PUT" | "DELETE", data?: unknown) {
    setError(null);
    try {
      await request(method, note ? `/api/notes/${note.id}` : "/api/notes", data);
      leave();
    } catch (problem) {
      setError((problem as Error).message);
    }
  }

  return (
    <Form>
      <Field label="Tiêu đề" testID="notes-title" value={title} onChangeText={setTitle} maxLength={200} />
      <Field label="Nội dung" testID="notes-body" value={body} onChangeText={setBody} maxLength={10_000} multiline />
      <ErrorText message={error} />
      <ActionRow>
        <Button title="Lưu" testID="notes-save" icon="save" onPress={() => send(note ? "PUT" : "POST", { title, body })} />
        {note && <DeleteButton title="Xóa ghi chú" testID="notes-delete" onConfirm={() => send("DELETE")} />}
      </ActionRow>
    </Form>
  );
}
