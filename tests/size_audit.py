#!/usr/bin/env python3
"""Report repository footprint and large static assets without changing files."""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = {".git", ".venv", "node_modules", "__pycache__"}
files = []
for path in ROOT.rglob("*"):
    if not path.is_file() or any(part in SKIP for part in path.parts):
        continue
    try:
        size = path.stat().st_size
    except OSError:
        continue
    files.append((path.relative_to(ROOT).as_posix(), size))

groups: dict[str, dict[str, int]] = {}
for name, size in files:
    group = name.split("/", 1)[0]
    row = groups.setdefault(group, {"files": 0, "bytes": 0})
    row["files"] += 1
    row["bytes"] += size

largest = sorted(files, key=lambda item: item[1], reverse=True)[:25]
large_images = [
    {"path": name, "bytes": size}
    for name, size in files
    if Path(name).suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".gif"}
    and size >= 250_000
]
print(json.dumps({
    "file_count": len(files),
    "total_bytes": sum(size for _, size in files),
    "directories": dict(sorted(groups.items(), key=lambda item: item[1]["bytes"], reverse=True)),
    "largest_files": [{"path": name, "bytes": size} for name, size in largest],
    "images_over_250kb": sorted(large_images, key=lambda item: item["bytes"], reverse=True),
}, ensure_ascii=False, indent=2))
