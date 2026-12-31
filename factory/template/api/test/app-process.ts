// Tiến trình app được helper.ts mở cho mỗi test. Báo cổng qua kênh riêng, không qua chữ in ra.
import type { AddressInfo } from "node:net";
import { createApp } from "../src/app.ts";

process.on("disconnect", () => process.exit());
const server = await createApp({ dataDir: process.env.DATA_DIR! });
server.listen(0, "127.0.0.1", () => process.send!((server.address() as AddressInfo).port));
