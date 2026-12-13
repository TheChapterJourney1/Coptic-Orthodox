#!/usr/bin/env python3
"""Automated SEO verification gate for رحلة الإصحاح (Python stdlib only).

Runs after build_pages.py and before git commit in GitHub Actions.
Exits with code 1 and clear file-level diagnostics if any check fails.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sys
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET
from pathlib import Path

SITE_ORIGIN = "https://thechapterjourney1.github.io"
BASE_PATH = "/Coptic-Orthodox/"
SITE_URL = f"{SITE_ORIGIN}{BASE_PATH}"


def url_to_file(root: Path, url: str) -> Path | None:
    if not url.startswith(SITE_URL):
        return None
    rel = url[len(SITE_URL) :].strip("/")
    if not rel:
        return root / "index.html"
    return root / rel / "index.html"


def href_to_file(root: Path, href: str) -> Path | None:
    if href == BASE_PATH or href == BASE_PATH.rstrip("/"):
        return root / "index.html"
    if href.startswith(BASE_PATH):
        rel = href[len(BASE_PATH) :].strip("/")
        return root / rel / "index.html"
    return None



class LocalResourceParser(HTMLParser):
    """Collect browser-loaded local resources, not navigation links."""
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.resources: list[str] = []
        self.links: list[str] = []
        self.images_missing_alt: int = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): value for key, value in attrs}
        tag = tag.lower()
        if tag == "a" and values.get("href"):
            self.links.append(values["href"])
        if tag == "img" and "alt" not in values:
            self.images_missing_alt += 1
        if tag in {"img", "script", "source", "audio", "video", "iframe", "embed", "input"}:
            value = values.get("src")
            if value:
                self.resources.append(value)
        if tag == "video" and values.get("poster"):
            self.resources.append(values["poster"])
        if tag == "link":
            rel = set((values.get("rel") or "").lower().split())
            if rel.intersection({"stylesheet", "icon", "manifest", "preload", "modulepreload"}):
                value = values.get("href")
                if value:
                    self.resources.append(value)
        if tag == "img" and values.get("srcset"):
            for candidate in values["srcset"].split(","):
                candidate = candidate.strip().split()
                if candidate:
                    self.resources.append(candidate[0])


def check_local_resources(root: Path, page: Path, errors: list[str]) -> int:
    parser = LocalResourceParser()
    parser.feed(page.read_text(encoding="utf-8"))
    parser.close()
    checked = 0
    for raw_url in parser.resources:
        parts = urlsplit(raw_url.strip())
        if parts.scheme or parts.netloc or not parts.path:
            continue
        resource_path = unquote(parts.path)
        if resource_path.startswith(BASE_PATH):
            relative = resource_path[len(BASE_PATH):]
        elif resource_path.startswith("/"):
            errors.append(f"{page.as_posix()}: local resource outside site base: {raw_url}")
            continue
        else:
            relative = resource_path
        target = root / relative
        checked += 1
        if not target.is_file():
            errors.append(f"{page.as_posix()}: missing local resource {raw_url} -> {target}")
    return checked



def check_local_links(root: Path, page: Path, parser: LocalResourceParser, errors: list[str]) -> int:
    checked = 0
    for raw_url in parser.links:
        parts = urlsplit(raw_url.strip())
        if parts.scheme or parts.netloc or not parts.path:
            continue
        path = unquote(parts.path)
        if path.startswith(BASE_PATH):
            relative = path[len(BASE_PATH):]
        elif path.startswith("/"):
            errors.append(f"{page.as_posix()}: local link outside site base: {raw_url}")
            continue
        else:
            relative = path
        target = root / relative
        if not relative or relative.endswith("/"):
            target = target / "index.html" if relative else root / "index.html"
        elif not target.is_file() and (root / relative / "index.html").is_file():
            target = root / relative / "index.html"
        checked += 1
        if not target.is_file():
            errors.append(f"{page.as_posix()}: broken local link {raw_url} -> {target}")
    return checked


def main() -> int:
    root = Path(".")
    errors: list[str] = []

    # 1. Validate sitemap.xml XML structure
    sm_path = root / "sitemap.xml"
    if not sm_path.is_file():
        print("FAIL: sitemap.xml is missing", file=sys.stderr)
        return 1
    try:
        tree = ET.parse(sm_path)
    except ET.ParseError as exc:
        print(f"FAIL: sitemap.xml invalid XML: {exc}", file=sys.stderr)
        return 1

    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    url_nodes = tree.getroot().findall("sm:url", ns)
    locs: list[str] = []
    for u in url_nodes:
        loc_el = u.find("sm:loc", ns)
        mod_el = u.find("sm:lastmod", ns)
        if loc_el is None or not (loc_el.text or "").strip():
            errors.append("sitemap.xml: <url> missing <loc>")
            continue
        loc = loc_el.text.strip()
        if mod_el is None or not (mod_el.text or "").strip():
            errors.append(f"sitemap.xml: {loc} missing <lastmod>")
        else:
            lastmod = (mod_el.text or "").strip()
            try:
                if len(lastmod) == 10:
                    dt.date.fromisoformat(lastmod)
                else:
                    dt.datetime.fromisoformat(lastmod.replace("Z", "+00:00"))
            except ValueError:
                errors.append(f"sitemap.xml: {loc} has invalid ISO <lastmod> {lastmod!r}")
        locs.append(loc)

    # robots.txt must expose the sitemap and must not block public crawling.
    robots_path = root / "robots.txt"
    if not robots_path.is_file():
        errors.append("robots.txt is missing")
    else:
        robots_txt = robots_path.read_text(encoding="utf-8")
        if not re.search(r"(?im)^User-agent:\s*\*\s*$", robots_txt):
            errors.append("robots.txt: missing User-agent: *")
        if not re.search(r"(?im)^Allow:\s*/\s*$", robots_txt):
            errors.append("robots.txt: missing Allow: /")
        sitemap_lines = re.findall(r"(?im)^Sitemap:\s*(\S+)\s*$", robots_txt)
        expected_robots_sitemap = [f"{SITE_URL}sitemap.xml"]
        if sitemap_lines != expected_robots_sitemap:
            errors.append(
                f"robots.txt: expected sitemap {expected_robots_sitemap}, found {sitemap_lines}"
            )
        if re.search(r"(?im)^Disallow:\s*/\s*$", robots_txt):
            errors.append("robots.txt: Disallow: / blocks the entire site")

    # 2. Check duplicate URLs in sitemap
    seen: set[str] = set()
    for loc in locs:
        if loc in seen:
            errors.append(f"sitemap.xml: duplicate URL {loc}")
        seen.add(loc)

    # 3. Count generated HTML pages on disk
    gen_files: list[Path] = []
    for folder in ("capsule", "section", "occasion", "heaven", "privacy", "synaxarium"):
        d = root / folder
        if d.is_dir():
            gen_files.extend(sorted(d.rglob("index.html")))

    expected_sitemap_count = 1 + len(gen_files)
    if len(locs) != expected_sitemap_count:
        errors.append(
            f"sitemap.xml count ({len(locs)}) != 1 + generated HTML pages ({expected_sitemap_count})"
        )

    # 4. Every sitemap URL maps to an existing HTML file
    for loc in locs:
        target = url_to_file(root, loc)
        if target is None or not target.is_file():
            errors.append(f"sitemap.xml: missing HTML file for {loc} (expected {target})")

    # 5-15. Validate every generated HTML page
    for fpath in gen_files:
        rel = fpath.as_posix()
        txt = fpath.read_text(encoding="utf-8")
        expected_url = f"{SITE_URL}{fpath.parent.as_posix()}/"

        # 5. Non-empty <title>
        tm = re.search(r"<title>(.*?)</title>", txt, re.S)
        if not tm or not tm.group(1).strip():
            errors.append(f"{rel}: empty or missing <title>")

        # 6. Real non-empty <meta name="description">
        dm = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', txt)
        if not dm or len(dm.group(1).strip()) < 10:
            errors.append(f"{rel}: missing or too-short <meta name='description'>")

        # 7 & 8. Exactly one <link rel="canonical"> matching expected URL
        canons = re.findall(r'<link\s+rel="canonical"\s+href="([^"]*)"', txt)
        if len(canons) != 1:
            errors.append(f"{rel}: expected 1 canonical tag, found {len(canons)}")
        elif canons[0] != expected_url:
            errors.append(f"{rel}: canonical {canons[0]} != expected {expected_url}")

        # 9. Valid JSON-LD
        ld_m = re.search(r'<script\s+type="application/ld\+json">(.*?)</script>', txt, re.S)
        if not ld_m:
            errors.append(f"{rel}: missing JSON-LD")
        else:
            try:
                ld_data = json.loads(ld_m.group(1))
                if not isinstance(ld_data, list) or len(ld_data) < 2:
                    errors.append(f"{rel}: JSON-LD must contain content schema + BreadcrumbList")
            except json.JSONDecodeError as exc:
                errors.append(f"{rel}: invalid JSON-LD: {exc}")

        # 10 & 11. Open Graph & matching image MIME type
        for prop in ("og:type", "og:title", "og:description", "og:url", "og:image", "og:image:alt"):
            if not re.search(rf'<meta\s+property="{re.escape(prop)}"\s+content="[^"]+"', txt):
                errors.append(f"{rel}: missing {prop}")

        og_img_m = re.search(r'<meta\s+property="og:image"\s+content="([^"]+)"', txt)
        og_type_m = re.search(r'<meta\s+property="og:image:type"\s+content="([^"]+)"', txt)
        if og_img_m and og_type_m:
            img_u = og_img_m.group(1).lower().split("?", 1)[0]
            mime = og_type_m.group(1).lower()
            if img_u.endswith(".webp") and mime != "image/webp":
                errors.append(f"{rel}: og:image is .webp but og:image:type is {mime}")
            elif img_u.endswith(".png") and mime != "image/png":
                errors.append(f"{rel}: og:image is .png but og:image:type is {mime}")
            elif img_u.endswith((".jpg", ".jpeg")) and mime != "image/jpeg":
                errors.append(f"{rel}: og:image is .jpg/.jpeg but og:image:type is {mime}")

        # 12 & 13. Internal links in #seo-ssr resolve to existing files
        ssr_m = re.search(r'<article id="seo-ssr".*?</article>', txt, re.S)
        if not ssr_m:
            errors.append(f"{rel}: missing <article id='seo-ssr'>")
        else:
            for href in re.findall(r'<a\s+href="([^"]+)"', ssr_m.group(0)):
                if href.startswith("/Coptic-Orthodox/"):
                    tgt = href_to_file(root, href)
                    if tgt is None or not tgt.is_file():
                        errors.append(f"{rel}: broken internal link {href} -> {tgt}")

        # 14. No unintended noindex
        rob_m = re.search(r'<meta\s+name="robots"\s+content="([^"]*)"', txt, re.I)
        if rob_m and "noindex" in rob_m.group(1).lower():
            errors.append(f"{rel}: unintended noindex in robots meta")

        # 15. Basic structural checks
        if '<base href="/Coptic-Orthodox/">' not in txt:
            errors.append(f"{rel}: missing <base href='/Coptic-Orthodox/'>")
        if "document.write" in txt:
            errors.append(f"{rel}: forbidden document.write found")

    # Also validate homepage metadata; generated-page checks alone do not cover it.
    idx_txt = (root / "index.html").read_text(encoding="utf-8")
    home_title = re.search(r"<title>(.*?)</title>", idx_txt, re.S)
    if not home_title or not home_title.group(1).strip():
        errors.append("index.html: empty or missing <title>")
    home_desc = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', idx_txt)
    if not home_desc or len(home_desc.group(1).strip()) < 10:
        errors.append("index.html: missing or too-short meta description")
    home_canon = re.findall(r'<link\s+rel="canonical"\s+href="([^"]*)"', idx_txt)
    if home_canon != [SITE_URL]:
        errors.append(f"index.html: expected one canonical URL {SITE_URL}, found {home_canon}")
    for prop in ("og:type", "og:title", "og:description", "og:url", "og:image", "og:image:alt"):
        if not re.search(rf'<meta\s+property="{re.escape(prop)}"\s+content="[^"]+"', idx_txt):
            errors.append(f"index.html: missing {prop}")
    for name in ("twitter:card", "twitter:title", "twitter:description", "twitter:image", "twitter:image:alt"):
        if not re.search(rf'<meta\s+name="{re.escape(name)}"\s+content="[^"]+"', idx_txt):
            errors.append(f"index.html: missing {name}")

    # Check local assets loaded by the homepage and every generated page.
    resource_count = 0
    pages_to_check = [root / "index.html", *gen_files]
    link_count = 0
    missing_alt_count = 0
    for page in pages_to_check:
        if page.is_file():
            resource_count += check_local_resources(root, page, errors)
            parser = LocalResourceParser()
            parser.feed(page.read_text(encoding="utf-8"))
            parser.close()
            link_count += check_local_links(root, page, parser, errors)
            if parser.images_missing_alt:
                missing_alt_count += parser.images_missing_alt
                errors.append(f"{page.as_posix()}: {parser.images_missing_alt} image(s) missing alt attribute")

    nav_m = re.search(r'<nav id="seo-home-links".*?</nav>', idx_txt, re.S)
    if nav_m:
        for href in re.findall(r'<a\s+href="([^"]+)"', nav_m.group(0)):
            tgt = href_to_file(root, href)
            if tgt is None or not tgt.is_file():
                errors.append(f"index.html: broken homepage internal link {href} -> {tgt}")

    if errors:
        print(f"SEO CHECK FAILED with {len(errors)} error(s):", file=sys.stderr)
        for e in errors[:50]:
            print("  -", e, file=sys.stderr)
        return 1

    print(
        f"SEO CHECK PASSED: {len(gen_files)} pages, {len(locs)} sitemap URLs, "
        f"0 errors; {resource_count} local resources, {link_count} local links checked; {missing_alt_count} images missing alt."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
