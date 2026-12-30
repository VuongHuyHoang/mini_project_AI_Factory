// Đăng ký, đăng nhập, đăng xuất và tìm người dùng theo token.
import { createHash, randomBytes } from "node:crypto";
import type { DatabaseSync } from "node:sqlite";
import { HttpError, type Reply, type User } from "./feature.ts";
import { checkPassword, hashPassword } from "./password.ts";
import { requireText } from "./validate.ts";

const SESSION_MS = 7 * 24 * 60 * 60 * 1000;
const UNKNOWN_USER = hashPassword("không có người dùng này");

const hashToken = (token: string) => createHash("sha256").update(token).digest("hex");

function startSession(db: DatabaseSync, user: User): { token: string; user: User } {
  const token = randomBytes(32).toString("hex");
  db.prepare("DELETE FROM sessions WHERE expires_at <= ?").run(Date.now());
  db.prepare("INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)")
    .run(hashToken(token), user.id, Date.now() + SESSION_MS);
  return { token, user };
}

function readPassword(body: Record<string, unknown>): string {
  if (typeof body.password !== "string") throw new HttpError(400, "Thiếu mật khẩu");
  return body.password;
}

export function register(db: DatabaseSync, body: Record<string, unknown>): Reply {
  const email = requireText(body, "email", 200).toLowerCase();
  const name = requireText(body, "name", 100);
  const password = readPassword(body);
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) throw new HttpError(400, "Email không hợp lệ");
  if (password.length < 8) throw new HttpError(400, "Mật khẩu cần ít nhất 8 ký tự");
  if (db.prepare("SELECT 1 FROM users WHERE email = ?").get(email)) throw new HttpError(409, "Email đã được dùng");
  const { lastInsertRowid } = db.prepare("INSERT INTO users (email, name, password, role) VALUES (?, ?, ?, 'member')")
    .run(email, name, hashPassword(password));
  return { status: 201, data: startSession(db, { id: Number(lastInsertRowid), email, name, role: "member" }) };
}

export function login(db: DatabaseSync, body: Record<string, unknown>): Reply {
  const email = requireText(body, "email", 200).toLowerCase();
  const password = readPassword(body);
  const row = db.prepare("SELECT id, email, name, role, password FROM users WHERE email = ?").get(email) as
    (User & { password: string }) | undefined;
  // Vẫn tính hash khi không có email này, để thời gian trả lời không tiết lộ email nào đã đăng ký.
  if (!checkPassword(password, row?.password ?? UNKNOWN_USER) || !row) {
    throw new HttpError(401, "Email hoặc mật khẩu không đúng");
  }
  return { status: 200, data: startSession(db, { id: row.id, email: row.email, name: row.name, role: row.role }) };
}

export function logout(db: DatabaseSync, token: string): Reply {
  db.prepare("DELETE FROM sessions WHERE token_hash = ?").run(hashToken(token));
  return { status: 204 };
}

export function findUser(db: DatabaseSync, token: string): User {
  const user = db.prepare(`
    SELECT users.id, email, name, role FROM sessions JOIN users ON users.id = user_id
    WHERE token_hash = ? AND expires_at > ?`).get(hashToken(token), Date.now());
  if (!user) throw new HttpError(401, "Phiên đăng nhập đã hết hạn, hãy đăng nhập lại");
  return { ...user } as User;
}
