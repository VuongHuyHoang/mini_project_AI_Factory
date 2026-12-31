// Bài test soạn sẵn của agent kiểm thử giả.
import assert from "node:assert/strict";
import test from "node:test";
import { withApp } from "./helper.ts";

const POST = { title: "Thêm cây xanh", content: "Văn phòng nên có cây", category: "moi-truong" };

test("A1, A2, A3: thêm, xem, sửa, xóa góp ý", () => withApp(async ({ call, signUp }) => {
  const { token, user } = await signUp("an");
  const created = await call("POST", "/api/posts", { ...POST, title: "  Thêm cây xanh " }, token);
  assert.equal(created.status, 201);
  const post = created.data;
  assert.deepEqual(post, { id: post.id, ...POST, createdAt: post.createdAt, ownerId: user.id, ownerName: user.name });
  assert.deepEqual((await call("GET", `/api/posts/${post.id}`, undefined, token)).data, post);
  assert.deepEqual((await call("GET", "/api/posts", undefined, token)).data, [post]);
  const updated = await call("PUT", `/api/posts/${post.id}`, { category: "phuc-loi" }, token);
  assert.deepEqual([updated.status, updated.data], [200, { ...post, category: "phuc-loi" }]);
  assert.equal((await call("DELETE", `/api/posts/${post.id}`, undefined, token)).status, 204);
  for (const method of ["GET", "PUT", "DELETE"]) assert.equal((await call(method, `/api/posts/${post.id}`, {}, token)).status, 404);
  assert.deepEqual((await call("GET", "/api/posts", undefined, token)).data, []);
}));

test("A4, A6: mới nhất trước, lọc theo nhóm", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  for (const [title, category] of [["A", "quy-trinh"], ["B", "phuc-loi"], ["C", "quy-trinh"]]) {
    assert.equal((await call("POST", "/api/posts", { ...POST, title, category }, token)).status, 201);
  }
  const titles = async (query: string) => (await call("GET", `/api/posts${query}`, undefined, token)).data.map((p: { title: string }) => p.title);
  assert.deepEqual(await titles(""), ["C", "B", "A"]);
  assert.deepEqual(await titles("?category=quy-trinh"), ["C", "A"]);
  assert.equal((await call("GET", "/api/posts?category=la", undefined, token)).status, 400);
}));

test("A5: dữ liệu sai trả 400", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  const { data: post } = await call("POST", "/api/posts", { title: "a".repeat(200), content: "b".repeat(5000), category: "quy-trinh" }, token);
  for (const wrong of [{ title: "" }, { title: "a".repeat(201) }, { content: " " }, { content: "b".repeat(5001) }, { category: "la" }, { category: null }]) {
    assert.equal((await call("POST", "/api/posts", { ...POST, ...wrong }, token)).status, 400);
    assert.equal((await call("PUT", `/api/posts/${post.id}`, wrong, token)).status, 400);
  }
  assert.equal((await call("POST", "/api/posts", { title: "A", content: "B" }, token)).status, 400);
  assert.deepEqual((await call("GET", "/api/posts", undefined, token)).data, [post]);
}));

test("A7, A8: người khác chỉ xem được, admin sửa và xóa được", () => withApp(async ({ call, signUp, signInAdmin }) => {
  const { token } = await signUp("an");
  const other = await signUp("binh");
  const admin = await signInAdmin();
  const { data: post } = await call("POST", "/api/posts", POST, token);
  assert.deepEqual((await call("GET", "/api/posts", undefined, other.token)).data, [post]);
  assert.equal((await call("PUT", `/api/posts/${post.id}`, { title: "Sửa" }, other.token)).status, 403);
  assert.equal((await call("DELETE", `/api/posts/${post.id}`, undefined, other.token)).status, 403);
  assert.deepEqual((await call("GET", `/api/posts/${post.id}`, undefined, other.token)).data, post);
  assert.deepEqual((await call("PUT", `/api/posts/${post.id}`, { title: "Sửa" }, admin.token)).data, { ...post, title: "Sửa" });
  assert.equal((await call("DELETE", `/api/posts/${post.id}`, undefined, admin.token)).status, 204);
}));
