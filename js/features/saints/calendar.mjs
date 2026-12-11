const MONTHS_AR = ["توت","بابة","هاتور","كيهك","طوبة","أمشير","برمهات","برمودة","بشنس","بؤونة","أبيب","مسرى","النسيء"];
const MONTHS_EN = ["Tout","Baba","Hator","Kiahk","Toba","Amshir","Baramhat","Baramouda","Bashans","Paona","Epep","Mesra","Nasie"];
const DAY_MS = 86400000;

function cairoDateParts(date) {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: "Africa/Cairo", year: "numeric", month: "numeric", day: "numeric"
  }).formatToParts(date);
  const values = Object.fromEntries(parts.map(part => [part.type, part.value]));
  return { year: Number(values.year), month: Number(values.month), day: Number(values.day) };
}

// Uses the same Coptic-calendar arithmetic already present in the site's day counter,
// while making the timezone explicit so the day does not shift with the visitor's device.
export function getCopticDate(date = new Date()) {
  const { year, month, day } = cairoDateParts(date);
  const absoluteDay = Math.floor(Date.UTC(year, month - 1, day) / DAY_MS) + 719163;
  const copticYear = Math.floor((4 * (absoluteDay - 103605) + 1463) / 1461);
  const fixedDay = (y, m, d) => 103604 + 365 * (y - 1) + Math.floor(y / 4) + 30 * (m - 1) + d;
  const monthIndex = Math.min(13, Math.max(1, 1 + Math.floor((absoluteDay - fixedDay(copticYear, 1, 1)) / 30)));
  const dayOfMonth = absoluteDay + 1 - fixedDay(copticYear, monthIndex, 1);
  return {
    day: dayOfMonth, monthIndex, month: MONTHS_AR[monthIndex - 1],
    monthEnglish: MONTHS_EN[monthIndex - 1], year: copticYear
  };
}

export function getSaintsForCopticDate(calendar, copticDate) {
  if (!Array.isArray(calendar?.records) || !copticDate) return [];
  return calendar.records.filter(record =>
    record.displayInDailySaints === true &&
    record.classification === "saint" &&
    record.copticDate?.monthIndex === copticDate.monthIndex &&
    record.copticDate?.day === copticDate.day
  );
}

export function getTodaySaints(calendar, now = new Date()) {
  return getSaintsForCopticDate(calendar, getCopticDate(now));
}

export function getSaintByKey(calendar, recordKey) {
  return calendar?.records?.find(record => record.recordKey === recordKey) ?? null;
}

export async function loadSaintsCalendar(fetchImpl = globalThis.fetch) {
  if (typeof fetchImpl !== "function") throw new Error("Fetch is not available");
  const url = new URL("../../../data/saints/calendar/index.json", import.meta.url);
  const response = await fetchImpl(url);
  if (!response.ok) throw new Error(`Failed to load saints calendar: ${response.status}`);
  return response.json();
}

export function getSaintImage(imageManifest, recordKey) {
  return imageManifest?.images?.find(image =>
    image.recordKey === recordKey && ["approved", "public-domain-verified"].includes(image.permissionStatus)
  ) ?? null;
}
