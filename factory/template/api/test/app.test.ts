import assert from "node:assert/strict";
import { readdirSync } from "node:fs";
import { join } from "node:path";
import test from "node:test";
import type { Feature } from "../src/feature.ts";
import { optionalText, requireText } from "../src/validate.ts";
import { withApp } from "./inprocess.ts";

const WEB = join(import.meta.dirname, "web-mau");
const MAU: Feature = {
  schema: "",
  routes: [
    { method: "POST", path: "/", handler: ({ body }) => ({ status: 201, data: body }) },
    { method: "GET", path: "/:id", handler: ({ params }) => ({ status: 200, data: params }) },
  ],
};

test("đường dẫn và cách gọi không có", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  assert.equal((await call("GET", "/api/khong-co", undefined, token)).status, 404);
  assert.equal((await call("GET", "/api/mau/1/them", undefined, token)).status, 404);
  assert.equal((await call("PUT", "/api/mau", {}, token)).status, 405);
  assert.equal((await call("GET", "/api/mau/%E0%A4%A", undefined, token)).status, 400);
}, { features: { mau: MAU } }));

test("nội dung gửi lên bị hỏng hoặc quá lớn", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  for (const body of ["{hỏng", "[]", "5", "null"]) {
    assert.equal((await call("POST", "/api/mau", body, token)).status, 400, body);
  }
  const big = await call("POST", "/api/mau", { a: "x".repeat(101 * 1024) }, token);
  assert.equal(big.status, 413);
  assert.equal(typeof big.data.error, "string");
}, { features: { mau: MAU } }));

test("phục vụ bản web", () => withApp(async ({ call }) => {
  const home = await call("GET", "/");
  assert.equal(home.status, 200);
  assert.match(home.headers["content-type"] ?? "", /^text\/html/);
  assert.match(home.text, /trang mẫu/);
  assert.equal(home.headers["x-content-type-options"], "nosniff");
  assert.equal((await call("GET", "/man-hinh/5")).text, home.text); // màn hình của app, không phải file
  const script = await call("GET", "/a.js?v=1");
  assert.match(script.headers["content-type"] ?? "", /javascript/);
  assert.equal((await call("GET", "/khong-co.js")).status, 404);
}, { webDir: WEB }));

test("không đọc được file ngoài thư mục web", () => withApp(async ({ call }) => {
  for (const path of ["/../helper.ts", "/%2e%2e/helper.ts", "/..%2fhelper.ts", "/..%5chelper.ts", "/a/../../helper.ts", "/%00"]) {
    const reply = await call("GET", path);
    assert.ok(!reply.text.includes("withApp"), path);
    assert.ok([400, 404].includes(reply.status), `${path}: ${reply.status}`);
  }
}, { webDir: WEB }));

test("route có roles chỉ cho đúng vai trò, lỗi lạ không lộ chi tiết", () => withApp(async ({ call, signUp, signInAdmin }) => {
  const member = await signUp("an");
  const admin = await signInAdmin();
  assert.equal((await call("GET", "/api/mau", undefined, member.token)).status, 403);
  assert.deepEqual((await call("GET", "/api/mau", undefined, admin.token)).data, { ok: true });
  const broken = await call("GET", "/api/mau/loi", undefined, member.token);
  assert.equal(broken.status, 500);
  assert.ok(!broken.text.includes("bí mật"));
}, {
  features: {
    mau: {
      schema: "",
      routes: [
        { method: "GET", path: "/", roles: ["admin"], handler: () => ({ status: 200, data: { ok: true } }) },
        { method: "GET", path: "/loi", handler: () => { throw new Error("bí mật"); } },
      ],
    },
  },
}));

test("câu SQL không mở được file database khác", () => withApp(async ({ call, signUp, dataDir }) => {
  const { token } = await signUp("an");
  for (const kind of ["attach", "vacuum"]) {
    assert.equal((await call("GET", `/api/mau/${kind}`, undefined, token)).status, 500, kind);
  }
  assert.deepEqual(readdirSync(dataDir).filter((name) => name.startsWith("khac")), []);
}, {
  features: {
    mau: {
      schema: "",
      routes: ["attach", "vacuum"].map((kind) => ({
        method: "GET",
        path: `/${kind}`,
        handler: ({ db }) => {
          const { file } = db.prepare("SELECT file FROM pragma_database_list").get() as { file: string };
          const other = file.replace("app.db", `khac-${kind}.db`);
          db.exec(kind === "attach" ? `ATTACH '${other}' AS khac; CREATE TABLE khac.a (b)` : `VACUUM INTO '${other}'`);
          return { status: 200 };
        },
      })),
    },
  },
}));

test("thông báo lỗi dùng tên hiển thị của trường", () => withApp(async ({ call, signUp }) => {
  const { token } = await signUp("an");
  const error = async (body: unknown) => (await call("POST", "/api/nhan", body, token)).data.error;
  assert.equal(await error({}), "Thiếu Mức ưu tiên");
  assert.equal(await error({ level: 5 }), "Mức ưu tiên phải là chữ");
  assert.equal(await error({ level: "a", other: 5 }), "other phải là chữ"); // chưa có nhãn thì dùng tên trường
}, {
  features: { nhan: { schema: "", routes: [{ method: "POST", path: "/", handler: ({ body }) => {
    requireText(body, "level", 10);
    optionalText(body, "other", 10, "");
    return { status: 201 };
  } }] } },
  labels: { nhan: { level: "Mức ưu tiên" } },
}));
