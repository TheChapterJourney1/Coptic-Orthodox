#!/usr/bin/env python3
"""Syntax-check inline JavaScript in root HTML pages using Node.js."""
from __future__ import annotations
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

class InlineScripts(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.scripts = []
        self.attrs = None
        self.parts = []
    def handle_starttag(self, tag, attrs):
        if tag.lower() == "script":
            self.attrs = dict(attrs)
            self.parts = []
    def handle_data(self, data):
        if self.attrs is not None:
            self.parts.append(data)
    def handle_endtag(self, tag):
        if tag.lower() != "script" or self.attrs is None:
            return
        script_type = (self.attrs.get("type") or "").split(";", 1)[0].strip().lower()
        if script_type in ("", "text/javascript", "application/javascript", "module") and not self.attrs.get("src"):
            self.scripts.append((script_type, "".join(self.parts)))
        self.attrs = None
        self.parts = []

def main() -> int:
    sources = sorted(Path(".").glob("*.html"))
    if not sources:
        print("FAIL: no root HTML pages found", file=sys.stderr)
        return 1
    failures = []
    checked = 0
    for source in sources:
        parser = InlineScripts()
        parser.feed(source.read_text(encoding="utf-8"))
        parser.close()
        for number, (script_type, code) in enumerate(parser.scripts, 1):
            checked += 1
            suffix = ".mjs" if script_type == "module" else ".js"
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=suffix) as temp:
                temp.write(code)
                temp.flush()
                result = subprocess.run(["node", "--check", temp.name], capture_output=True, text=True, check=False)
            if result.returncode:
                failures.append(f"{source}: inline script #{number}: {(result.stderr or result.stdout).strip()}")
    if not checked:
        print("FAIL: no inline JavaScript blocks found", file=sys.stderr)
        return 1
    print(f"Inline JavaScript blocks checked across {len(sources)} root HTML pages: {checked}")
    if failures:
        for failure in failures:
            print(f"FAIL: {failure}", file=sys.stderr)
        return 1
    print("PASS: all inline JavaScript blocks parse successfully.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
