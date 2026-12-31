import assert from "node:assert/strict";
import test from "node:test";
import type { Feature } from "../src/feature.ts";
import { checkParent, ownerName, requireParent } from "../src/parent.ts";
import { RELATIONS } from "../src/relations.ts";
import { withApp } from "./inprocess.ts";

// Tên bảng con đứng trước bảng cha theo bảng chữ cái, nên được tạo trước.
const CHA: Feature = {
  schema: `CREATE TABLE IF NOT EXISTS z_cha (id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER NOT NULL REFERENCES users(id));`,
  routes: [
    { method: "POST", path: "/", handler: ({ db, user }) => ({ status: 201, data: { id: Number(db.prepare("INSERT INTO z_cha (owner_id) VALUES (?)").run(user.id).lastInsertRowid) } }) },
    { method: "DELETE", path: "/:id", handler: ({ db, params }) => (db.prepare("DELETE FROM z_cha WHERE id = ?").run(params.id!), { status: 204 }) },
  ],
};
const CON: Feature = {
  schema: `CREATE TABLE IF NOT EXISTS a_con (id INTEGER PRIMARY KEY AUTOINCREMENT, parent_id INTEGER NOT NULL REFERENCES z_cha(id) ON DELETE CASCADE);`,
  routes: [
    { method: "GET", path: "/dem", handler: ({ db }) => ({ status: 200, data: db.prepare("SELECT count(*) AS n FROM a_con").get()!.n }) },
    { method: "GET", path: "/", handler: (context) => ({ status: 200, data: requireParent(context, "a-con", "query") }) },
    {
      method: "POST", path: "/", handler: (context) => {
        const id = requireParent(context, "a-con", "body");
        context.db.prepare("INSERT INTO a_con (parent_id) VALUES (?)").run(id);
        return { status: 201, data: { id, owner: ownerName(context.db, context.user.id) } };
      },
    },
    { method: "PUT", path: "/:parentId", handler: (context) => ({ status: 200, data: requireParent(context, "a-con", "params") }) },
    { method: "GET", path: "/:id", handler: (context) => (checkParent(context, "a-con", Number(context.params.id)), { status: 200 }) },
  ],
};
const OPTIONS = { features: { "z-cha": CHA, "a-con": CON }, labels: { "a-con": { parentId: "Góp ý" } } };

for (const [visibility, adminManages, other, admin] of [
  ["shared", false, 200, 200], ["private", false, 404, 404], ["private", true, 404, 200],
] as const) {
  test(`quyền theo mục cha: ${visibility}, admin ${adminManages}`, () => {
    RELATIONS["a-con"] = { parent: "z-cha", kind: "child", visibility, adminManages };
    return withApp(async ({ call, signUp, signInAdmin }) => {
      const an = await signUp("an");
      const { id } = (await call("POST", "/api/z-cha", {}, an.token)).data;
      for (const [token, expected] of [[an.token, 200], [(await signUp("binh")).token, other], [(await signInAdmin()).token, admin]] as const) {
        const statuses = [
          (await call("GET", `/api/a-con?parentId=${id}`, undefined, token)).status,
          (await call("PUT", `/api/a-con/${id}`, {}, token)).status,
          (await call("GET", `/api/a-con/${id}`, undefined, token)).status,
          (await call("POST", "/api/a-con", { parentId: id }, token)).status,
        ];
        assert.deepEqual(statuses, [expected, expected, expected, expected === 200 ? 201 : 404]);
      }
    }, OPTIONS);
  });
}

test("parentId sai, mục cha không có, xóa mục cha", () => {
  RELATIONS["a-con"] = { parent: "z-cha", kind: "child", visibility: "shared", adminManages: false };
  return withApp(async ({ call, signUp }) => {
    const { token, user } = await signUp("an");
    const { id } = (await call("POST", "/api/z-cha", {}, token)).data;
    for (const parentId of [undefined, null, "1", 1.5, 0, -1, true, [1]]) {
      const reply = await call("POST", "/api/a-con", { parentId }, token);
      assert.equal(reply.status, 400, JSON.stringify(parentId));
      assert.match(reply.data.error, /Góp ý/);
    }
    for (const query of ["", "?parentId=", "?parentId=abc", "?parentId=1&parentId=1", "?parentId=1.0", "?parentId=0"]) {
      assert.equal((await call("GET", `/api/a-con${query}`, undefined, token)).status, 400, query);
    }
    assert.equal((await call("PUT", "/api/a-con/abc", {}, token)).status, 404);
    assert.equal((await call("GET", "/api/a-con?parentId=99", undefined, token)).status, 404);
    assert.equal((await call("POST", "/api/a-con", { parentId: 99 }, token)).status, 404);
    assert.deepEqual((await call("POST", "/api/a-con", { parentId: id }, token)).data, { id, owner: user.name });
    assert.equal((await call("GET", "/api/a-con/dem", undefined, token)).data, 1);
    assert.equal((await call("DELETE", `/api/z-cha/${id}`, undefined, token)).status, 204);
    assert.equal((await call("GET", "/api/a-con/dem", undefined, token)).data, 0);
  }, OPTIONS);
});
