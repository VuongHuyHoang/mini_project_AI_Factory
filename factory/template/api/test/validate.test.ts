import assert from "node:assert/strict";
import test from "node:test";
import { HttpError } from "../src/feature.ts";
import { optionalChoice, optionalDate, optionalInteger, readFilter, requireValue } from "../src/validate.ts";

const bad = (run: () => unknown) => assert.throws(run, (error) => error instanceof HttpError && error.status === 400);

test("số nguyên", () => {
  assert.equal(optionalInteger({ a: -5 }, "a", null), -5);
  assert.equal(optionalInteger({ a: null }, "a", 3), null);
  assert.equal(optionalInteger({}, "a", 3), 3);
  assert.equal(optionalInteger({ a: 0 }, "a", null, 0), 0);
  assert.equal(optionalInteger({ a: null }, "a", 1, 0), null);
  bad(() => optionalInteger({ a: -1 }, "a", null, 0));
  for (const a of ["5", 1.5, true, 2 ** 53, []]) bad(() => optionalInteger({ a }, "a", null));
});

test("ngày", () => {
  assert.equal(optionalDate({ a: "2028-02-29" }, "a", null), "2028-02-29");
  assert.equal(optionalDate({ a: null }, "a", "2026-01-01"), null);
  assert.equal(optionalDate({}, "a", "2026-01-01"), "2026-01-01");
  for (const a of ["2026-02-30", "2026-2-3", "30/12/2026", "2026-13-01", "", 20260101]) bad(() => optionalDate({ a }, "a", null));
});

test("lựa chọn", () => {
  assert.equal(optionalChoice({ a: "cao" }, "a", ["thap", "cao"], null), "cao");
  assert.equal(optionalChoice({ a: null }, "a", ["thap"], "thap"), null);
  assert.equal(optionalChoice({}, "a", ["thap"], "thap"), "thap");
  for (const a of ["Cao", "", 1, ["cao"]]) bad(() => optionalChoice({ a }, "a", ["thap", "cao"], null));
});

test("giá trị bắt buộc", () => {
  assert.equal(requireValue(0, "a"), 0);
  bad(() => requireValue(null, "a"));
});

test("bộ lọc trên đường dẫn", () => {
  const read = (query: string) => readFilter(new URLSearchParams(query), "a", ["true", "false"]);
  assert.equal(read(""), undefined);
  assert.equal(read("a=true"), "true");
  for (const query of ["a=", "a=1", "a=true&a=false", "a=true&a=true"]) bad(() => read(query));
});
