import assert from "node:assert/strict";
import test from "node:test";
import { withApp } from "./helper.ts";

test("thêm, xem, sửa, xóa ghi chú", () => withApp(async ({ call, signUp }) => {
  const { token, user } = await signUp("an");
  assert.deepEqual((await call("GET", "/api/notes", undefined, token)).data, []);
  const created = await call("POST", "/api/notes", { title: " Họp nhóm ", body: "9 giờ" }, token);
  assert.equal(created.status, 201);
  const note = created.data;
  assert.deepEqual(note, { id: note.id, title: "Họp nhóm", body: "9 giờ", createdAt: note.createdAt, ownerId: user.id });
  assert.ok(!Number.isNaN(Date.parse(note.createdAt)));
  assert.deepEqual((await call("GET", `/api/notes/${note.id}`, undefined, token)).data, note);

  const updated = await call("PUT", `/api/notes/${note.id}`, { title: "Họp tổ" }, token);
  assert.deepEqual([updated.status, updated.data], [200, { ...note, title: "Họp tổ" }]);
  assert.equal((await call("DELETE", `/api/notes/${note.id}`, undefined, token)).status, 204);
  assert.equal((await call("GET", `/api/notes/${note.id}`, undefined, token)).status, 404);
}));

test("danh sách mới nhất trước", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  for (const title of ["A", "B", "C"]) await call("POST", "/api/notes", { title }, token);
  const { data } = await call("GET", "/api/notes", undefined, token);
  assert.deepEqual(data.map((n: { title: string }) => n.title), ["C", "B", "A"]);
}));

test("dữ liệu sai trả 400", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  for (const body of [{}, { title: "  " }, { title: 5 }, { title: "a".repeat(201) }, { title: "a", body: 5 }]) {
    assert.equal((await call("POST", "/api/notes", body, token)).status, 400, JSON.stringify(body).slice(0, 40));
  }
  const { data: note } = await call("POST", "/api/notes", { title: "a".repeat(200) }, token);
  assert.equal((await call("PUT", `/api/notes/${note.id}`, { title: "" }, token)).status, 400);
  assert.deepEqual((await call("GET", `/api/notes/${note.id}`, undefined, token)).data, note);
}));

test("không xem được ghi chú của người khác", () => withApp(async ({ call, signUp }) => {
  const an = await signUp("an");
  const binh = await signUp("binh");
  const { data: note } = await call("POST", "/api/notes", { title: "Riêng tư" }, an.token);
  assert.deepEqual((await call("GET", "/api/notes", undefined, binh.token)).data, []);
  const missing = await call("GET", "/api/notes/999", undefined, binh.token);
  for (const [method, body] of [["GET", undefined], ["PUT", { title: "Sửa" }], ["DELETE", undefined]] as const) {
    const reply = await call(method, `/api/notes/${note.id}`, body, binh.token);
    assert.deepEqual([reply.status, reply.data], [404, missing.data], method);
  }
  assert.deepEqual((await call("GET", `/api/notes/${note.id}`, undefined, an.token)).data, note);
}));

test("admin xem được mọi ghi chú", () => withApp(async ({ call, signUp, signInAdmin }) => {
  const an = await signUp("an");
  const admin = await signInAdmin();
  const { data: note } = await call("POST", "/api/notes", { title: "Của An" }, an.token);
  assert.deepEqual((await call("GET", "/api/notes", undefined, admin.token)).data, [note]);
  assert.equal((await call("GET", `/api/notes/${note.id}`, undefined, admin.token)).status, 200);
}));

test("nội dung giữ nguyên văn", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  const title = "Họp <script>alert(1)</script> 'nháy' \"kép\" 🎉";
  const body = "Dòng 1\nDòng 2'; DROP TABLE notes; --";
  const { data } = await call("POST", "/api/notes", { title, body }, token);
  assert.deepEqual([data.title, data.body], [title, body]);
  assert.equal((await call("GET", "/api/notes", undefined, token)).data.length, 1);
}));

test("id lạ trả 404", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  await call("POST", "/api/notes", { title: "A" }, token);
  for (const id of ["0", "-1", "abc", "1abc", "1.0", "9".repeat(30)]) {
    assert.equal((await call("GET", `/api/notes/${id}`, undefined, token)).status, 404, id);
  }
}));

test("giới hạn độ dài tính cả khoảng trắng của nội dung", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  const long = await call("POST", "/api/notes", { title: "A", body: "x" + " ".repeat(20_000) }, token);
  assert.equal(long.status, 400);
  assert.equal((await call("POST", "/api/notes", { title: `  ${"a".repeat(200)}  ` }, token)).status, 201);
}));
