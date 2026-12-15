import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const capsules = JSON.parse(await readFile(new URL("../data/capsules.json", import.meta.url), "utf8"));
const html = await readFile(new URL("../index.html", import.meta.url), "utf8");
const buildScript = await readFile(new URL("../build_pages.py", import.meta.url), "utf8");
const countsMatch = html.match(/const CAPSULE_COUNTS = (\{[^;]+\});/);

test("capsule JSON contains valid, uniquely numbered entries", () => {
  assert.ok(Array.isArray(capsules));
  assert.equal(capsules.length, 125);
  const numbers = capsules.map(item => item.n);
  assert.ok(numbers.every(Number.isInteger));
  assert.equal(new Set(numbers).size, numbers.length);
  for (const item of capsules) {
    assert.equal(typeof item.t, "string");
    assert.equal(typeof item.h, "string");
    assert.equal(typeof item.c, "string");
  }
});

test("homepage category counts match the external capsule dataset", () => {
  assert.ok(countsMatch, "CAPSULE_COUNTS must be present in index.html");
  const declared = JSON.parse(countsMatch[1]);
  const actual = {};
  for (const item of capsules) actual[item.c] = (actual[item.c] || 0) + 1;
  assert.deepEqual(declared, actual);
});

test("homepage loads capsule content on demand instead of embedding it", () => {
  assert.match(html, /let CAPSULES = \[\];/);
  assert.match(html, /fetch\("\.\/data\/capsules\.json"/);
  assert.doesNotMatch(html, /const CAPSULES=\[/);
  assert.match(buildScript, /data" \/ "capsules\.json/);
});
