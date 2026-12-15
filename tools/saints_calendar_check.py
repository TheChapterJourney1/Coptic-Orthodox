#!/usr/bin/env python3
"""Validate the saints calendar index and image-rights manifest."""
import json
from pathlib import Path
from urllib.parse import urlsplit
ROOT = Path(__file__).resolve().parents[1]
calendar = json.loads((ROOT / "data/saints/calendar/index.json").read_text(encoding="utf-8"))
manifest = json.loads((ROOT / "data/saints/images/manifest.json").read_text(encoding="utf-8"))
records = calendar.get("records", [])
errors = []
if calendar.get("schemaVersion") != 1: errors.append("schemaVersion must be 1")
if len(records) != 857: errors.append(f"expected 857 source entries, got {len(records)}")
keys = [r.get("recordKey") for r in records]
if len(keys) != len(set(keys)): errors.append("recordKey values must be unique")
for r in records:
    date = r.get("copticDate", {})
    source = urlsplit(r.get("sourceUrl", ""))
    valid_copticchurch = source.scheme == "https" and source.hostname in {"copticchurch.net", "www.copticchurch.net"} and source.path.startswith("/synaxarium/")
    valid_st_takla = source.scheme == "https" and source.hostname in {"st-takla.org", "www.st-takla.org"} and source.path.startswith("/Full-Free-Coptic-Books/Synaxarium-or-Synaxarion/")
    if not r.get("name") or not (valid_copticchurch or valid_st_takla):
        errors.append(f"missing name/source URL: {r.get('recordKey')}")
    if not (1 <= date.get("monthIndex", 0) <= 13 and 1 <= date.get("day", 0) <= (6 if date.get("monthIndex") == 13 else 30)):
        errors.append(f"invalid Coptic date: {r.get('recordKey')}")
    expected = r.get("classification") == "saint"
    if r.get("displayInDailySaints") is not expected:
        errors.append(f"display flag mismatch: {r.get('recordKey')}")
    if "text" in r or "body" in r:
        errors.append(f"synaxarium body text must not be duplicated: {r.get('recordKey')}")
images = manifest.get("images", [])
for image in images:
    for field in ("recordKey", "path", "sourceUrl", "credit", "license", "permissionStatus"):
        if not image.get(field): errors.append(f"image missing {field}: {image.get('recordKey')}")
    if image.get("permissionStatus") == "approved" and image.get("license") in ("unknown", "not-stated"):
        errors.append(f"approved image has no usable license: {image.get('recordKey')}")
if errors:
    print("SAINTS CALENDAR: FAIL")
    for error in errors: print("-", error)
    raise SystemExit(1)
print("SAINTS CALENDAR: PASS")
print(f"records={len(records)} | saints_candidates={calendar['counts']['saintCandidates']} | review={calendar['counts']['reviewRequired']} | excluded={calendar['counts']['excluded']}")
print(f"images_with_rights_metadata={len(images)}")
