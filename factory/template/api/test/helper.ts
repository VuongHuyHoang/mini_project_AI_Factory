import { mkdirSync, mkdtempSync, rmSync } from "node:fs";
import http from "node:http";
import type { AddressInfo } from "node:net";
import { join } from "node:path";
import { createApp, type AppOptions } from "../src/app.ts";

const ROOT = join(import.meta.dirname, "..", ".test-data");

export type Result = { status: number; data: any; headers: http.IncomingHttpHeaders; text: string };
export type Call = (method: string, path: string, body?: unknown, token?: string) => Promise<Result>;
export type Session = { token: string; user: { id: number; email: string; name: string; role: string } };
export type TestApp = {
  call: Call;
  dataDir: string;
  /** Đăng ký một người dùng mới, vai trò member. */
  signUp: (name: string) => Promise<Session>;
  /** Đăng nhập tài khoản admin mẫu. */
  signInAdmin: () => Promise<Session>;
};

/** Mở app với database trống, chạy test, rồi đóng và xóa dữ liệu. */
export async function withApp(run: (app: TestApp) => Promise<void>, options: Omit<AppOptions, "dataDir"> = {}) {
  mkdirSync(ROOT, { recursive: true });
  const dataDir = mkdtempSync(join(ROOT, "db-"));
  const server = await createApp({ ...options, dataDir });
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  const { port } = server.address() as AddressInfo;

  // Dùng http.request thay cho fetch để gửi được đường dẫn nguyên văn, kể cả "/../".
  const call: Call = (method, path, body, token) =>
    new Promise((resolve, reject) => {
      const headers: Record<string, string> = { "content-type": "application/json" };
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
      request.end(body === undefined ? undefined : typeof body === "string" ? body : JSON.stringify(body));
    });

  const session = async (path: string, body: unknown) => (await call("POST", path, body)).data as Session;
  try {
    await run({
      call,
      dataDir,
      signUp: (name) => session("/api/auth/register", { email: `${name}@example.com`, name, password: "mat-khau-mau" }),
      signInAdmin: () => session("/api/auth/login", { email: "admin@example.com", password: "mat-khau-mau" }),
    });
  } finally {
    server.closeAllConnections();
    await new Promise((resolve) => server.close(resolve));
    rmSync(dataDir, { recursive: true, force: true });
  }
}
