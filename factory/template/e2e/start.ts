// Mở app với database trống cho mỗi lần test.
import { rmSync } from "node:fs";
import { join } from "node:path";

const dataDir = join(import.meta.dirname, ".data");
rmSync(dataDir, { recursive: true, force: true });
process.env.DATA_DIR = dataDir;
await import("../api/src/main.ts");
