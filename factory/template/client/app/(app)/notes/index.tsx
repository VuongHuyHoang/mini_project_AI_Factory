import { router } from "expo-router";
import { Button, EmptyText, List, ListItem, Loading, Screen, showTime } from "../../../src/ui";
import { useLoad } from "../../../src/useLoad";

export type Note = { id: number; title: string; body: string; createdAt: string; ownerId: number };

export default function Notes() {
  const { data: notes, error, reload } = useLoad<Note[]>("/api/notes");
  return (
    <Screen title="Ghi chú" back={{ href: "/", title: "Trang chính" }}>
      <Button title="Thêm ghi chú" testID="notes-add" onPress={() => router.push("/notes/new")} />
      {(!notes || error) && <Loading error={error} onRetry={reload} />}
      {notes?.length === 0 && <EmptyText testID="notes-empty" message="Chưa có ghi chú nào. Hãy thêm ghi chú đầu tiên." />}
      {!!notes?.length && (
        <List>
          {notes.map((note) => (
            <ListItem
              key={note.id} href={`/notes/${note.id}`} testID={`notes-item-${note.id}`}
              title={note.title} detail={note.body} meta={showTime(note.createdAt)}
            />
          ))}
        </List>
      )}
    </Screen>
  );
}
