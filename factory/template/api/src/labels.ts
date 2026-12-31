// Tên hiển thị của từng trường, dùng trong thông báo lỗi. Factory sinh file này từ đặc tả.
export const LABELS: Record<string, Record<string, string>> = {
  auth: { email: "Email", name: "Họ tên" },
  notes: { title: "Tiêu đề", body: "Nội dung" },
};
