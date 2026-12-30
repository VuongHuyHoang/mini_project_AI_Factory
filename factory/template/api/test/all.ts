// Nạp mọi file *.test.ts trong một tiến trình, vì `node --test` không chạy được cùng --permission.
import { readdirSync } from "node:fs";

for (const file of readdirSync(import.meta.dirname).sort()) {
  if (file.endsWith(".test.ts")) await import(new URL(file, import.meta.url).href);
}
