// Mở app ở tiến trình riêng cho mỗi test, để chữ do code của chức năng in ra không lẫn vào kết quả test.
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdirSync, mkdtempSync, rmSync } from "node:fs";
import http from "node:http";
import { join } from "node:path";

const API = join(import.meta.dirname, "..");
const ROOT = join(API, ".test-data");

export type Result = { status: number; data: any; headers: http.IncomingHttpHeaders; text: string };
export type Call = (method: string, path: string, body?: unknown, token?: string) => Promise<Result>;
export type Session = { token: string; user: { id: number; email: string; name: string; role: string } };
export type TestApp = {
  /** Gọi API. Trả về mã trạng thái và dữ liệu JSON. */
  call: Call;
  /** Đăng ký một người dùng mới, vai trò member. */
  signUp: (name: string) => Promise<Session>;
  /** Đăng nhập tài khoản admin mẫu. */
  signInAdmin: () => Promise<Session>;
};

export function newDataDir(): string {
  mkdirSync(ROOT, { recursive: true });
  return mkdtempSync(join(ROOT, "db-"));
}

export function connect(port: number): TestApp {
  // Dùng http.request thay cho fetch để gửi được đường dẫn nguyên văn, kể cả "/../".
  const call: Call = (method, path, body, token) =>
    new Promise((resolve, reject) => {
      const headers: Record<string, string> = { "content-type": "application/json" };
      const payload = body === undefined ? undefined : typeof body === "string" ? body : JSON.stringify(body);
      if (payload !== undefined) headers["content-length"] = String(Buffer.byteLength(payload)); // Node không tự thêm cho GET và DELETE
      if (token) headers.authorization = `Bearer ${token}`;
      const request = http.request({ host: "127.0.0.1", port, method, path, headers, agent: false }, (response) => {
        let text = "";
        response.setEncoding("utf8");
        response.on("data", (chunk) => (text += chunk));
        response.on("end", () => {
          const json = response.headers["content-type"]?.startsWith("application/json");
          const data = json && text ? JSON.parse(text) : undefined;
          resolve({ status: response.statusCode ?? 0, data, headers: response.headers, text });
        });
      });
      request.on("error", reject);
      request.end(payload);
    });

  const session = async (path: string, body: unknown) => (await call("POST", path, body)).data as Session;
  return {
    call,
    signUp: (name) => session("/api/auth/register", { email: `${name}@example.com`, name, password: "mat-khau-mau" }),
    signInAdmin: () => session("/api/auth/login", { email: "admin@example.com", password: "mat-khau-mau" }),
  };
}

/** Mở app với database trống, chạy test, rồi đóng và xóa dữ liệu. */
export async function withApp(run: (app: TestApp) => Promise<void>) {
  const dataDir = newDataDir();
  const child = spawn(
    process.execPath,
    ["--permission", `--allow-fs-read=${API}`, `--allow-fs-write=${dataDir}`, join(import.meta.dirname, "app-process.ts")],
    { env: { DATA_DIR: dataDir, SystemRoot: process.env.SystemRoot }, stdio: ["ignore", "ignore", "pipe", "ipc"] },
  );
  // Mỗi dòng có tiền tố, nên không bị nhầm với kết quả test.
  child.stderr!.setEncoding("utf8").on("data", (text: string) => console.error(text.trimEnd().replace(/^/gm, "[app] ")));
  const closed = once(child, "close");
  try {
    const port = await Promise.race([
      once(child, "message").then(([message]) => message as number),
      closed.then(() => { throw new Error("App không mở được, xem các dòng [app]"); }),
    ]);
    await run(connect(port));
  } finally {
    child.kill();
    await closed;
    rmSync(dataDir, { recursive: true, force: true, maxRetries: 5 });
  }
}
