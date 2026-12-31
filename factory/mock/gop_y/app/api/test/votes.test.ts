import assert from "node:assert/strict";
import test from "node:test";
import { withApp } from "./helper.ts";

test("ủng hộ", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  const { data: post } = await call("POST", "/api/posts", { title: "A", content: "B", category: "quy-trinh" }, token);
  assert.deepEqual((await call("PUT", `/api/votes/${post.id}`, undefined, token)).data, { count: 1, mine: true });
}));
