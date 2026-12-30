// Bài kiểm tra ẩn của factory. Agent không được thấy file này.
import assert from "node:assert/strict";
import test from "node:test";
import { withApp } from "./helper.ts";

test("[ẩn] thêm, xem, sửa, xóa công việc", () => withApp(async ({ call, signUp }) => {
  const { token, user } = await signUp("an");
  assert.deepEqual((await call("GET", "/api/tasks", undefined, token)).data, []);
  const created = await call("POST", "/api/tasks", { title: "  Viết báo cáo " }, token);
  assert.equal(created.status, 201);
  const task = created.data;
  assert.deepEqual(task, { id: task.id, title: "Viết báo cáo", done: false, createdAt: task.createdAt, ownerId: user.id });
  assert.ok(!Number.isNaN(Date.parse(task.createdAt)));
  assert.deepEqual((await call("GET", `/api/tasks/${task.id}`, undefined, token)).data, task);
  const done = await call("PUT", `/api/tasks/${task.id}`, { done: true }, token);
  assert.deepEqual([done.status, done.data], [200, { ...task, done: true }]);
  const renamed = await call("PUT", `/api/tasks/${task.id}`, { title: "Nộp báo cáo" }, token);
  assert.deepEqual(renamed.data, { ...task, title: "Nộp báo cáo", done: true });
  assert.deepEqual((await call("GET", "/api/tasks", undefined, token)).data, [renamed.data]);
  assert.equal((await call("DELETE", `/api/tasks/${task.id}`, undefined, token)).status, 204);
  assert.equal((await call("GET", `/api/tasks/${task.id}`, undefined, token)).status, 404);
}));

test("[ẩn] lọc theo trạng thái, mới nhất trước", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  for (const [title, done] of [["A", false], ["B", true], ["C", false], ["D", true]]) {
    assert.equal((await call("POST", "/api/tasks", { title, done }, token)).data.done, done);
  }
  const titles = async (query: string) =>
    (await call("GET", `/api/tasks${query}`, undefined, token)).data.map((t: { title: string }) => t.title);
  assert.deepEqual(await titles(""), ["D", "C", "B", "A"]);
  assert.deepEqual(await titles("?done=true"), ["D", "B"]);
  assert.deepEqual(await titles("?done=false"), ["C", "A"]);
  assert.equal((await call("GET", "/api/tasks?done=1", undefined, token)).status, 400);
}));

test("[ẩn] dữ liệu sai trả 400 và không đổi gì", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  for (const body of [{}, { title: "  " }, { title: 5 }, { title: "a".repeat(201) }, { title: "a", done: 1 }, { title: "a", done: "true" }]) {
    assert.equal((await call("POST", "/api/tasks", body, token)).status, 400, JSON.stringify(body).slice(0, 40));
  }
  assert.deepEqual((await call("GET", "/api/tasks", undefined, token)).data, []);
  const { data: task } = await call("POST", "/api/tasks", { title: "a".repeat(200) }, token);
  for (const body of [{ title: "" }, { done: null }, { title: "b", done: "không" }]) {
    assert.equal((await call("PUT", `/api/tasks/${task.id}`, body, token)).status, 400, JSON.stringify(body));
  }
  assert.deepEqual((await call("GET", `/api/tasks/${task.id}`, undefined, token)).data, task);
}));

test("[ẩn] chỉ thấy công việc của mình, kể cả admin", () => withApp(async ({ call, signUp, signInAdmin }) => {
  const an = await signUp("an");
  const { data: task } = await call("POST", "/api/tasks", { title: "Riêng tư" }, an.token);
  for (const other of [await signUp("binh"), await signInAdmin()]) {
    assert.deepEqual((await call("GET", "/api/tasks", undefined, other.token)).data, []);
    for (const [method, body] of [["GET", undefined], ["PUT", { title: "Sửa" }], ["DELETE", undefined]] as const) {
      assert.equal((await call(method, `/api/tasks/${task.id}`, body, other.token)).status, 404, method);
    }
  }
  assert.deepEqual((await call("GET", `/api/tasks/${task.id}`, undefined, an.token)).data, task);
  assert.equal((await call("GET", "/api/tasks")).status, 401);
}));
