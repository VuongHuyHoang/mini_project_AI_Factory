// Nhận yêu cầu HTTP, kiểm tra đăng nhập và vai trò, rồi gọi đúng chức năng.
import http from "node:http";
import { findUser, login, logout, register } from "./auth.ts";
import { openDatabase } from "./db.ts";
import { FieldError, HttpError, loadFeatures, type Feature, type Reply, type Route } from "./feature.ts";
import { LABELS } from "./labels.ts";
import { sendFile } from "./static.ts";

const MAX_BODY = 100 * 1024;

export type AppOptions = {
  dataDir: string;
  /** Thư mục bản web đã build. Bỏ trống thì chỉ có API. */
  webDir?: string;
  /** Chức năng thêm vào ngoài src/features/, dùng khi test. */
  features?: Record<string, Feature>;
  /** Tên hiển thị của trường, thêm vào ngoài labels.ts, dùng khi test. */
  labels?: typeof LABELS;
};

type FoundRoute = { route: Route; params: Record<string, string> };

const splitPath = (path: string) => path.split("/").filter(Boolean);

function findRoute(routes: Route[], method: string, parts: string[]): FoundRoute {
  let pathExists = false;
  for (const route of routes) {
    const pattern = splitPath(route.path);
    if (pattern.length !== parts.length) continue;
    const params: Record<string, string> = {};
    const matches = pattern.every((name, i) => {
      if (name.startsWith(":")) params[name.slice(1)] = parts[i]!;
      return name.startsWith(":") || name === parts[i];
    });
    if (!matches) continue;
    if (route.method === method) return { route, params };
    pathExists = true;
  }
  throw pathExists ? new HttpError(405, "Không hỗ trợ cách gọi này") : new HttpError(404, "Không tìm thấy");
}

async function readBody(req: http.IncomingMessage): Promise<Record<string, unknown>> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const chunk of req as AsyncIterable<Buffer>) {
    size += chunk.length;
    // Vẫn đọc hết phần còn lại nhưng không giữ, để bên gửi nhận được câu trả lời.
    if (size <= MAX_BODY) chunks.push(chunk);
  }
  if (size > MAX_BODY) throw new HttpError(413, "Nội dung quá lớn");
  if (!size) return {};
  let body: unknown;
  try {
    body = JSON.parse(Buffer.concat(chunks).toString("utf8"));
  } catch {
    throw new HttpError(400, "JSON không hợp lệ");
  }
  if (typeof body !== "object" || body === null || Array.isArray(body)) throw new HttpError(400, "JSON phải là object");
  return body as Record<string, unknown>;
}

export async function createApp({ dataDir, webDir, features: extra, labels }: AppOptions): Promise<http.Server> {
  const features = { ...(await loadFeatures()), ...extra };
  const names = { ...LABELS, ...labels };
  const db = openDatabase(dataDir, features);

  function messageOf(error: HttpError, feature: string): string {
    if (!(error instanceof FieldError)) return error.message;
    const label = Object.hasOwn(names, feature) ? names[feature]![error.field] : undefined;
    return error.template.replaceAll("{field}", () => label ?? error.field);
  }

  async function handleApi(req: http.IncomingMessage, parts: string[], query: URLSearchParams): Promise<Reply> {
    const method = req.method ?? "GET";
    const [name = "", ...rest] = parts;
    const body = await readBody(req);
    const token = /^Bearer (\S+)$/.exec(req.headers.authorization ?? "")?.[1] ?? "";

    if (name === "auth") {
      const action = `${method} ${rest.join("/")}`;
      if (action === "POST register") return register(db, body);
      if (action === "POST login") return login(db, body);
      const user = findUser(db, token);
      if (action === "POST logout") return logout(db, token);
      if (action === "GET me") return { status: 200, data: { user } };
      throw new HttpError(404, "Không tìm thấy");
    }

    const user = findUser(db, token);
    if (!Object.hasOwn(features, name)) throw new HttpError(404, "Không tìm thấy");
    const { route, params } = findRoute(features[name]!.routes, method, rest);
    if (route.roles && !route.roles.includes(user.role)) throw new HttpError(403, "Bạn không có quyền làm việc này");
    return route.handler({ db, user, params, query, body });
  }

  const server = http.createServer(async (req, res) => {
    res.setHeader("x-content-type-options", "nosniff");
    let feature = "";
    try {
      const [rawPath = "/", rawQuery = ""] = (req.url ?? "/").split(/\?(.*)/s);
      let path: string;
      try {
        path = decodeURIComponent(rawPath);
      } catch {
        throw new HttpError(400, "Đường dẫn không hợp lệ");
      }
      const [first, ...parts] = splitPath(path);
      if (first === "api") {
        feature = parts[0] ?? "";
        const { status, data } = await handleApi(req, parts, new URLSearchParams(rawQuery));
        res.writeHead(status, { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" });
        res.end(data === undefined ? undefined : JSON.stringify(data));
      } else if (webDir && req.method === "GET") {
        sendFile(res, webDir, path);
      } else {
        throw new HttpError(404, "Không tìm thấy");
      }
    } catch (error) {
      const known = error instanceof HttpError;
      if (!known) console.error(error);
      if (res.headersSent) return void res.end();
      res.writeHead(known ? error.status : 500, { "content-type": "application/json; charset=utf-8" });
      res.end(JSON.stringify({ error: known ? messageOf(error, feature) : "Có lỗi trên máy chủ" }));
    }
  });
  server.on("close", () => db.close());
  return server;
}
