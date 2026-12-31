import assert from "node:assert/strict";
import test from "node:test";
import { withApp } from "./helper.ts";

test("thêm góp ý", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  assert.equal((await call("POST", "/api/posts", { title: "A", content: "B", category: "quy-trinh" }, token)).status, 201);
}));
