// Bài test soạn sẵn của agent kiểm thử giả.
import assert from "node:assert/strict";
import test from "node:test";
import { withApp, type Call } from "./helper.ts";

const newPost = async (call: Call, token: string): Promise<number> =>
  (await call("POST", "/api/posts", { title: "Mẫu", content: "Mẫu", category: "moi-truong" }, token)).data.id;

const OFF = { count: 0, mine: false };
const ON = { count: 1, mine: true };

test("A1, A2: bật, tắt, gọi lại nhiều lần", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  const id = await newPost(call, token);
  const get = async () => (await call("GET", `/api/votes?parentId=${id}`, undefined, token)).data;
  assert.deepEqual(await get(), OFF);
  for (const [method, state] of [["DELETE", OFF], ["PUT", ON], ["PUT", ON], ["DELETE", OFF], ["DELETE", OFF]] as const) {
    const reply = await call(method, `/api/votes/${id}`, undefined, token);
    assert.deepEqual([reply.status, reply.data, await get()], [200, state, state]);
  }
}));

test("A3, A4: đếm theo từng người và từng góp ý", () => withApp(async ({ call, signUp }) => {
  const an = await signUp("an");
  const binh = await signUp("binh");
  const [one, two] = [await newPost(call, an.token), await newPost(call, an.token)];
  assert.deepEqual((await call("PUT", `/api/votes/${one}`, undefined, an.token)).data, ON);
  assert.deepEqual((await call("GET", `/api/votes?parentId=${one}`, undefined, binh.token)).data, { count: 1, mine: false });
  assert.deepEqual((await call("PUT", `/api/votes/${one}`, undefined, binh.token)).data, { count: 2, mine: true });
  assert.deepEqual((await call("DELETE", `/api/votes/${one}`, undefined, an.token)).data, { count: 1, mine: false });
  assert.deepEqual((await call("GET", `/api/votes?parentId=${two}`, undefined, an.token)).data, OFF);
}));

test("A5: góp ý không có hoặc đã xóa, parentId sai", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  const id = await newPost(call, token);
  assert.equal((await call("PUT", `/api/votes/${id}`, undefined, token)).status, 200);
  assert.equal((await call("DELETE", `/api/posts/${id}`, undefined, token)).status, 204);
  for (const parent of [id, 999]) {
    assert.equal((await call("GET", `/api/votes?parentId=${parent}`, undefined, token)).status, 404);
    assert.equal((await call("PUT", `/api/votes/${parent}`, undefined, token)).status, 404);
    assert.equal((await call("DELETE", `/api/votes/${parent}`, undefined, token)).status, 404);
  }
  for (const query of ["", "?parentId=abc"]) assert.equal((await call("GET", `/api/votes${query}`, undefined, token)).status, 400);
}));
