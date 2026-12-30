// Phục vụ bản web đã build.
import { readFileSync, statSync } from "node:fs";
import type http from "node:http";
import { extname, resolve, sep } from "node:path";
import { HttpError } from "./feature.ts";

const TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".ico": "image/x-icon",
  ".png": "image/png",
  ".svg": "image/svg+xml",
  ".ttf": "font/ttf",
  ".woff2": "font/woff2",
};

const isFile = (path: string) => statSync(path, { throwIfNoEntry: false })?.isFile() ?? false;

export function sendFile(res: http.ServerResponse, webDir: string, path: string) {
  const root = resolve(webDir);
  let file = resolve(root, `.${path}`);
  if (path.includes("\0") || path.includes("\\") || !(file + sep).startsWith(root + sep)) {
    throw new HttpError(404, "Không tìm thấy");
  }
  // Đường dẫn không có đuôi file là một màn hình của app, để index.html tự xử lý.
  if (!isFile(file) && !extname(file)) file = resolve(root, "index.html");
  if (!isFile(file)) throw new HttpError(404, "Không tìm thấy");
  res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
  res.end(readFileSync(file));
}
