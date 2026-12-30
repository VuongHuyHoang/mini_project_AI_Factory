import assert from "node:assert/strict";
import test from "node:test";
import { cleanTitle } from "./title.mjs";

test("làm gọn tiêu đề", () => {
  assert.equal(cleanTitle("  Họp   nhóm "), "Họp nhóm");
  assert.equal(cleanTitle("Báo\tcáo\n tuần"), "Báo cáo tuần");
  assert.equal(cleanTitle("Kế hoạch"), "Kế hoạch");
  assert.equal(cleanTitle("   "), "");
});
