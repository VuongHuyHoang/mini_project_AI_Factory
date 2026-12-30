import assert from "node:assert/strict";
import test from "node:test";
import { getPage } from "./page.mjs";

test("chia trang", () => {
  const items = [1, 2, 3, 4, 5];
  assert.deepEqual(getPage(items, 1, 2), [1, 2]);
  assert.deepEqual(getPage(items, 2, 2), [3, 4]);
  assert.deepEqual(getPage(items, 3, 2), [5]);
  assert.deepEqual(getPage(items, 4, 2), []);
});
