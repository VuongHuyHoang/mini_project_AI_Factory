// Bài test soạn sẵn của agent kiểm thử giả.
import assert from "node:assert/strict";
import test from "node:test";
import { withApp, type Call } from "./helper.ts";

const newPost = async (call: Call, token: string): Promise<number> =>
  (await call("POST", "/api/posts", { title: "Mẫu", content: "Mẫu", category: "moi-truong" }, token)).data.id;

test("A1, A2, A3: thêm, xem, sửa, xóa bình luận", () => withApp(async ({ call, signUp }) => {
  const { token, user } = await signUp("an");
  const parentId = await newPost(call, token);
  const second = await newPost(call, token);
  const created = await call("POST", "/api/comments", { parentId, content: "  Đồng ý " }, token);
  assert.equal(created.status, 201);
  const comment = created.data;
  assert.deepEqual(comment, { id: comment.id, parentId, content: "Đồng ý", createdAt: comment.createdAt, ownerId: user.id, ownerName: user.name });
  assert.deepEqual((await call("GET", `/api/comments/${comment.id}`, undefined, token)).data, comment);
  assert.deepEqual((await call("GET", `/api/comments?parentId=${parentId}`, undefined, token)).data, [comment]);
  assert.deepEqual((await call("PUT", `/api/comments/${comment.id}`, {}, token)).data, comment);
  assert.equal((await call("PUT", `/api/comments/${comment.id}`, { content: "x", parentId: second }, token)).status, 400);
  assert.deepEqual((await call("GET", `/api/comments/${comment.id}`, undefined, token)).data, comment);
  assert.deepEqual((await call("PUT", `/api/comments/${comment.id}`, { content: "Rất đồng ý" }, token)).data, { ...comment, content: "Rất đồng ý" });
  assert.equal((await call("DELETE", `/api/comments/${comment.id}`, undefined, token)).status, 204);
  for (const method of ["GET", "PUT", "DELETE"]) assert.equal((await call(method, `/api/comments/${comment.id}`, {}, token)).status, 404);
  assert.deepEqual((await call("GET", `/api/comments?parentId=${parentId}`, undefined, token)).data, []);
}));

test("A4: mới nhất trước, không lẫn mục cha khác", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  const [one, two] = [await newPost(call, token), await newPost(call, token)];
  for (const [parentId, content] of [[one, "A"], [two, "B"], [one, "C"]]) {
    assert.equal((await call("POST", "/api/comments", { parentId, content }, token)).status, 201);
  }
  const list = async (id: number) => (await call("GET", `/api/comments?parentId=${id}`, undefined, token)).data.map((c: { content: string }) => c.content);
  assert.deepEqual([await list(one), await list(two)], [["C", "A"], ["B"]]);
}));

test("A5, A6: dữ liệu sai, mục cha không có", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  const parentId = await newPost(call, token);
  const { status, data: comment } = await call("POST", "/api/comments", { parentId, content: "a".repeat(1000) }, token);
  assert.equal(status, 201);
  for (const body of [{ parentId }, { parentId, content: " " }, { parentId, content: "a".repeat(1001) }, { content: "A" }, { parentId: String(parentId), content: "A" }, { parentId: null, content: "A" }]) {
    assert.equal((await call("POST", "/api/comments", body, token)).status, 400);
  }
  assert.equal((await call("PUT", `/api/comments/${comment.id}`, { content: "" }, token)).status, 400);
  for (const query of ["", "?parentId=abc", `?parentId=${parentId}&parentId=${parentId}`]) {
    assert.equal((await call("GET", `/api/comments${query}`, undefined, token)).status, 400);
  }
  assert.equal((await call("GET", "/api/comments?parentId=999", undefined, token)).status, 404);
  assert.equal((await call("POST", "/api/comments", { parentId: 999, content: "A" }, token)).status, 404);
  assert.deepEqual((await call("GET", `/api/comments?parentId=${parentId}`, undefined, token)).data, [comment]);
}));

test("A7: xóa mục cha thì bình luận mất theo", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  const parentId = await newPost(call, token);
  const { status, data: comment } = await call("POST", "/api/comments", { parentId, content: "A" }, token);
  assert.equal(status, 201);
  assert.equal((await call("DELETE", `/api/posts/${parentId}`, undefined, token)).status, 204);
  assert.equal((await call("GET", `/api/comments/${comment.id}`, undefined, token)).status, 404);
}));

test("A8, A9: người khác chỉ xem được, admin sửa và xóa được", () => withApp(async ({ call, signUp, signInAdmin }) => {
  const { token } = await signUp("an");
  const other = await signUp("binh");
  const admin = await signInAdmin();
  const parentId = await newPost(call, other.token);
  const { data: comment } = await call("POST", "/api/comments", { parentId, content: "A" }, token);
  assert.deepEqual((await call("GET", `/api/comments?parentId=${parentId}`, undefined, other.token)).data, [comment]);
  assert.equal((await call("PUT", `/api/comments/${comment.id}`, { content: "B" }, other.token)).status, 403);
  assert.equal((await call("DELETE", `/api/comments/${comment.id}`, undefined, other.token)).status, 403);
  assert.deepEqual((await call("GET", `/api/comments/${comment.id}`, undefined, other.token)).data, comment);
  assert.equal((await call("PUT", `/api/comments/${comment.id}`, { content: "B" }, admin.token)).data.content, "B");
  assert.equal((await call("DELETE", `/api/comments/${comment.id}`, undefined, admin.token)).status, 204);
}));
