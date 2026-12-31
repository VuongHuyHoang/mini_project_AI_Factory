// Thêm công việc khi id là "new", ngược lại là xem và sửa.
import { useLocalSearchParams } from "expo-router";
import { useState } from "react";
import { request } from "../../../src/api";
import { Parts } from "../../../src/parts";
import { Button, DeleteButton, ErrorText, Field, Form, Loading, Screen, Toggle } from "../../../src/ui";
import { useLeave } from "../../../src/useLeave";
import { useLoad } from "../../../src/useLoad";
import type { Task } from "./index";

export default function TaskScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const isNew = id === "new";
  return (
    <Screen title={isNew ? "Thêm công việc" : "Sửa công việc"} back={{ href: "/tasks", title: "Công việc" }}>
      {isNew ? <TaskForm /> : <ExistingTask id={id} />}
    </Screen>
  );
}

function ExistingTask({ id }: { id: string }) {
  const { data: task, error, reload } = useLoad<Task>(`/api/tasks/${id}`);
  if (!task) return <Loading error={error} onRetry={reload} />;
  return (
    <>
      <TaskForm task={task} />
      <Parts of="tasks" id={task.id} />
    </>
  );
}

function TaskForm({ task }: { task?: Task }) {
  const [title, setTitle] = useState(task?.title ?? "");
  const [done, setDone] = useState(task?.done ?? false);
  const [error, setError] = useState<string | null>(null);
  const leave = useLeave("/tasks");

  /** Gửi lên API rồi về danh sách. Lỗi thì ở lại và giữ nội dung đang viết. */
  async function send(method: "POST" | "PUT" | "DELETE", data?: unknown) {
    setError(null);
    try {
      await request(method, task ? `/api/tasks/${task.id}` : "/api/tasks", data);
      leave();
    } catch (problem) {
      setError((problem as Error).message);
    }
  }

  return (
    <Form>
      <Field label="Tiêu đề" testID="tasks-title" value={title} onChangeText={setTitle} maxLength={200} />
      <Toggle label="Trạng thái" testID="tasks-done" value={done} onChange={setDone} on="Đã xong" off="Chưa xong" />
      <ErrorText message={error} />
      <Button title="Lưu" testID="tasks-save" onPress={() => send(task ? "PUT" : "POST", { title, done })} />
      {task && <DeleteButton title="Xóa công việc" testID="tasks-delete" onConfirm={() => send("DELETE")} />}
    </Form>
  );
}
