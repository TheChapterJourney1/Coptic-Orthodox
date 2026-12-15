import test from "node:test";
import assert from "node:assert/strict";
import { getCopticDate, getSaintsForCopticDate, getSaintByKey, getSaintImage } from "../js/features/saints/calendar.mjs";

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
  const calendar = JSON.parse(await readFile(new URL("../data/saints/calendar/index.json", import.meta.url), "utf8"));
  assert.equal(data.profiles.length, 100);
  for (const profile of data.profiles) {
    assert.ok(profile.recordKey);
    assert.ok(profile.sections.length >= 4);
    assert.ok(profile.sections.every(section => section.blocks.length > 0));
    assert.ok(profile.sources.length >= 2);
    assert.ok(getSaintProfile(data, profile.recordKey));
    assert.ok(calendar.records.some(record => record.recordKey === profile.recordKey && record.classification === "saint" && record.displayInDailySaints === true), `profile must map to a displayed saint record: ${profile.recordKey}`);
  }
  assert.equal(getSaintProfile(data, "unknown-record"), null);
  assert.ok(getSaintProfile(data, "3-29-1-29-hator-the-martyrdom-of-st-peter-the-seal-of-the-martyrs-"));
  assert.ok(getSaintProfile(data, "3-29-2-29-hator-the-martyrdom-of-st-clement-pope-of-rome"));
  assert.ok(getSaintProfile(data, "3-29-3-29-hator-ar-3"));
  assert.ok(getSaintProfile(data, "4-2-1-2-kiahk-the-departure-of-the-saint-abba-hor-the-monk"));
  const hermina = getSaintProfile(data, "4-2-2-2-kiahk-ar-2");
  assert.ok(hermina.scriptureReferences.some(item => item.reference === "مرقس 10:29-30"));
  assert.ok(getSaintProfile(data, "4-3-2-3-kiahk-ar-2"));
  assert.ok(getSaintProfile(data, "4-4-1-4-kiahk-the-martyrdom-of-st-andrew-the-apostle-the-brother"));
  assert.ok(getSaintProfile(data, "4-5-2-5-kiahk-the-martyrdom-of-st-victor-boctor"));
  assert.ok(getSaintProfile(data, "4-8-2-8-kiahk-the-martyrdom-of-the-saints-barbara-and-juliana"));
  assert.ok(getSaintProfile(data, "4-8-3-8-kiahk-the-departure-of-st-samuel-the-abbot-of-el-qualamo"));
  assert.ok(getSaintProfile(data, "3-25-1-25-hator-the-martyrdom-of-st-mercurius-known-as-the-saint-w"));
  assert.ok(getSaintProfile(data, "8-23-1-23-baramouda-the-martyrdom-of-st-george-prince-of-the-martyrs"));
  assert.ok(getSaintProfile(data, "11-7-1-7-epep-the-departure-of-st-shenouda-shenoute-the-archiman"));
  assert.ok(getSaintProfile(data, "9-6-2-6-bashans-the-departure-of-st-macarius-of-alexandria"));
  assert.ok(getSaintProfile(data, "1-2-1-2-tout-the-martyrdom-of-st-john-the-baptist"));
  assert.ok(getSaintProfile(data, "6-2-1-2-amshir-the-departure-of-the-great-saint-anba-paul-the-fir"));
  assert.ok(getSaintProfile(data, "2-20-1-20-baba-the-departure-of-the-great-st-john-colobos-the-sho"));
  assert.ok(getSaintProfile(data, "9-13-1-13-bashans-ar-1"));
  assert.ok(getSaintProfile(data, "11-23-2-23-epep-the-martyrdom-of-st-marina-of-antioch"));
  assert.ok(getSaintProfile(data, "1-14-1-14-tout-the-departure-of-st-agathon-the-stylite"));
  assert.ok(getSaintProfile(data, "2-23-1-23-baba-the-departure-of-st-yousab-52nd-pope-of-alexandria"));
  assert.ok(getSaintProfile(data, "4-6-1-6-kiahk-the-departure-of-pope-abraam-abraham-the-62nd-patr"));
  assert.ok(getSaintProfile(data, "2-7-1-7-baba-the-departure-of-st-paul-of-tamouh"));
  assert.ok(getSaintProfile(data, "5-6-6-6-toba-the-departure-of-st-basil-the-great-bishop-of-caes"));
  assert.ok(getSaintProfile(data, "1-24-2-24-tout-ar-2"));
  assert.ok(getSaintProfile(data, "5-23-2-23-toba-the-departure-of-pope-cyril-iv-kyrillos-110th-pope"));
  assert.ok(getSaintProfile(data, "3-26-2-26-hator-the-commemoration-of-st-gregory-bishop-of-nyssa"));
  assert.ok(getSaintProfile(data, "3-21-1-21-hator-the-departure-of-saint-gregory-the-wonder-worker"));
  assert.ok(getSaintProfile(data, "2-22-1-22-baba-the-martyrdom-of-saint-luke-the-evangelist"));
  assert.ok(getSaintProfile(data, "9-26-1-26-bashans-the-martyrdom-of-st-thomas-the-apostle"));
  assert.ok(getSaintProfile(data, "5-1-1-1-toba-the-martyrdom-of-st-stephen-the-archdeacon"));
  assert.ok(getSaintProfile(data, "2-29-1-29-baba-the-martyrdom-of-st-demetrius-of-thessalonica"));
  assert.ok(getSaintProfile(data, "5-23-1-23-toba-the-martyrdom-of-st-timothy-the-apostle"));
  assert.ok(getSaintProfile(data, "7-27-2-27-baramhat-the-departure-of-st-macarius-the-great"));
  assert.ok(getSaintProfile(data, "1-20-2-20-tout-the-departure-of-pope-athanasius-the-second-the-tw"));
  assert.ok(getSaintProfile(data, "12-1-2-1-mesra-the-departure-of-st-kyrillos-v-cyril-112th-pope-of"));
  assert.ok(getSaintProfile(data, "2-12-3-12-baba-the-departure-of-abba-demetrius-i-12th-pope-of-ale"));
  assert.ok(getSaintProfile(data, "5-17-2-17-toba-the-departure-of-anba-yusab-bishop-of-girga-known-"));
  assert.ok(getSaintProfile(data, "4-1-4-1-kiahk-ar-4"));
  assert.ok(getSaintProfile(data, "5-16-2-16-toba-the-departure-of-st-john-iv-48th-pope-of-alexandri"));
  assert.ok(getSaintProfile(data, "1-4-2-4-tout-the-departure-of-st-macarius-69th-pope-of-alexandr"));
  assert.ok(getSaintProfile(data, "3-15-1-15-hator-the-martyrdom-of-saint-mari-mina-the-wonder-worker"));
  assert.ok(getSaintProfile(data, "3-2-1-2-hator-the-departure-of-st-peter-the-third-27th-pope-of-a"));
  assert.ok(getSaintProfile(data, "5-8-3-8-toba-departure-of-pope-benjamin-i"));
  assert.ok(getSaintProfile(data, "2-3-2-3-baba-the-martyrdom-of-st-john-the-soldier"));
  assert.ok(getSaintProfile(data, "7-14-3-14-baramhat-the-departure-of-anba-kyrellos-cyril-the-seventy-f"));
  assert.ok(getSaintProfile(data, "4-1-3-1-kiahk-ar-3"));
  assert.ok(getSaintProfile(data, "10-25-2-25-paona-the-departure-of-st-peter-the-fourth-34th-pope-of-"));
  assert.ok(getSaintProfile(data, "5-25-1-25-toba-the-departure-of-st-peter-the-worshipper"));
  assert.ok(getSaintProfile(data, "1-7-1-7-tout-the-departure-of-st-dioscorus-25th-pope-of-alexand"));
  assert.ok(getSaintProfile(data, "5-6-4-6-toba-ar-4"));
  assert.ok(getSaintProfile(data, "3-16-3-16-hator-ar-3"));
  assert.ok(getSaintProfile(data, "3-13-4-13-hator-the-departure-of-st-timothy-bishop-of-ansena-antin"));
  assert.ok(getSaintProfile(data, "4-23-2-23-kiahk-the-departure-of-st-timothy-the-anchorite"));
  assert.ok(getSaintProfile(data, "5-17-1-17-toba-the-departure-of-st-maximus-and-st-domatius-domadi"));
  assert.ok(getSaintProfile(data, "5-13-3-13-toba-the-departure-of-st-theophilus-the-monk"));
  assert.ok(getSaintProfile(data, "9-4-2-4-bashans-ar-2"));
  assert.ok(getSaintProfile(data, "5-11-3-11-toba-ar-3"));
  assert.ok(getSaintProfile(data, "1-8-2-8-tout-the-martyrdom-of-zacharias-the-prophet"));
  assert.ok(getSaintProfile(data, "6-15-3-15-amshir-the-departure-of-st-zechariah-the-prophet"));
  assert.ok(getSaintProfile(data, "6-15-1-15-amshir-the-departure-of-st-paphnoute-paphnotius"));
  assert.ok(getSaintProfile(data, "6-16-1-16-amshir-departure-of-st-elizabeth"));
  assert.ok(getSaintProfile(data, "6-17-1-17-amshir-the-martyrdom-of-st-mina-menas-the-monk"));
  assert.ok(getSaintProfile(data, "6-14-1-14-amshir-the-departure-of-st-severus-patriarch-of-antioch"));
  assert.ok(getSaintProfile(data, "6-14-2-14-amshir-the-departure-of-st-james-yacobus-50th-pope-of-ale"));
  assert.ok(getSaintProfile(data, "6-21-3-21-amshir-the-martyrdom-of-st-onesimus-the-disciple-of-st-pa"));
  assert.ok(getSaintProfile(data, "6-21-4-21-amshir-the-departure-of-st-gabriel-57th-pope-of-alexandri"));
  assert.ok(getSaintProfile(data, "6-21-2-21-amshir-the-departure-of-st-zacharias-bishop-of-sakha"));
  assert.ok(getSaintProfile(data, "6-22-1-22-amshir-the-departure-of-st-maruta-maruthas-the-bishop"));
  assert.ok(getSaintProfile(data, "6-23-1-23-amshir-the-martyrdom-of-st-eusebius-son-of-basilides-the-"));
  assert.ok(getSaintProfile(data, "6-24-1-24-amshir-the-departure-of-st-agapetus-agapius-the-bishop"));
  assert.ok(getSaintProfile(data, "6-24-2-24-amshir-the-martyrdom-of-st-timothy-and-st-matthias"));
  assert.ok(getSaintProfile(data, "6-25-1-25-amshir-the-martyrdom-of-sts-archippus-philemon-and-lycia-"));
  assert.ok(getSaintProfile(data, "6-25-2-25-amshir-the-martyrdom-of-st-quona-kona-and-st-mina"));
  assert.ok(getSaintProfile(data, "6-26-1-26-amshir-the-departure-of-st-hosea-the-prophet"));
  assert.ok(getSaintProfile(data, "6-26-2-26-amshir-the-martyrdom-of-st-zadok-and-the-128-who-were-wit"));
  assert.ok(getSaintProfile(data, "6-27-1-27-amshir-the-departure-of-st-eustathius-patriarch-of-antioc"));
  assert.ok(getSaintProfile(data, "6-28-1-28-amshir-the-martyrdom-of-st-theodore-the-roman"));
  assert.ok(getSaintProfile(data, "6-29-1-29-amshir-the-martyrdom-of-st-polycarp-bishop-of-smyrna"));
  assert.ok(getSaintProfile(data, "6-10-1-10-amshir-the-martyrdom-of-st-james-the-apostle-son-of-alpha"));
  assert.ok(getSaintProfile(data, "3-18-1-18-hator-the-martyrdom-of-saint-philip-the-apostle"));
  assert.ok(getSaintProfile(data, "7-17-3-17-baramhat-the-departure-of-st-basilius-bishop-of-jerusalem"));
  assert.ok(getSaintProfile(data, "6-20-2-20-amshir-the-commemoration-of-sts-basil-theodore-and-timoth"));
  assert.ok(getSaintProfile(data, "3-17-1-17-hator-the-departure-of-saint-john-chrysostom"));
  assert.ok(getSaintProfile(data, "6-13-2-13-amshir-the-departure-of-st-timothy-iii-32nd-pope-of-alexa"));
});

test("saint source links allow only HTTPS links from approved Orthodox source domains", () => {
  assert.match(isAllowedSaintSource("https://st-takla.org/Saints/example.html"), /^https:/);
  assert.match(isAllowedSaintSource("https://copticchurch.net/synaxarium"), /^https:/);
  assert.match(isAllowedSaintSource("https://copticplace.org/Saints_web/example.html"), /^https:/);
  assert.match(isAllowedSaintSource("https://www.avabishoy.com/katamaras/synaxarium/241"), /^https:/);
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

test("images without documented reuse permission stay out of the public saint views", async () => {
  const manifest = JSON.parse(await readFile(new URL("../data/saints/images/manifest.json", import.meta.url), "utf8"));
  const publicDomain = manifest.images.filter(image => image.permissionStatus === "public-domain-verified");
  const permissionNeeded = manifest.images.filter(image => image.permissionStatus === "permission-needed");
  assert.equal(publicDomain.length, 9);
  assert.equal(permissionNeeded.length, 99);
  for (const image of permissionNeeded) {
    assert.equal(getSaintImage(manifest, image.recordKey), null, image.recordKey);
  }
});
