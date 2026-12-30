// Gọi API. Mọi màn hình dùng request(), không gọi fetch trực tiếp.
import { Platform } from "react-native";

// Web và API cùng địa chỉ. Android gọi về máy tính qua `adb reverse tcp:3100 tcp:3100`.
const BASE = process.env.EXPO_PUBLIC_API_URL ?? (Platform.OS === "web" ? "" : "http://localhost:3100");
const TIMEOUT_MS = 15_000;

/** status bằng 0 khi không kết nối được. */
export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

let token: string | null = null;
let onExpired = (_expired: string) => {};

export function setToken(value: string | null) {
  token = value;
}

/** Hàm được gọi, kèm token cũ, khi API báo phiên đăng nhập không còn hiệu lực. */
export function setOnExpired(callback: (expired: string) => void) {
  onExpired = callback;
}

export async function request<T>(method: "GET" | "POST" | "PUT" | "DELETE", path: string, body?: unknown): Promise<T> {
  const sentToken = token;
  const abort = new AbortController();
  const timer = setTimeout(() => abort.abort(), TIMEOUT_MS);
  let status: number;
  let text: string;
  try {
    const response = await fetch(BASE + path, {
      method,
      signal: abort.signal,
      headers: { "content-type": "application/json", ...(sentToken ? { authorization: `Bearer ${sentToken}` } : {}) },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    status = response.status;
    text = await response.text();
  } catch {
    throw new ApiError(0, "Không kết nối được máy chủ. Hãy kiểm tra mạng rồi thử lại.");
  } finally {
    clearTimeout(timer);
  }

  let data: unknown;
  try {
    data = text ? JSON.parse(text) : undefined;
  } catch {
    throw new ApiError(status, "Máy chủ trả lời không đúng định dạng");
  }
  if (status >= 200 && status < 300) return data as T;
  if (status === 401 && sentToken && sentToken === token) onExpired(sentToken);
  throw new ApiError(status, (data as { error?: string } | undefined)?.error ?? "Có lỗi xảy ra");
}
