// Đọc dữ liệu người dùng gửi lên. Sai thì ném HttpError để trả 400 hoặc 404.
import { FieldError, HttpError } from "./feature.ts";

/** Chuỗi bắt buộc, đã bỏ khoảng trắng hai đầu. */
export function requireText(body: Record<string, unknown>, field: string, max: number): string {
  const raw = body[field];
  const value = optionalText({ [field]: typeof raw === "string" ? raw.trim() : raw }, field, max, "");
  if (!value) throw new FieldError(field, "Thiếu {field}");
  return value;
}

/** Chuỗi không bắt buộc, trả fallback khi không được gửi. */
export function optionalText(body: Record<string, unknown>, field: string, max: number, fallback: string): string {
  const value = body[field];
  if (value === undefined) return fallback;
  if (typeof value !== "string") throw new FieldError(field, "{field} phải là chữ");
  if (value.length > max) throw new FieldError(field, `{field} dài tối đa ${max} ký tự`);
  return value;
}

/** true hoặc false, trả fallback khi không được gửi. */
export function optionalBoolean(body: Record<string, unknown>, field: string, fallback: boolean): boolean {
  const value = body[field];
  if (value === undefined) return fallback;
  if (typeof value !== "boolean") throw new FieldError(field, "{field} phải là true hoặc false");
  return value;
}

/** Tham số :id trên đường dẫn. Id không hợp lệ được coi như không tồn tại. */
export function readId(params: Record<string, string>): number {
  const id = /^[1-9]\d{0,14}$/.test(params.id ?? "") ? Number(params.id) : 0;
  if (!id) throw new HttpError(404, "Không tìm thấy");
  return id;
}

/** Số nguyên, không nhỏ hơn min nếu có. Không gửi thì trả fallback, gửi null thì là để trống. */
export function optionalInteger(body: Record<string, unknown>, field: string, fallback: number | null, min?: number): number | null {
  const value = body[field];
  if (value === undefined) return fallback;
  if (value === null) return null;
  if (!Number.isSafeInteger(value)) throw new FieldError(field, "{field} phải là số nguyên");
  if (min !== undefined && (value as number) < min) throw new FieldError(field, `{field} phải từ ${min} trở lên`);
  return value as number;
}

/** Ngày dạng YYYY-MM-DD, phải có thật trong lịch. Không gửi thì trả fallback, gửi null thì là để trống. */
export function optionalDate(body: Record<string, unknown>, field: string, fallback: string | null): string | null {
  const value = body[field];
  if (value === undefined) return fallback;
  if (value === null) return null;
  const date = typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value) ? new Date(`${value}T00:00:00Z`) : null;
  if (!date || Number.isNaN(date.getTime()) || date.toISOString().slice(0, 10) !== value) {
    throw new FieldError(field, "{field} phải là ngày có thật, ví dụ 30/12/2026");
  }
  return value as string;
}

/** Một trong các giá trị cho sẵn. Không gửi thì trả fallback, gửi null thì là để trống. */
export function optionalChoice(
  body: Record<string, unknown>, field: string, choices: readonly string[], fallback: string | null,
): string | null {
  const value = body[field];
  if (value === undefined) return fallback;
  if (value === null) return null;
  if (typeof value !== "string" || !choices.includes(value)) throw new FieldError(field, `{field} phải là một trong: ${choices.join(", ")}`);
  return value;
}

/** Dùng cho trường bắt buộc không phải chữ: để trống thì trả 400. */
export function requireValue<T>(value: T | null, field: string): T {
  if (value === null) throw new FieldError(field, "Thiếu {field}");
  return value;
}

/** Bộ lọc ?field=value. Không có thì trả undefined, giá trị lạ hoặc gửi nhiều lần thì trả 400. */
export function readFilter(query: URLSearchParams, field: string, choices: readonly string[]): string | undefined {
  const values = query.getAll(field);
  if (!values.length) return undefined;
  if (values.length > 1 || !choices.includes(values[0]!)) throw new FieldError(field, `{field} phải là một trong: ${choices.join(", ")}`);
  return values[0];
}
