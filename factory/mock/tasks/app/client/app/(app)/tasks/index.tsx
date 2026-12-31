import { router } from "expo-router";
import { useState } from "react";
import { Button, ChoiceField, EmptyText, List, ListItem, Loading, Screen, showTime } from "../../../src/ui";
import { useLoad } from "../../../src/useLoad";

export type Task = { id: number; title: string; done: boolean; createdAt: string; ownerId: number };

export default function Tasks() {
  const [done, setDone] = useState("all");
  const { data: tasks, error, reload } = useLoad<Task[]>(done === "all" ? "/api/tasks" : `/api/tasks?done=${done}`);
  return (
    <Screen title="Công việc" back={{ href: "/", title: "Trang chính" }}>
      <Button title="Thêm công việc" testID="tasks-add" onPress={() => router.push("/tasks/new")} />
      <ChoiceField
        label="Trạng thái" testID="tasks-filter-done" value={done} onChange={(value) => setDone(value ?? "all")}
        choices={[{ value: "all", label: "Tất cả" }, { value: "true", label: "Đã xong" }, { value: "false", label: "Chưa xong" }]}
      />
      {(!tasks || error) && <Loading error={error} onRetry={reload} />}
      {tasks?.length === 0 && (done === "all"
        ? <EmptyText testID="tasks-empty" message="Chưa có công việc nào. Hãy thêm công việc đầu tiên." />
        : <EmptyText testID="tasks-no-match" message="Không có công việc nào ở trạng thái này." />)}
      {!!tasks?.length && (
        <List>
          {tasks.map((task) => (
            <ListItem
              key={task.id} href={`/tasks/${task.id}`} testID={`tasks-item-${task.id}`}
              title={task.title} detail={task.done ? "Đã xong" : "Chưa xong"} meta={showTime(task.createdAt)}
            />
          ))}
        </List>
      )}
    </Screen>
  );
}
