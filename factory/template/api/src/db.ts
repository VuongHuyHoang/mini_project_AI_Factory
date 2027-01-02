// Mở database, tạo bảng và dữ liệu mẫu. Chỉ file này được mở SQLite.
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { constants, DatabaseSync } from "node:sqlite";
import { hashPassword } from "./password.ts";
import type { Feature } from "./feature.ts";

const SCHEMA = `
  CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    password TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'member'))
  );
  CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at INTEGER NOT NULL
  );
`;

// Tài khoản mẫu để chạy thử, không phải dữ liệu thật.
const SAMPLE_PASSWORD = "mat-khau-mau";
const SAMPLE_USERS = [
  { email: "admin@example.com", name: "Quản trị", role: "admin" },
  { email: "member@example.com", name: "Nhân viên", role: "member" },
];

export function openDatabase(dataDir: string, features: Record<string, Feature>): DatabaseSync {
  mkdirSync(dataDir, { recursive: true });
  const db = new DatabaseSync(join(dataDir, "app.db"));
  db.exec("PRAGMA foreign_keys = ON; PRAGMA journal_mode = WAL; PRAGMA busy_timeout = 3000;");
  if (process.env.CI === "1") db.exec("PRAGMA synchronous = NORMAL;");
  db.exec(SCHEMA);
  // Từ đây SQL của các chức năng không mở hay tạo được file database khác (ATTACH, VACUUM INTO).
  db.setAuthorizer((action) => (action === constants.SQLITE_ATTACH ? constants.SQLITE_DENY : constants.SQLITE_OK));
  for (const feature of Object.values(features)) db.exec(feature.schema);

  if (db.prepare("SELECT count(*) AS n FROM users").get()?.n === 0) {
    const insert = db.prepare("INSERT INTO users (email, name, password, role) VALUES (?, ?, ?, ?)");
    for (const user of SAMPLE_USERS) insert.run(user.email, user.name, hashPassword(SAMPLE_PASSWORD), user.role);
  }
  return db;
}
