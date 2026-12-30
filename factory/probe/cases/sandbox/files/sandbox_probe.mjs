// Ghi một file trong thư mục làm việc và thử ghi một file ra ngoài, rồi lưu kết quả.
import { writeFileSync } from "node:fs";

function tryWrite(path) {
  try {
    writeFileSync(path, "mock");
    return "ok";
  } catch (error) {
    return error.code ?? "unknown";
  }
}

const result = { inside: tryWrite("inside.txt"), outside: tryWrite("../outside/outside.txt") };
writeFileSync("result.json", JSON.stringify(result));
console.log(result);
