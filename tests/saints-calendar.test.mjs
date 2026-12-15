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


import { readFile } from "node:fs/promises";
import { getSaintProfile, isAllowedSaintSource, isAllowedSaintImage } from "../js/features/saints/profile.mjs";

test("curated saint profiles resolve only through exact Synaxarium record keys", async () => {
  const data = JSON.parse(await readFile(new URL("../data/saints/profiles/index.json", import.meta.url), "utf8"));
  assert.equal(data.profiles.length, 11);
  for (const profile of data.profiles) {
    assert.ok(profile.recordKey);
    assert.ok(profile.sections.length >= 4);
    assert.ok(profile.sections.every(section => section.blocks.length > 0));
    assert.ok(profile.sources.length >= 2);
    assert.ok(getSaintProfile(data, profile.recordKey));
  }
  assert.equal(getSaintProfile(data, "unknown-record"), null);
});

test("saint source links allow only HTTPS links from approved Orthodox source domains", () => {
  assert.match(isAllowedSaintSource("https://st-takla.org/Saints/example.html"), /^https:/);
  assert.match(isAllowedSaintSource("https://copticchurch.net/synaxarium"), /^https:/);
  assert.match(isAllowedSaintSource("https://commons.wikimedia.org/wiki/File:StMarkcoptic.jpg"), /^https:/);
  assert.equal(isAllowedSaintSource("http://st-takla.org/example"), "");
  assert.equal(isAllowedSaintSource("https://example.com/"), "");
});


test("saint images allow only verified Wikimedia and St-Takla image paths", () => {
  assert.match(isAllowedSaintImage("https://upload.wikimedia.org/wikipedia/commons/example.jpg"), /^https:/);
  assert.match(isAllowedSaintImage("./data/saints/images/st-takla/pope-milius.jpg"), /^\.\//);
  assert.match(isAllowedSaintImage("https://st-takla.org/Gallery/var/albums/Clergy/Popes/example.jpg"), /^https:/);
  assert.equal(isAllowedSaintImage("http://upload.wikimedia.org/example.jpg"), "");
  assert.equal(isAllowedSaintImage("https://st-takla.org/Gallery/not-an-album/example.jpg"), "");
  assert.equal(isAllowedSaintImage("https://example.com/image.jpg"), "");
});

test("all 690 homepage daily-saint records resolve to a Synaxarium entry by exact record key", async () => {
  const calendar = JSON.parse(await readFile(new URL("../data/saints/calendar/index.json", import.meta.url), "utf8"));
  let total = 0;
  let nonSaintEntryTypes = 0;
  for (let monthIndex = 1; monthIndex <= 13; monthIndex += 1) {
    const month = String(monthIndex).padStart(2, "0");
    const synaxarium = JSON.parse(await readFile(new URL(`../data/synaxarium/${month}.json`, import.meta.url), "utf8"));
    for (const day of synaxarium.days) {
      const records = getSaintsForCopticDate(calendar, { monthIndex, day: day.day });
      for (const record of records) {
        const entry = day.entries.find(item => item.recordKey === record.recordKey);
        assert.ok(entry, `Missing Synaxarium entry for ${record.recordKey}`);
        if (entry.type !== "saint") nonSaintEntryTypes += 1;
        total += 1;
      }
    }
  }
  assert.equal(total, 690);
  assert.ok(nonSaintEntryTypes > 0, "the test should cover saint commemorations stored as feast/event entries");
});

test("formerly unkeyed saint entries now map to their exact calendar records", async () => {
  const firstMonth = JSON.parse(await readFile(new URL("../data/synaxarium/01.json", import.meta.url), "utf8"));
  const ninthMonth = JSON.parse(await readFile(new URL("../data/synaxarium/09.json", import.meta.url), "utf8"));
  const rebecca = firstMonth.days.find(day => day.day === 7).entries.find(entry => entry.id === "01-07-04");
  const colluthus = ninthMonth.days.find(day => day.day === 25).entries.find(entry => entry.id === "09-25-01");
  assert.equal(rebecca.recordKey, "1-7-4-7-tout-the-martyrdom-of-sts-agathon-peter-john-amun-and-a");
  assert.equal(colluthus.recordKey, "9-25-1-25-bashans-the-martyrdom-of-st-colluthus-of-antinoe-known-as-");
});
