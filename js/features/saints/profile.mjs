const ALLOWED_HOSTS = new Set(["st-takla.org", "www.st-takla.org", "copticchurch.net", "www.copticchurch.net", "copticorthodox.church", "www.copticorthodox.church", "popeshenouda.org.eg", "www.popeshenouda.org.eg", "metropolitan-bishoy.org", "www.metropolitan-bishoy.org", "commons.wikimedia.org", "copticplace.org", "www.copticplace.org", "avabishoy.com", "www.avabishoy.com"]);

export function getSaintProfile(profileData, recordKey) {
  if (!recordKey || !Array.isArray(profileData?.profiles)) return null;
  return profileData.profiles.find(profile => profile.recordKey === recordKey || profile.additionalRecordKeys?.includes(recordKey)) ?? null;
}

export function isAllowedSaintSource(value) {
  if (/^\.\/data\/saints\/images\/st-takla\/[\w\u0600-\u06FF-]+\.jpg$/.test(value)) return value;
  try {
    const url = new URL(value);
    return url.protocol === "https:" && ALLOWED_HOSTS.has(url.hostname) ? url.href : "";
  } catch {
    return "";
  }
}


export function isAllowedSaintImage(value) {
  try {
    const url = new URL(value);
    return url.protocol === "https:" && url.hostname === "upload.wikimedia.org" ? url.href : "";
  } catch {
    return "";
  }
}
