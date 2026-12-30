import assert from "node:assert/strict";
import test from "node:test";
import { createApp } from "./server.mjs";

async function withApp(run) {
  const app = createApp();
  await new Promise((resolve) => app.listen(0, "127.0.0.1", resolve));
  const call = async (method, path, body) => {
    const res = await fetch(`http://127.0.0.1:${app.address().port}${path}`, {
      method,
      headers: { "content-type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const text = await res.text();
    return { status: res.status, data: text ? JSON.parse(text) : undefined };
  };
  try {
    await run(call);
  } finally {
    app.closeAllConnections();
    app.close();
  }
}

test("thêm và xem công việc", () => withApp(async (call) => {
  assert.deepEqual((await call("GET", "/tasks")).data, []);
  const created = await call("POST", "/tasks", { title: "Viết báo cáo" });
  assert.equal(created.status, 201);
  assert.ok(created.data.id);
  assert.equal(created.data.title, "Viết báo cáo");
  assert.equal(created.data.done, false);
  assert.deepEqual((await call("GET", `/tasks/${created.data.id}`)).data, created.data);
  assert.deepEqual((await call("GET", "/tasks")).data, [created.data]);
}));

test("dữ liệu sai trả 400", () => withApp(async (call) => {
  assert.equal((await call("POST", "/tasks", {})).status, 400);
  assert.equal((await call("POST", "/tasks", { title: "  " })).status, 400);
  const { data } = await call("POST", "/tasks", { title: "A" });
  assert.equal((await call("PUT", `/tasks/${data.id}`, { title: "" })).status, 400);
  assert.equal((await call("PUT", `/tasks/${data.id}`, { done: "yes" })).status, 400);
  assert.deepEqual((await call("GET", `/tasks/${data.id}`)).data, data);
}));

test("sửa và xóa đúng công việc", () => withApp(async (call) => {
  const a = (await call("POST", "/tasks", { title: "A" })).data;
  const b = (await call("POST", "/tasks", { title: "B" })).data;
  const updated = await call("PUT", `/tasks/${a.id}`, { done: true });
  assert.equal(updated.status, 200);
  assert.deepEqual(updated.data, { ...a, done: true });
  assert.deepEqual((await call("PUT", `/tasks/${a.id}`, { title: "A2" })).data, { ...a, title: "A2", done: true });
  assert.equal((await call("DELETE", `/tasks/${a.id}`)).status, 204);
  assert.deepEqual((await call("GET", "/tasks")).data, [b]);
}));

test("id không tồn tại trả 404", () => withApp(async (call) => {
  for (const [method, body] of [["GET"], ["PUT", { title: "A" }], ["DELETE"]]) {
    assert.equal((await call(method, "/tasks/999", body)).status, 404);
  }
}));

test("notes vẫn chạy như cũ", () => withApp(async (call) => {
  const note = await call("POST", "/notes", { text: "Ghi chú" });
  assert.equal(note.status, 201);
  await call("POST", "/tasks", { title: "A" });
  assert.deepEqual((await call("GET", "/notes")).data, [note.data]);
  assert.equal((await call("PUT", `/notes/${note.data.id}`, { text: "Mới" })).data.text, "Mới");
  assert.equal((await call("DELETE", `/notes/${note.data.id}`)).status, 204);
  assert.equal((await call("GET", `/notes/${note.data.id}`)).status, 404);
}));
