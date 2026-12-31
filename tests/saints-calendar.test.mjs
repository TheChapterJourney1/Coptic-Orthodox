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
  const calendar = JSON.parse(await readFile(new URL("../data/saints/calendar/index.json", import.meta.url), "utf8"));
  assert.equal(data.profiles.length, 183);
  for (const profile of data.profiles) {
    assert.ok(profile.recordKey);
    assert.ok(profile.sections.length >= 4);
    assert.ok(profile.sections.every(section => section.blocks.length > 0));
    assert.ok(profile.sources.length >= 2);
    for (const recordKey of [profile.recordKey, ...(profile.additionalRecordKeys || [])]) {
      assert.ok(getSaintProfile(data, recordKey));
      assert.ok(calendar.records.some(record => record.recordKey === recordKey && record.classification === "saint" && record.displayInDailySaints === true), `profile must map to a displayed saint record: ${recordKey}`);
    }
  }
  assert.equal(getSaintProfile(data, "unknown-record"), null);
  assert.ok(getSaintProfile(data, "3-29-1-29-hator-the-martyrdom-of-st-peter-the-seal-of-the-martyrs-"));
  assert.ok(getSaintProfile(data, "3-29-2-29-hator-the-martyrdom-of-st-clement-pope-of-rome"));
  assert.ok(getSaintProfile(data, "3-29-3-29-hator-ar-3"));
  assert.ok(getSaintProfile(data, "11-2-1-2-epep-the-departure-of-st-thaddaeus-the-apostle"));
  assert.ok(getSaintProfile(data, "11-3-1-3-epep-the-departure-of-st-kyrillos-cyril-the-first-the-t"));
  assert.ok(getSaintProfile(data, "11-5-1-5-epep-the-martyrdom-of-sts-peter-and-paul-the-apostles"));
  assert.ok(getSaintProfile(data, "11-7-2-7-epep-the-martyrdom-of-st-ignatius-bishop-of-antioch-in-"));
  assert.ok(getSaintProfile(data, "11-13-1-13-epep-the-departure-of-st-pisentius-bishop-of-qift"));
  assert.ok(getSaintProfile(data, "11-19-1-19-epep-the-martyrdom-of-st-pantaleemon-the-physician"));
  assert.ok(getSaintProfile(data, "11-28-1-28-epep-the-departure-of-st-mary-magdalene"));
  assert.ok(getSaintProfile(data, "11-24-1-24-epep-the-martyrdom-of-st-apanoub"));
  assert.ok(getSaintProfile(data, "11-6-1-6-epep-the-martyrdom-of-st-aoulimpas-the-apostle"));
  assert.ok(getSaintProfile(data, "11-9-1-9-epep-the-martyrdom-of-st-simon-cleophas-the-apostle"));
  assert.ok(getSaintProfile(data, "11-9-2-9-epep-the-departure-of-st-cladianus-celadion-the-ninth-p"));
  assert.ok(getSaintProfile(data, "11-14-3-14-epep-the-departure-of-st-peter-the-fifth-83rd-patriarch"));
  assert.ok(getSaintProfile(data, "11-23-1-23-epep-the-martyrdom-of-st-longinus-the-soldier"));
  assert.ok(getSaintProfile(data, "11-26-2-26-epep-repose-of-timothy-i-pope-of-alexanderia"));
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
  assert.ok(getSaintProfile(data, "11-11-1-11-epep-the-martyrdom-of-sts-john-and-simon-his-cousin"));
  assert.ok(getSaintProfile(data, "11-10-2-10-epep-the-departure-of-anba-gabriel-vii-95th-pope-of-ale"));
  assert.ok(getSaintProfile(data, "12-7-2-7-mesra-the-departure-of-st-timothy-ii-timotheos-26th-pope"));
  assert.ok(getSaintProfile(data, "12-15-1-15-mesra-the-commemoration-of-the-departure-of-st-mary-know"));
  assert.ok(getSaintProfile(data, "12-17-1-17-mesra-the-martyrdom-of-st-james-the-soldier"));
  assert.ok(getSaintProfile(data, "12-21-1-21-mesra-the-departure-of-st-irene-eirene"));
  assert.ok(getSaintProfile(data, "12-22-2-22-mesra-ar-2"));
  assert.ok(getSaintProfile(data, "12-24-1-24-mesra-the-departure-of-st-takla-haymanot-the-ethiopian"));
  assert.ok(getSaintProfile(data, "12-25-1-25-mesra-the-departure-of-st-bessarion-the-great"));
  assert.ok(getSaintProfile(data, "12-25-2-25-mesra-the-departure-of-st-macarius-iii-114th-pope-of-ale"));
  assert.ok(getSaintProfile(data, "12-26-1-26-mesra-the-martyrdom-of-st-moses-moisees-and-his-sister-s"));
  assert.ok(getSaintProfile(data, "12-30-1-30-mesra-the-departure-of-st-malachi-the-prophet"));
  assert.ok(getSaintProfile(data, "12-22-1-22-mesra-the-departure-of-micah-the-prophet"));
  assert.ok(getSaintProfile(data, "12-22-3-22-mesra-the-martyrdom-of-st-hadid"));
  assert.ok(getSaintProfile(data, "12-24-2-24-mesra-the-departure-of-st-thomas-bishop-of-marash-syria"));
  assert.ok(getSaintProfile(data, "12-26-2-26-mesra-the-martyrdom-of-st-agabius-the-soldier-and-his-si"));
  assert.ok(getSaintProfile(data, "12-27-1-27-mesra-the-martyrdom-of-sts-benjamin-and-his-sister-eudex"));
  assert.ok(getSaintProfile(data, "12-27-2-27-mesra-the-martyrdom-of-st-mary-the-armenian"));
  assert.ok(getSaintProfile(data, "12-28-1-28-mesra-the-father-of-the-tribes-jacob"));
  assert.ok(getSaintProfile(data, "12-29-2-29-mesra-the-martyrdom-of-sts-athanasius-the-bishop-gerasim"));
  assert.ok(getSaintProfile(data, "12-1-1-1-mesra-the-martyrdom-of-st-apoli-son-of-justus"));
  assert.ok(getSaintProfile(data, "12-2-1-2-mesra-the-departure-of-st-paesa-athanasia"));
  assert.ok(getSaintProfile(data, "12-3-2-3-mesra-the-departure-of-pope-abriamus-primus-fifth-patria"));
  assert.ok(getSaintProfile(data, "12-5-1-5-mesra-the-departure-of-st-john-the-soldier"));
  assert.ok(getSaintProfile(data, "12-6-1-6-mesra-the-martyrdom-of-st-julietta"));
  assert.ok(getSaintProfile(data, "12-8-1-8-mesra-the-martyrdom-of-the-sts-lazarus-salomi-his-wife-a"));
  assert.ok(getSaintProfile(data, "12-11-1-11-mesra-the-departure-of-st-moisis-bishop-of-ouseem"));
  assert.ok(getSaintProfile(data, "12-16-2-16-mesra-the-departure-of-st-mattias-iv-mattheos-102nd-patr"));
  assert.ok(getSaintProfile(data, "12-18-1-18-mesra-the-departure-of-st-alexander-patriarch-of-constan"));
  assert.ok(getSaintProfile(data, "12-18-2-18-mesra-the-martyrdom-of-st-eudaemon-of-armant-el-armanti"));
  assert.ok(getSaintProfile(data, "1-1-2-1-tout-the-martyrdom-of-st-bartholomew-the-apostle"));
  assert.ok(getSaintProfile(data, "1-1-3-1-tout-ar-3"));
  assert.ok(getSaintProfile(data, "1-1-4-1-tout-the-departure-of-st-melyos-milius-the-third-pope-o"));
  assert.ok(getSaintProfile(data, "1-2-2-2-tout-the-martyrdom-of-st-dasya-the-soldier"));
  assert.ok(getSaintProfile(data, "1-3-2-3-tout-ar-2"));
  assert.ok(getSaintProfile(data, "1-4-1-4-tout-ar-1"));
  assert.ok(getSaintProfile(data, "1-4-3-4-tout-ar-3"));
  assert.ok(getSaintProfile(data, "1-5-1-5-tout-the-martyrdom-of-saint-sophia"));
  assert.ok(getSaintProfile(data, "1-5-2-5-tout-ar-2"));
  assert.ok(getSaintProfile(data, "1-6-1-6-tout-the-departure-of-isaiah-the-prophet"));
  assert.ok(getSaintProfile(data, "1-6-2-6-tout-the-martyrdom-of-saint-basilissa"));
  assert.ok(getSaintProfile(data, "1-7-2-7-tout-the-departure-of-st-severianus-bishop-of-gabala"));
  assert.ok(getSaintProfile(data, "1-7-3-7-tout-ar-3"));
  assert.ok(getSaintProfile(data, "1-7-4-7-tout-the-martyrdom-of-sts-agathon-peter-john-amun-and-a"));
  assert.ok(getSaintProfile(data, "1-8-1-8-tout-the-departure-of-moses-the-prophet"));
  assert.ok(getSaintProfile(data, "1-12-3-12-tout-ar-3"));
  assert.ok(getSaintProfile(data, "1-13-2-13-tout-the-departure-of-pope-mattheos-ii-90th-patriarch-o"));
  assert.ok(getSaintProfile(data, "1-24-1-24-tout-the-martyrdom-of-st-quadratus-one-of-the-seventy-d"));
  assert.ok(getSaintProfile(data, "1-25-1-25-tout-the-departure-of-jonah-the-great-prophet"));
  assert.ok(getSaintProfile(data, "1-11-1-11-tout-the-martyrdom-of-saint-basilides-wasilides"));
  assert.ok(getSaintProfile(data, "1-10-2-10-tout-ar-2"));
  assert.ok(getSaintProfile(data, "1-22-2-22-tout-the-martyrdom-of-st-julius-of-aqfahs-el-akfehasi-t"));
  assert.ok(getSaintProfile(data, "1-27-1-27-tout-the-martyrdom-of-st-eustathius-and-his-two-sons"));
  assert.ok(getSaintProfile(data, "1-28-1-28-tout-the-martyrdom-of-saints-abadir-apater-and-eraee-he"));
  assert.ok(getSaintProfile(data, "1-29-2-29-tout-the-martyrdom-of-st-arbsima-repsima-the-virgin-and"));
  assert.ok(getSaintProfile(data, "1-29-3-29-tout-ar-3"));
  assert.ok(getSaintProfile(data, "2-3-1-3-baba-the-departure-of-st-simon-ii-51st-pope-of-the-see-"));
  assert.ok(getSaintProfile(data, "2-3-3-3-baba-ar-3"));
  assert.ok(getSaintProfile(data, "2-4-1-4-baba-the-martyrdom-of-st-bacchus-the-friend-of-st-sergi"));
  assert.ok(getSaintProfile(data, "2-5-1-5-baba-the-martyrdom-of-st-paul-patriarch-of-constantinop"));
  assert.ok(getSaintProfile(data, "2-6-1-6-baba-the-departure-of-the-righteous-hannah-the-prophete"));
  assert.ok(getSaintProfile(data, "2-9-1-9-baba-the-departure-of-st-eumenius-the-seventh-pope-of-t"));
  assert.ok(getSaintProfile(data, "2-11-2-11-baba-the-departure-of-st-pelagia"));
  assert.ok(getSaintProfile(data, "2-14-1-14-baba-the-departure-of-st-philip-one-of-the-seven-deacon"));
  assert.ok(getSaintProfile(data, "2-24-1-24-baba-the-departure-of-the-righteous-father-abba-hilario"));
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


test("saint images are restricted to verified Wikimedia upload URLs", () => {
  assert.match(isAllowedSaintImage("https://upload.wikimedia.org/wikipedia/commons/example.jpg"), /^https:/);
  assert.equal(isAllowedSaintImage("http://upload.wikimedia.org/example.jpg"), "");
  assert.equal(isAllowedSaintImage("https://example.com/image.jpg"), "");
});
