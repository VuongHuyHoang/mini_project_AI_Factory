// Mở app: PORT, DATA_DIR và WEB_DIR lấy từ biến môi trường.
import { join } from "node:path";
import { createApp } from "./app.ts";

const port = Number(process.env.PORT || 3100);
const server = await createApp({
  dataDir: process.env.DATA_DIR || join(import.meta.dirname, "..", "data"),
  webDir: process.env.WEB_DIR || join(import.meta.dirname, "..", "..", "client", "dist"),
});

server.on("error", (error: NodeJS.ErrnoException) => {
  console.error(error.code === "EADDRINUSE" ? `Cổng ${port} đang được chương trình khác dùng` : error.message);
  process.exit(1);
});
// Chỉ nghe trên máy này, máy khác trong mạng không vào được.
server.listen(port, "127.0.0.1", () => console.log(`App đang chạy: http://127.0.0.1:${port}`));
