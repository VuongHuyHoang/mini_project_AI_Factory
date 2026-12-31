// Đổi giữa chữ người dùng gõ hoặc đọc và giá trị gửi lên API.

/** Chữ trong ô nhập thành giá trị gửi lên API: ô trống là null. */
export function readOptional(text: string): string | null {
  return text.trim() || null;
}

/** Ô số nguyên: nhận 1250000, 1.250.000, 1,250,000 và 1 250 000. Chữ khác thì gửi nguyên để API báo lỗi. */
export function readInteger(text: string): number | string | null {
  const value = text.trim();
  if (/^-?\d+$/.test(value)) return Number(value);
  if (/^-?[1-9]\d{0,2}([., ])\d{3}(\1\d{3})*$/.test(value)) return Number(value.replace(/[., ]/g, ""));
  return readOptional(text);
}

/** Ô ngày: nhận 31/12/2026, 31-12-2026 và 2026-12-31. Chữ khác thì gửi nguyên để API báo lỗi. */
export function readDate(text: string): string | null {
  const match = /^\s*(\d{1,2})[/-](\d{1,2})[/-](\d{4})\s*$/.exec(text);
  return match ? `${match[3]}-${match[2]!.padStart(2, "0")}-${match[1]!.padStart(2, "0")}` : readOptional(text);
}

/** Ngày từ API thành 31/12/2026, cho cả ô nhập và danh sách. Không có ngày thì là chuỗi rỗng. */
export function showDate(date: string | null): string {
  return date ? date.split("-").reverse().join("/") : "";
}

/** Số để đọc, ví dụ 1.250.000. Trong ô nhập thì dùng String(value). Không có số thì là chuỗi rỗng. */
export function showInteger(value: number | null): string {
  return value === null ? "" : String(value).replace(/\B(?=(\d{3})+$)/g, ".");
}

/** Thời điểm từ API, ví dụ createdAt, thành "5 phút trước", hoặc "31/12/2026 09:05" khi đã quá một ngày. */
export function showTime(iso: string, now = Date.now()): string {
  const time = new Date(iso);
  const minutes = Math.floor((now - time.getTime()) / 60_000);
  if (Number.isNaN(minutes)) return "";
  if (minutes >= -5 && minutes < 1) return "Vừa xong"; // đồng hồ máy chủ và điện thoại có thể lệch vài phút
  if (minutes >= 1 && minutes < 60) return `${minutes} phút trước`;
  if (minutes >= 60 && minutes < 1440) return `${Math.floor(minutes / 60)} giờ trước`;
  const two = (value: number) => String(value).padStart(2, "0");
  return `${two(time.getDate())}/${two(time.getMonth() + 1)}/${time.getFullYear()} ${two(time.getHours())}:${two(time.getMinutes())}`;
}

/** Chữ thường không dấu, để tìm "hop nhom" vẫn ra "Họp nhóm". */
export function plainText(text: string): string {
  return text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/gi, "d").toLowerCase();
}
