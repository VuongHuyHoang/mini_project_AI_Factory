// Bảng của mọi chức năng phải theo quy ước, vì phần kiểm tra quyền của mục con đọc bảng của mục cha.
import assert from "node:assert/strict";
import { rmSync } from "node:fs";
import test from "node:test";
import { openDatabase } from "../src/db.ts";
import { loadFeatures } from "../src/feature.ts";
import { RELATIONS } from "../src/relations.ts";
import { newDataDir } from "./helper.ts";

test("bảng có đúng tên, cột và khóa ngoại", async () => {
  const features = await loadFeatures();
  const relations = { ...RELATIONS };
  const dataDir = newDataDir();
  const db = openDatabase(dataDir, features);
  try {
    for (const name of Object.keys(features)) {
      const table = name.replaceAll("-", "_");
      const relation = relations[name];
      const columns = db.prepare(`PRAGMA table_info("${table}")`).all().map((c) => c.name);
      const needed = [...(relation?.kind === "toggle" ? [] : ["id"]), "owner_id", ...(relation ? ["parent_id"] : [])];
      for (const column of needed) assert.ok(columns.includes(column), `Bảng ${table} phải có cột ${column}, đang có: ${columns.join(", ") || "không có bảng này"}`);
      if (!relation) continue;
      const parent = relation.parent.replaceAll("-", "_");
      const key = db.prepare(`PRAGMA foreign_key_list("${table}")`).all().find((k) => k.from === "parent_id");
      assert.ok(key?.table === parent && key.on_delete === "CASCADE", `Bảng ${table}: parent_id phải là REFERENCES ${parent}(id) ON DELETE CASCADE`);
      if (relation.kind === "toggle") {
        const pairs = db.prepare(`PRAGMA index_list("${table}")`).all().filter((i) => i.unique === 1 && i.partial === 0)
          .map((i) => db.prepare(`PRAGMA index_info("${i.name}")`).all().map((c) => c.name).sort().join());
        assert.ok(pairs.includes("owner_id,parent_id"), `Bảng ${table} phải có UNIQUE (parent_id, owner_id), để mỗi người chỉ được tính một lần`);
      }
    }
  } finally {
    db.close();
    rmSync(dataDir, { recursive: true, force: true });
  }
});
