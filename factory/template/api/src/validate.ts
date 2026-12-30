// Đọc dữ liệu người dùng gửi lên. Sai thì ném HttpError để trả 400 hoặc 404.
import { HttpError } from "./feature.ts";

/** Chuỗi bắt buộc, đã bỏ khoảng trắng hai đầu. */
export function requireText(body: Record<string, unknown>, field: string, max: number): string {
  const raw = body[field];
  const value = optionalText({ [field]: typeof raw === "string" ? raw.trim() : raw }, field, max, "");
  if (!value) throw new HttpError(400, `Thiếu ${field}`);
  return value;
}

/** Chuỗi không bắt buộc, trả fallback khi không được gửi. */
export function optionalText(body: Record<string, unknown>, field: string, max: number, fallback: string): string {
  const value = body[field];
  if (value === undefined) return fallback;
  if (typeof value !== "string") throw new HttpError(400, `${field} phải là chữ`);
  if (value.length > max) throw new HttpError(400, `${field} dài tối đa ${max} ký tự`);
  return value;
}

/** true hoặc false, trả fallback khi không được gửi. */
export function optionalBoolean(body: Record<string, unknown>, field: string, fallback: boolean): boolean {
  const value = body[field];
  if (value === undefined) return fallback;
  if (typeof value !== "boolean") throw new HttpError(400, `${field} phải là true hoặc false`);
  return value;
}

/** Tham số :id trên đường dẫn. Id không hợp lệ được coi như không tồn tại. */
export function readId(params: Record<string, string>): number {
  const id = /^[1-9]\d{0,14}$/.test(params.id ?? "") ? Number(params.id) : 0;
  if (!id) throw new HttpError(404, "Không tìm thấy");
  return id;
}
