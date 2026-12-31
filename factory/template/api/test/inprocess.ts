// Mở app ngay trong tiến trình test. Chỉ dành cho test của bộ khung, khi cần cấu hình riêng hoặc xem database.
import { rmSync } from "node:fs";
import type { AddressInfo } from "node:net";
import { createApp, type AppOptions } from "../src/app.ts";
import { connect, newDataDir, type TestApp } from "./helper.ts";

export async function withApp(
  run: (app: TestApp & { dataDir: string }) => Promise<void>,
  options: Omit<AppOptions, "dataDir"> = {},
) {
  const dataDir = newDataDir();
  const server = await createApp({ ...options, dataDir });
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  try {
    await run({ ...connect((server.address() as AddressInfo).port), dataDir });
  } finally {
    server.closeAllConnections();
    await new Promise((resolve) => server.close(resolve));
    rmSync(dataDir, { recursive: true, force: true });
  }
}
