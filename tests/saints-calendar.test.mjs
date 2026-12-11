import test from "node:test";
import assert from "node:assert/strict";
import { getCopticDate, getSaintsForCopticDate, getSaintByKey } from "../js/features/saints/calendar.mjs";

test("Coptic date uses Cairo timezone and the site's calendar arithmetic", () => {
  assert.deepEqual(
    getCopticDate(new Date("2026-12-11T12:00:00Z")),
    { day: 2, monthIndex: 4, month: "كيهك", monthEnglish: "Kiahk", year: 1743 }
  );
  const newYear = getCopticDate(new Date("2026-09-11T12:00:00Z"));
  assert.equal(newYear.day, 1);
  assert.equal(newYear.monthIndex, 1);
});

test("returns every saint for a Coptic date and excludes review/non-saint entries", () => {
  const calendar = { records: [
    { recordKey: "a", classification: "saint", displayInDailySaints: true, copticDate: { monthIndex: 4, day: 1 } },
    { recordKey: "b", classification: "saint", displayInDailySaints: true, copticDate: { monthIndex: 4, day: 1 } },
    { recordKey: "c", classification: "review", displayInDailySaints: false, copticDate: { monthIndex: 4, day: 1 } },
    { recordKey: "d", classification: "other", displayInDailySaints: false, copticDate: { monthIndex: 4, day: 1 } },
    { recordKey: "e", classification: "saint", displayInDailySaints: true, copticDate: { monthIndex: 4, day: 2 } }
  ] };
  assert.deepEqual(getSaintsForCopticDate(calendar, { monthIndex: 4, day: 1 }).map(x => x.recordKey), ["a", "b"]);
  assert.equal(getSaintByKey(calendar, "b").recordKey, "b");
});
