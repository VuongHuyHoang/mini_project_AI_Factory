// Nạp mọi file *.test.ts trong một tiến trình, vì `node --test` không chạy được cùng --permission.
// Chạy riêng một file: node test/all.ts notes.test.ts
import { readdirSync } from "node:fs";

const only = process.argv[2];

for (const file of readdirSync(import.meta.dirname).sort()) {
  if (only ? file === only : file.endsWith(".test.ts")) await import(new URL(file, import.meta.url).href);
}
