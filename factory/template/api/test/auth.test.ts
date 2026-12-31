import assert from "node:assert/strict";
import { join } from "node:path";
import { DatabaseSync } from "node:sqlite";
import test from "node:test";
import { createApp } from "../src/app.ts";
import { withApp } from "./inprocess.ts";

const AN = { email: "an@example.com", name: "An", password: "mat-khau-mau" };

test("đăng ký rồi đăng nhập", () => withApp(async ({ call }) => {
  const created = await call("POST", "/api/auth/register", { ...AN, email: " An@Example.com " });
  assert.equal(created.status, 201);
  assert.deepEqual(created.data.user, { id: created.data.user.id, email: AN.email, name: "An", role: "member" });
  const me = await call("GET", "/api/auth/me", undefined, created.data.token);
  assert.deepEqual([me.status, me.data], [200, { user: created.data.user }]);
  const login = await call("POST", "/api/auth/login", { email: "AN@example.com", password: AN.password });
  assert.equal(login.status, 200);
  assert.deepEqual(login.data.user, created.data.user);
  assert.notEqual(login.data.token, created.data.token);
}));

test("không tự đăng ký thành admin được", () => withApp(async ({ call }) => {
  const { data } = await call("POST", "/api/auth/register", { ...AN, role: "admin" });
  assert.equal(data.user.role, "member");
}));

test("dữ liệu đăng ký sai", () => withApp(async ({ call }) => {
  for (const change of [{ email: "an" }, { email: "" }, { email: 5 }, { name: "  " }, { password: "1234567" }, { password: null }]) {
    assert.equal((await call("POST", "/api/auth/register", { ...AN, ...change })).status, 400, JSON.stringify(change));
  }
  await call("POST", "/api/auth/register", AN);
  assert.equal((await call("POST", "/api/auth/register", { ...AN, email: "AN@example.com" })).status, 409);
}));

test("đăng nhập sai có cùng một thông báo", () => withApp(async ({ call }) => {
  await call("POST", "/api/auth/register", AN);
  const wrongPassword = await call("POST", "/api/auth/login", { ...AN, password: "sai-mat-khau" });
  const wrongEmail = await call("POST", "/api/auth/login", { ...AN, email: "khong-co@example.com" });
  assert.equal(wrongPassword.status, 401);
  assert.deepEqual([wrongEmail.status, wrongEmail.data], [401, wrongPassword.data]);
}));

test("đăng xuất làm mất hiệu lực token", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  const other = (await call("POST", "/api/auth/login", AN)).data.token;
  assert.equal((await call("POST", "/api/auth/logout", undefined, token)).status, 204);
  assert.equal((await call("GET", "/api/auth/me", undefined, token)).status, 401);
  assert.equal((await call("GET", "/api/auth/me", undefined, other)).status, 200);
}));

test("thiếu token hoặc token sai", () => withApp(async ({ call }) => {
  for (const token of [undefined, "sai", "a".repeat(64)]) {
    assert.equal((await call("GET", "/api/auth/me", undefined, token)).status, 401);
    assert.equal((await call("GET", "/api/bat-ky", undefined, token)).status, 401);
  }
}));

test("token quá 7 ngày bị từ chối", () => withApp(async ({ call, signUp, dataDir }) => {
  const { token } = await signUp("an");
  const db = new DatabaseSync(join(dataDir, "app.db"));
  const { expires } = db.prepare("SELECT expires_at AS expires FROM sessions").get() as { expires: number };
  const days = (expires - Date.now()) / 86_400_000;
  assert.ok(days > 6.9 && days <= 7);
  db.prepare("UPDATE sessions SET expires_at = ?").run(Date.now() - 1);
  db.close();
  assert.equal((await call("GET", "/api/auth/me", undefined, token)).status, 401);
}));

test("database không lưu mật khẩu và token dạng gốc", () => withApp(async ({ signUp, dataDir }) => {
  const { token } = await signUp("an");
  const db = new DatabaseSync(join(dataDir, "app.db"));
  const dump = JSON.stringify([db.prepare("SELECT * FROM users").all(), db.prepare("SELECT * FROM sessions").all()]);
  db.close();
  assert.ok(!dump.includes(token) && !dump.includes("mat-khau-mau"));
}));

test("mở lại database không tạo dữ liệu mẫu hai lần", () => withApp(async ({ call, signInAdmin, dataDir }) => {
  const again = await createApp({ dataDir });
  again.emit("close");
  const { user } = await signInAdmin();
  assert.equal(user.role, "admin");
  assert.equal((await call("POST", "/api/auth/login", { email: "member@example.com", password: "mat-khau-mau" })).status, 200);
  const db = new DatabaseSync(join(dataDir, "app.db"));
  assert.equal(db.prepare("SELECT count(*) AS n FROM users").get()?.n, 2);
  db.close();
}));
