// Kiểu dữ liệu của một chức năng, và phần tự nạp các file trong src/features/.
import { readdirSync } from "node:fs";
import type { DatabaseSync } from "node:sqlite";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

export type Role = "admin" | "member";
export type User = { id: number; email: string; name: string; role: Role };

export type Context = {
  db: DatabaseSync;
  user: User;
  params: Record<string, string>;
  query: URLSearchParams;
  body: Record<string, unknown>;
};
export type Reply = { status: number; data?: unknown };

export type Route = {
  method: "GET" | "POST" | "PUT" | "DELETE";
  /** Phần sau /api/<tên file>, ví dụ "/" hoặc "/:id". */
  path: string;
  /** Vai trò được gọi. Bỏ trống thì mọi người đã đăng nhập đều gọi được. */
  roles?: Role[];
  handler: (context: Context) => Reply;
};

export type Feature = {
  /** Câu lệnh tạo bảng, dùng CREATE TABLE IF NOT EXISTS vì chạy mỗi lần mở app. */
  schema: string;
  routes: Route[];
};

/** Lỗi có chủ đích, thông báo được trả về cho người dùng. */
export class HttpError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

/** Dữ liệu của một trường không hợp lệ. app.ts thay {field} bằng tên hiển thị của trường. */
export class FieldError extends HttpError {
  field: string;
  template: string;
  constructor(field: string, template: string) {
    super(400, template.replaceAll("{field}", field));
    this.field = field;
    this.template = template;
  }
}

const FOLDER = join(import.meta.dirname, "features");

/** Nạp mọi file trong src/features/. Tên file là tên chức năng. */
export async function loadFeatures(): Promise<Record<string, Feature>> {
  const features: Record<string, Feature> = {};
  for (const file of readdirSync(FOLDER).sort()) {
    if (!file.endsWith(".ts")) continue;
    const module = await import(pathToFileURL(join(FOLDER, file)).href);
    features[file.slice(0, -3)] = module.default;
  }
  return features;
}
