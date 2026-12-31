import assert from "node:assert/strict";
import test from "node:test";
import { withApp } from "./helper.ts";

test("thêm bình luận", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  const { data: post } = await call("POST", "/api/posts", { title: "A", content: "B", category: "quy-trinh" }, token);
  assert.equal((await call("POST", "/api/comments", { parentId: post.id, content: "C" }, token)).status, 201);
}));
