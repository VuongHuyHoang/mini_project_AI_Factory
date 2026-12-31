import assert from "node:assert/strict";
import test from "node:test";
import { withApp } from "./helper.ts";

test("thêm công việc", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  assert.equal((await call("POST", "/api/tasks", { title: "A" }, token)).status, 201);
}));
