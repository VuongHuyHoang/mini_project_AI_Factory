import { router } from "expo-router";
import { Button, EmptyText, List, ListItem, Loading, Screen } from "../../../src/ui";
import { useLoad } from "../../../src/useLoad";

export type Task = { id: number; title: string; done: boolean; createdAt: string; ownerId: number };

export default function Tasks() {
  const { data: tasks, error, reload } = useLoad<Task[]>("/api/tasks");
  return (
    <Screen title="Công việc" back={{ href: "/", title: "Trang chính" }}>
      <Button title="Thêm công việc" testID="tasks-add" onPress={() => router.push("/tasks/new")} />
      {(!tasks || error) && <Loading error={error} onRetry={reload} />}
      {tasks?.length === 0 && <EmptyText testID="tasks-empty" message="Chưa có công việc nào. Hãy thêm công việc đầu tiên." />}
      {!!tasks?.length && (
        <List>
          {tasks.map((task) => (
            <ListItem
              key={task.id} href={`/tasks/${task.id}`} testID={`tasks-item-${task.id}`}
              title={task.title} detail={task.done ? "Đã xong" : "Chưa xong"}
            />
          ))}
        </List>
      )}
    </Screen>
  );
}
