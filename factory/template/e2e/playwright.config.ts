import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { defineConfig } from "@playwright/test";

const root = join(import.meta.dirname, "..");
const dataDir = join(import.meta.dirname, ".data");
mkdirSync(dataDir, { recursive: true }); // --permission chỉ cho ghi vào thư mục đã có lúc khởi động
const port = Number(process.env.E2E_PORT || 3200);
const expectTimeout = Number(process.env.E2E_EXPECT_TIMEOUT || 7_000);
const workers = Number(process.env.E2E_WORKERS || 3);

export default defineConfig({
  testDir: ".",
  timeout: 30_000,
  expect: { timeout: expectTimeout },
  workers,
  fullyParallel: true,
  forbidOnly: true,
  reporter: "list",
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    channel: "msedge", // dùng Edge có sẵn, không tải trình duyệt
    viewport: { width: 1280, height: 800 },
    screenshot: "only-on-failure",
  },
  webServer: {
    // Server chỉ đọc được app này và chỉ ghi được vào database test.
    command: `node --permission "--allow-fs-read=${root}" "--allow-fs-write=${dataDir}" start.ts`,
    url: `http://127.0.0.1:${port}`,
    env: { PORT: String(port) },
    reuseExistingServer: false,
    timeout: 20_000,
  },
});
