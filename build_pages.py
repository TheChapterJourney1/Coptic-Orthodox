#!/usr/bin/env python3
"""Static SEO page, sitemap.xml, and robots.txt generator for رحلة الإصحاح.

Python standard library only. Reads index.html and generates self-canonical,
crawlable static HTML pages for:
  - Capsules:  capsule/<n>/index.html
  - Sections:  section/<id>/index.html  (including BGR section groups)
  - Occasions: occasion/<id>/index.html
  - Heaven:    heaven/index.html        (رسالة من السما)
  - Sitemap:   sitemap.xml              (per-URL real lastmod, no changefreq/priority)
  - Robots:    robots.txt
"""

from __future__ import annotations

import datetime as dt
import html as html_lib
import json
import re
import struct
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

SITE_ORIGIN = "https://thechapterjourney1.github.io"
BASE_PATH = "/Coptic-Orthodox/"
SITE_URL = f"{SITE_ORIGIN}{BASE_PATH}"
DEFAULT_OG_IMAGE = f"{SITE_URL}assets/og-image.png"
SITE_NAME = "رحلة الإصحاح"

# Simple symbolic marks for Synaxarium entries that have no confirmed icon.
SYN_FALLBACK_MARKS = {
    "saint": '<circle cx="12" cy="8.2" r="3.2"/><path d="M5.2 20c1.1-3.9 3.6-6 6.8-6s5.7 2.1 6.8 6"/>',
    "event": '<path d="M12 3.2v2.6M10.7 4.5h2.6"/><path d="M5.4 20v-5.4a6.6 6.6 0 0 1 13.2 0V20"/><path d="M3.8 20h16.4"/>',
    "feast": '<path d="M12 3l2.2 6.4 6.4 2.2-6.4 2.2L12 20l-2.2-6.2L3.4 11.6l6.4-2.2z"/>',
}
SYN_ICON_CSS = (
    ".sx-hd{display:flex;gap:14px;align-items:flex-start;margin:22px 0 8px}"
    ".sx-hd h2{margin:0;flex:1 1 auto;min-width:0}"
    ".sx-i{flex:none;margin:0;display:grid;place-items:center;width:72px;height:72px;"
    "border-radius:14px;border:1px solid rgba(201,162,77,.35);background:rgba(201,162,77,.10);overflow:hidden}"
    ".sx-i img{display:block;width:100%;height:100%;object-fit:contain}"
    ".sx-i svg{width:60%;height:60%;fill:none;stroke:#C9A24D;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}"
)


# ---------------------------------------------------------------------------
# JS literal extraction (stdlib only)
# ---------------------------------------------------------------------------

def _find_balanced(text: str, start_idx: int, open_ch: str, close_ch: str) -> str:
    depth = 0
    in_str: str | None = None
    escape = False
    i = start_idx
    n = len(text)
    while i < n:
        ch = text[i]
        if in_str is not None:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == in_str:
                in_str = None
        else:
            if ch in ("'", '"', "`"):
                in_str = ch
            elif ch == open_ch:
                depth += 1
            elif ch == close_ch:
                depth -= 1
                if depth == 0:
                    return text[start_idx : i + 1]
        i += 1
    raise ValueError(f"Unbalanced {open_ch}{close_ch} starting at {start_idx}")


def _js_to_json(js_expr: str) -> str:
    out: list[str] = []
    last_non_ws = ""
    i = 0
    n = len(js_expr)
    while i < n:
        ch = js_expr[i]
        if ch in ("'", '"'):
            quote = ch
            i += 1
            buf: list[str] = []
            while i < n:
                c = js_expr[i]
                if c == "\\":
                    if i + 1 < n:
                        nxt = js_expr[i + 1]
                        if nxt == "'":
                            buf.append("'")
                        elif nxt == '"':
                            buf.append('\\"')
                        elif nxt in ("\\", "/", "b", "f", "n", "r", "t", "u"):
                            buf.append("\\" + nxt)
                        else:
                            buf.append(nxt)
                        i += 2
                        continue
                elif c == quote:
                    i += 1
                    break
                else:
                    if c == '"':
                        buf.append('\\"')
                    elif c == "\n":
                        buf.append("\\n")
                    elif c == "\r":
                        buf.append("\\r")
                    elif c == "\t":
                        buf.append("\\t")
                    else:
                        buf.append(c)
                i += 1
            out.append('"' + "".join(buf) + '"')
            last_non_ws = '"'
            continue

        if (ch.isalpha() or ch == "_") and last_non_ws in ("", "{", ","):
            m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", js_expr[i:])
            if m:
                key = m.group(0)
                after = js_expr[i + len(key) :].lstrip()
                if after.startswith(":"):
                    out.append(f'"{key}"')
                    last_non_ws = '"'
                    i += len(key)
                    continue

        out.append(ch)
        if not ch.isspace():
            last_non_ws = ch
        i += 1
    return "".join(out)


def extract_var_json(html_text: str, var_name: str, open_ch: str = "{", close_ch: str = "}") -> Any:
    m = re.search(rf"\bconst\s+{re.escape(var_name)}\s*=\s*{re.escape(open_ch)}", html_text)
    if not m:
        raise ValueError(f"Could not find const {var_name} in index.html")
    raw = _find_balanced(html_text, m.end() - 1, open_ch, close_ch)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return json.loads(_js_to_json(raw))


def extract_ar_locale(html_text: str) -> dict[str, Any]:
    idx = html_text.find("const L={")
    if idx == -1:
        raise ValueError("Could not find const L={ in index.html")
    l_obj_start = html_text.find("{", idx)
    l_raw = _find_balanced(html_text, l_obj_start, "{", "}")
    ar_m = re.search(r"\bar\s*:\s*\{", l_raw)
    if not ar_m:
        raise ValueError("Could not find ar:{} inside const L")
    ar_raw = _find_balanced(l_raw, ar_m.end() - 1, "{", "}")
    return json.loads(_js_to_json(ar_raw))


# ---------------------------------------------------------------------------
# Description, Image MIME & Real Dimension Helpers
# ---------------------------------------------------------------------------

def clean_desc(text: str, max_len: int = 158) -> str:
    flat = re.sub(r"\s+", " ", text).strip()
    if len(flat) <= max_len:
        return flat
    cut = flat[: max_len - 1].rsplit(" ", 1)[0].rstrip("،؛.:!؟- ")
    return f"{cut}…"


_BANNER_RE = re.compile(
    r"^(?:✝️?\s*)?(?:كَبْسُولَةٌ?\s*رُوحِيَّةٌ?|كبسولة\s*روحية|معلومة\s*أرثوذكسية|"
    r"معلومة\s*كتابية|آية\s*وتأمل|تأمل\s*روحي|رسالة\s*من\s*السما)(?:\s*🌿)?(?:\s*✝️)?$",
    re.IGNORECASE,
)


def capsule_body_lines(c: dict[str, Any]) -> list[str]:
    """Extract clean content lines from capsule c['t'] (primary text) and c['p']."""
    raw_t = (c.get("t") or "").strip()
    lines = [ln.strip() for ln in raw_t.splitlines() if ln.strip()]
    filtered: list[str] = []
    for i, ln in enumerate(lines):
        # Strip leading decorative cross/leaf banner on line 0
        no_emoji = re.sub(r"[✝️🌿🕊️📖💬📜📅⛪🎨🤍🤔🎼]+", "", ln).strip()
        if i == 0 and (_BANNER_RE.match(no_emoji) or not no_emoji):
            continue
        filtered.append(ln)
    if not filtered and lines:
        filtered = lines
    return filtered


def capsule_description(c: dict[str, Any]) -> str:
    """Build a genuine, unique meta description from the capsule's actual text."""
    lines = capsule_body_lines(c)
    title_norm = re.sub(r"\s+", " ", (c.get("h") or "")).strip()
    # Skip a leading line if it simply repeats the exact title
    if len(lines) > 1 and re.sub(r"\s+", " ", lines[0]).strip() == title_norm:
        lines = lines[1:]
    body_text = " ".join(lines).strip()
    if not body_text:
        body_text = (c.get("t") or c.get("p") or c.get("h") or "").strip()
    return clean_desc(body_text)


def abs_asset_url(rel_or_abs: str | None) -> str:
    if not rel_or_abs:
        return DEFAULT_OG_IMAGE
    if rel_or_abs.startswith(("http://", "https://")):
        return rel_or_abs
    return f"{SITE_URL}{rel_or_abs.lstrip('/')}"


def image_mime_from_url(url: str) -> str:
    low = url.lower().split("?", 1)[0]
    if low.endswith(".webp"):
        return "image/webp"
    if low.endswith((".jpg", ".jpeg")):
        return "image/jpeg"
    if low.endswith(".png"):
        return "image/png"
    if low.endswith(".gif"):
        return "image/gif"
    return "image/png"


def read_image_dimensions(root: Path, url: str) -> tuple[int, int] | None:
    """Read real width/height from local PNG/JPEG/WebP file headers (stdlib only)."""
    if not url.startswith(SITE_URL):
        return None
    rel = url[len(SITE_URL) :].lstrip("/")
    p = root / rel
    if not p.is_file():
        return None
    try:
        data = p.read_bytes()
    except OSError:
        return None

    # PNG
    if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", data[16:24])
        return (w, h) if w > 0 and h > 0 else None

    # WebP (RIFF....WEBP)
    if len(data) >= 30 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        chunk = data[12:16]
        if chunk == b"VP8 " and len(data) >= 30:
            w = struct.unpack("<H", data[26:28])[0] & 0x3FFF
            h = struct.unpack("<H", data[28:30])[0] & 0x3FFF
            return (w, h) if w > 0 and h > 0 else None
        if chunk == b"VP8L" and len(data) >= 25:
            b0, b1, b2, b3 = data[21:25]
            w = 1 + (((b1 & 0x3F) << 8) | b0)
            h = 1 + (((b3 & 0xF) << 10) | (b2 << 2) | ((b1 & 0xC0) >> 6))
            return (w, h) if w > 0 and h > 0 else None
        if chunk == b"VP8X" and len(data) >= 30:
            w = 1 + int.from_bytes(data[24:27], "little")
            h = 1 + int.from_bytes(data[27:30], "little")
            return (w, h) if w > 0 and h > 0 else None

    # JPEG
    if len(data) >= 4 and data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xD8, 0xD9, 0x00):
                i += 2
                continue
            if i + 4 > len(data):
                break
            seg_len = struct.unpack(">H", data[i + 2 : i + 4])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                if i + 9 <= len(data):
                    h, w = struct.unpack(">HH", data[i + 5 : i + 9])
                    return (w, h) if w > 0 and h > 0 else None
            if seg_len < 2:
                break
            i += 2 + seg_len
    return None


# ---------------------------------------------------------------------------
# Git / Sitemap real lastmod helpers
# ---------------------------------------------------------------------------

def load_existing_sitemap_dates(sitemap_path: Path) -> dict[str, str]:
    if not sitemap_path.exists():
        return {}
    dates: dict[str, str] = {}
    try:
        tree = ET.parse(sitemap_path)
        root = tree.getroot()
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        for url_el in root.findall("sm:url", ns):
            loc_el = url_el.find("sm:loc", ns)
            mod_el = url_el.find("sm:lastmod", ns)
            if loc_el is not None and loc_el.text and mod_el is not None and mod_el.text:
                dates[loc_el.text.strip()] = mod_el.text.strip()
    except ET.ParseError:
        pass
    return dates


def git_last_commit_iso(rel_path: str) -> str | None:
    try:
        res = subprocess.run(
            ["git", "log", "-1", "--format=%cI", "--", rel_path],
            capture_output=True,
            text=True,
            check=False,
        )
        out = res.stdout.strip()
        return out or None
    except OSError:
        return None


def write_if_changed(target: Path, content: str) -> bool:
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        try:
            if target.read_text(encoding="utf-8") == content:
                return False
        except OSError:
            pass
    target.write_text(content, encoding="utf-8")
    return True


# ---------------------------------------------------------------------------
# Head rewriting & SSR block injection
# ---------------------------------------------------------------------------

def build_head_html(
    base_head: str,
    *,
    root: Path,
    title: str,
    description: str,
    canonical_url: str,
    og_type: str,
    og_image: str,
    og_image_alt: str,
    json_ld_list: list[dict[str, Any]],
) -> str:
    h = base_head

    if '<base href="' not in h:
        h = h.replace(
            '<meta charset="utf-8">',
            f'<meta charset="utf-8">\n<base href="{BASE_PATH}">',
            1,
        )

    esc_title = html_lib.escape(title, quote=True)
    esc_desc = html_lib.escape(description, quote=True)
    esc_url = html_lib.escape(canonical_url, quote=True)
    esc_img = html_lib.escape(og_image, quote=True)
    esc_img_alt = html_lib.escape(og_image_alt, quote=True)
    mime_type = image_mime_from_url(og_image)
    dims = read_image_dimensions(root, og_image)
    ld_json = json.dumps(json_ld_list, ensure_ascii=False, separators=(",", ":"))

    h = re.sub(r"<title>.*?</title>", f"<title>{esc_title}</title>", h, count=1, flags=re.S)
    h = re.sub(
        r'<meta\s+name="description"\s+content="[^"]*">',
        f'<meta name="description" content="{esc_desc}">',
        h,
        count=1,
    )
    h = re.sub(
        r'<script\s+type="application/ld\+json">.*?</script>',
        f'<script type="application/ld+json">{ld_json}</script>',
        h,
        count=1,
        flags=re.S,
    )
    h = re.sub(
        r'<meta\s+property="og:type"\s+content="[^"]*">',
        f'<meta property="og:type" content="{og_type}">',
        h,
        count=1,
    )
    h = re.sub(
        r'<meta\s+property="og:title"\s+content="[^"]*">',
        f'<meta property="og:title" content="{esc_title}">',
        h,
        count=1,
    )
    h = re.sub(
        r'<meta\s+property="og:description"\s+content="[^"]*">',
        f'<meta property="og:description" content="{esc_desc}">',
        h,
        count=1,
    )
    h = re.sub(
        r'<meta\s+property="og:url"\s+content="[^"]*">',
        f'<meta property="og:url" content="{esc_url}">',
        h,
        count=1,
    )
    h = re.sub(
        r'<meta\s+property="og:image"\s+content="[^"]*">',
        f'<meta property="og:image" content="{esc_img}">\n<meta property="og:image:alt" content="{esc_img_alt}">',
        h,
        count=1,
    )
    h = re.sub(
        r'<meta\s+property="og:image:type"\s+content="[^"]*">',
        f'<meta property="og:image:type" content="{mime_type}">',
        h,
        count=1,
    )
    # Remove inherited static dimensions if real dimensions cannot be verified
    if dims is not None:
        w, ht = dims
        h = re.sub(
            r'<meta\s+property="og:image:width"\s+content="[^"]*">',
            f'<meta property="og:image:width" content="{w}">',
            h,
            count=1,
        )
        h = re.sub(
            r'<meta\s+property="og:image:height"\s+content="[^"]*">',
            f'<meta property="og:image:height" content="{ht}">',
            h,
            count=1,
        )
    else:
        h = re.sub(r'\s*<meta\s+property="og:image:width"\s+content="[^"]*">', "", h)
        h = re.sub(r'\s*<meta\s+property="og:image:height"\s+content="[^"]*">', "", h)

    h = re.sub(
        r'<meta\s+name="twitter:image"\s+content="[^"]*">',
        f'<meta name="twitter:title" content="{esc_title}">\n'
        f'<meta name="twitter:description" content="{esc_desc}">\n'
        f'<meta name="twitter:image" content="{esc_img}">',
        h,
        count=1,
    )
    h = re.sub(
        r'<link\s+rel="canonical"\s+href="[^"]*">',
        f'<link rel="canonical" href="{esc_url}">',
        h,
        count=1,
    )
    return h


def render_page(
    index_html: str,
    *,
    root: Path,
    title: str,
    description: str,
    canonical_url: str,
    og_type: str,
    og_image: str,
    og_image_alt: str,
    json_ld_list: list[dict[str, Any]],
    ssr_html: str,
    init_js: str,
    hide_ssr: bool = True,
) -> str:
    head_m = re.search(r"<head>.*?</head>", index_html, re.S)
    if not head_m:
        raise ValueError("Missing <head> in index.html")
    new_head = build_head_html(
        head_m.group(0),
        root=root,
        title=title,
        description=description,
        canonical_url=canonical_url,
        og_type=og_type,
        og_image=og_image,
        og_image_alt=og_image_alt,
        json_ld_list=json_ld_list,
    )
    out = index_html[: head_m.start()] + new_head + index_html[head_m.end() :]

    # Remove homepage-only static SEO directory from subpages so it does not duplicate
    out = re.sub(r'<nav id="seo-home-links".*?</nav>', "", out, flags=re.S)

    out = out.replace("<main>", f"<main>\n{ssr_html}", 1)

    hide_ssr_js = "if (ssr) ssr.hidden = true;" if hide_ssr else ""
    hydration = f"""
<script>
(function(){{
  var pageTitle = {json.dumps(title, ensure_ascii=False)};
  var canonicalUrl = {json.dumps(canonical_url, ensure_ascii=False)};
  function lockSeo(){{
    if (document.title !== pageTitle) document.title = pageTitle;
    var c = document.querySelector('link[rel="canonical"]');
    if (c && c.getAttribute('href') !== canonicalUrl) c.setAttribute('href', canonicalUrl);
  }}
  lockSeo();
  {init_js}
  var ssr = document.getElementById('seo-ssr');
  {hide_ssr_js}
  lockSeo();
  if ('MutationObserver' in window) {{
    var obs = new MutationObserver(function(){{ lockSeo(); }});
    var tEl = document.querySelector('title');
    if (tEl) obs.observe(tEl, {{ childList: true, characterData: true, subtree: true }});
    setTimeout(function(){{ obs.disconnect(); }}, 4000);
  }}
}})();
</script>
</body>"""
    out = out.replace("</body>", hydration, 1)
    return out


# ---------------------------------------------------------------------------
# SSR HTML builders
# ---------------------------------------------------------------------------

def breadcrumb_nav(crumbs: list[tuple[str, str]]) -> str:
    items = []
    for i, (label, href) in enumerate(crumbs):
        esc_l = html_lib.escape(label)
        esc_h = html_lib.escape(href, quote=True)
        if i == len(crumbs) - 1:
            items.append(f'<span aria-current="page">{esc_l}</span>')
        else:
            items.append(f'<a href="{esc_h}">{esc_l}</a>')
    return '<nav aria-label="Breadcrumb" class="seo-bc">' + " / ".join(items) + "</nav>"


def links_list(title: str, links: list[tuple[str, str]]) -> str:
    if not links:
        return ""
    lis = "".join(
        f'<li><a href="{html_lib.escape(href, quote=True)}">{html_lib.escape(label)}</a></li>'
        for label, href in links
    )
    return f'<section class="seo-rel"><h2>{html_lib.escape(title)}</h2><ul>{lis}</ul></section>'


def wrap_ssr(inner: str) -> str:
    return (
        '<article id="seo-ssr" class="wrap wide panel" dir="rtl" '
        'style="margin-top:20px;line-height:1.9">\n'
        f"{inner}\n"
        "</article>"
    )


def breadcrumb_ld(crumbs: list[tuple[str, str]]) -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": idx + 1, "name": name, "item": url}
            for idx, (name, url) in enumerate(crumbs)
        ],
    }


# ---------------------------------------------------------------------------
# Main generator
# ---------------------------------------------------------------------------

def build_synaxarium_pages(root: Path, register_page) -> None:
    """Static Arabic Synaxarium pages: index, one per Coptic month, one per day."""
    slugs = "tout baba hator kiahk toba amshir baramhat baramouda bashans baouna abib mesra nasie".split()
    months = []
    for n in range(1, 14):
        path = root / "data" / "synaxarium" / f"{n:02d}.json"
        if path.exists():
            months.append((slugs[n - 1], json.loads(path.read_text(encoding="utf-8"))))
    if not months:
        return
    e = lambda text: html_lib.escape(text, quote=True)
    home = ("رحلة الإصحاح", BASE_PATH)

    # Icon index (built outside this script). Missing/unreadable -> symbolic marks only.
    img_map: dict[str, Any] = {}
    img_json = root / "data" / "synaxarium_images.json"
    if img_json.is_file():
        try:
            loaded = json.loads(img_json.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                img_map = loaded
        except (json.JSONDecodeError, OSError):
            img_map = {}

    def entry_icon(entry: dict[str, Any]) -> str:
        kind = entry.get("type")
        kind = kind if kind in SYN_FALLBACK_MARKS else "event"
        record = img_map.get(str(entry.get("id") or ""))
        src = record.get("image") if isinstance(record, dict) else None
        alt = e("أيقونة " + str(entry.get("title") or ""))
        # Only local assets that really exist: seo_check.py fails on missing local resources.
        if isinstance(src, str) and src.startswith("assets/") and ".." not in src and (root / src).is_file():
            return (
                f'<figure class="sx-i"><img src="{BASE_PATH}{e(src)}" alt="{alt}"'
                ' width="96" height="96" loading="lazy" decoding="async"></figure>'
            )
        return (
            '<figure class="sx-i sx-fb"><svg viewBox="0 0 24 24" aria-hidden="true"'
            f' focusable="false">{SYN_FALLBACK_MARKS[kind]}</svg></figure>'
        )

    top = ("السنكسار", f"{BASE_PATH}synaxarium/")

    def emit(parts, title, desc, crumbs, body):
        rel = "/".join(["synaxarium", *parts])
        url = f"{SITE_URL}{rel}/"
        full = e(f"{title} | رحلة الإصحاح")
        desc = e(clean_desc(desc))
        ld = json.dumps([
            {"@context": "https://schema.org", "@type": "WebPage", "name": title, "url": url, "inLanguage": "ar"},
            breadcrumb_ld([(name, "https://thechapterjourney1.github.io" + href) for name, href in crumbs]),
        ], ensure_ascii=False).replace("</", "<\\/")
        meta = "".join(f'<meta property="og:{k}" content="{v}">' for k, v in (
            ("type", "article"), ("title", full), ("description", desc), ("url", url),
            ("image", e(DEFAULT_OG_IMAGE)), ("image:alt", "رحلة الإصحاح")))
        page = (
            '<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
            f'<base href="{BASE_PATH}"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{full}</title><meta name="description" content="{desc}"><link rel="canonical" href="{url}">{meta}'
            f'<script type="application/ld+json">{ld}</script>'
            '<style>:root{color-scheme:dark}body{margin:0;background:#0B1624;color:#F2EBDA;font:17px/1.9 system-ui,sans-serif;overflow-wrap:anywhere}'
            'article{max-width:720px;margin:auto;padding:16px}h1,h2,a{color:#C9A24D}li{margin:6px 0}' + SYN_ICON_CSS + '</style></head><body>'
            f'<article id="seo-ssr">{breadcrumb_nav(crumbs)}<h1>{e(title)}</h1>{body}'
            '<p><small>المصدر: <a href="https://st-takla.org">موقع الأنبا تكلا هيمانوت</a></small></p></article></body></html>\n'
        )
        target = root / rel / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        register_page(target, url, page)

    month_links = []
    for slug, data in months:
        name = data["name"]
        month_crumb = (name, f"{BASE_PATH}synaxarium/{slug}/")
        month_links.append((f"شهر {name}", month_crumb[1]))
        days = [d for d in data["days"] if d["entries"]]
        for i, d in enumerate(days):
            title = f"سنكسار {d['day']} {name}"
            body = "".join(
                f'<div class="sx-hd">{entry_icon(x)}<h2>{e(x["title"])}</h2></div>'
                + "".join(f"<p>{e(t)}</p>" for t in x["paragraphs"])
                for x in d["entries"])
            nav = []
            if i:
                nav.append(("اليوم السابق", f"{month_crumb[1]}{days[i - 1]['day']}/"))
            if i + 1 < len(days):
                nav.append(("اليوم التالي", f"{month_crumb[1]}{days[i + 1]['day']}/"))
            emit([slug, str(d["day"])], title, title + ": " + "، ".join(x["title"] for x in d["entries"]),
                 [home, top, month_crumb, (str(d["day"]), f"{month_crumb[1]}{d['day']}/")],
                 body + links_list("أيام أخرى", nav))
        emit([slug], f"سنكسار شهر {name}", f"تذكارات كل يوم من أيام شهر {name} القبطي.", [home, top, month_crumb],
             links_list("الأيام", [(f"{d['day']} {name}", f"{month_crumb[1]}{d['day']}/") for d in days]))
    emit([], "السنكسار القبطي", "تذكارات القديسين والأعياد والأحداث لكل يوم من الشهور القبطية.", [home, top],
         links_list("الشهور", month_links))


def main() -> None:
    root = Path(".")
    index_path = root / "index.html"
    if not index_path.exists():
        raise FileNotFoundError("index.html not found in repository root")

    index_html = index_path.read_text(encoding="utf-8")

    capsules: list[dict[str, Any]] = extract_var_json(index_html, "CAPSULES", "[", "]")
    mqs: list[list[str]] = extract_var_json(index_html, "MQS", "[", "]")
    sec_map: dict[str, str] = extract_var_json(index_html, "SEC", "{", "}")
    bgr_map: dict[str, list[str]] = extract_var_json(index_html, "BGR", "{", "}")
    simg_map: dict[str, str] = extract_var_json(index_html, "SIMG", "{", "}")
    bimg_map: dict[str, str] = extract_var_json(index_html, "BIMG", "{", "}")
    ev_list: list[dict[str, Any]] = extract_var_json(index_html, "EV", "[", "]")
    evimg_map: dict[str, str] = extract_var_json(index_html, "EVIMG", "{", "}")
    bg_titles: dict[str, dict[str, str]] = extract_var_json(index_html, "BG", "{", "}")
    bgd_descs: dict[str, dict[str, str]] = extract_var_json(index_html, "BGD", "{", "}")
    ar_locale: dict[str, Any] = extract_ar_locale(index_html)

    ar_secs: dict[str, list[str]] = ar_locale["sec"]
    site_desc: str = ar_locale.get("tag", SITE_NAME)

    existing_dates = load_existing_sitemap_dates(root / "sitemap.xml")
    index_git_iso = git_last_commit_iso("index.html")
    today_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    fallback_iso = index_git_iso or today_iso

    sitemap_entries: list[tuple[str, str]] = [
        (SITE_URL, (index_git_iso or existing_dates.get(SITE_URL) or fallback_iso).strip())
    ]

    cap_by_n: dict[int, dict[str, Any]] = {int(c["n"]): c for c in capsules}
    caps_by_sec: dict[str, list[dict[str, Any]]] = {}
    for c in capsules:
        caps_by_sec.setdefault(c["c"], []).append(c)

    all_sec_links: list[tuple[str, str]] = [
        (ar_secs[sid][0], f"{BASE_PATH}section/{sid}/")
        for sid in sec_map
        if sid in ar_secs and sid != "heaven"
    ] + [(ar_secs.get("heaven", ["رسالة من السما"])[0], f"{BASE_PATH}heaven/")]

    generated_count = 0

    def register_page(rel_file: Path, url: str, content: str) -> None:
        nonlocal generated_count
        changed = write_if_changed(rel_file, content)
        generated_count += 1
        rel_str = rel_file.as_posix()
        if changed:
            # Content actually changed in this build -> use index.html commit timestamp or now
            lastmod = fallback_iso
        else:
            # Unchanged file -> keep existing sitemap date or git commit date
            lastmod = (
                existing_dates.get(url)
                or git_last_commit_iso(rel_str)
                or fallback_iso
            ).strip()
        sitemap_entries.append((url, lastmod))

    # 1. Capsules
    for idx, c in enumerate(capsules):
        n = int(c["n"])
        sec_id = c["c"]
        sec_title = ar_secs.get(sec_id, [sec_id, ""])[0]
        title = f"{c['h']} — {SITE_NAME}"
        desc = capsule_description(c)
        canonical_url = f"{SITE_URL}capsule/{n}/"
        sec_url = f"{SITE_URL}section/{sec_id}/"

        imgs = c.get("im") or []
        og_img = abs_asset_url(imgs[0] if imgs else simg_map.get(sec_id))

        crumbs_abs = [(SITE_NAME, SITE_URL), (sec_title, sec_url), (c["h"], canonical_url)]
        article_ld: dict[str, Any] = {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": c["h"],
            "description": desc,
            "url": canonical_url,
            "mainEntityOfPage": canonical_url,
            "inLanguage": "ar",
            "articleSection": sec_title,
            "image": og_img,
            "publisher": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL},
        }

        body_lines = capsule_body_lines(c)
        paragraphs = "".join(f"<p>{html_lib.escape(ln)}</p>" for ln in body_lines)
        sub_html = (
            f'<p class="seo-ref"><strong>{html_lib.escape(c["s"])}</strong></p>'
            if c.get("s")
            else ""
        )
        img_html = (
            f'<p><img src="{html_lib.escape(imgs[0], quote=True)}" '
            f'alt="{html_lib.escape(c["h"], quote=True)}" loading="lazy" '
            f'style="max-width:100%;height:auto;border-radius:12px"></p>'
            if imgs
            else ""
        )

        same_sec = caps_by_sec.get(sec_id, [])
        rel_links: list[tuple[str, str]] = [
            (f"قسم: {sec_title}", f"{BASE_PATH}section/{sec_id}/"),
            ("الصفحة الرئيسية", BASE_PATH),
        ]
        if idx > 0:
            prev_c = capsules[idx - 1]
            rel_links.append((f"السابق: {prev_c['h']}", f"{BASE_PATH}capsule/{prev_c['n']}/"))
        if idx + 1 < len(capsules):
            next_c = capsules[idx + 1]
            rel_links.append((f"التالي: {next_c['h']}", f"{BASE_PATH}capsule/{next_c['n']}/"))
        for rc in same_sec[:8]:
            if int(rc["n"]) != n:
                rel_links.append((rc["h"], f"{BASE_PATH}capsule/{rc['n']}/"))

        ssr_inner = (
            breadcrumb_nav(
                [
                    (SITE_NAME, BASE_PATH),
                    (sec_title, f"{BASE_PATH}section/{sec_id}/"),
                    (c["h"], f"{BASE_PATH}capsule/{n}/"),
                ]
            )
            + f"<h1>{html_lib.escape(c['h'])}</h1>"
            + sub_html
            + img_html
            + paragraphs
            + links_list("موضوعات ذات صلة", rel_links)
        )

        init_js = (
            f"if (typeof capRoute === 'function') capRoute({n}, '', 1);"
            "if (typeof closeR === 'function') {"
            "  var _origCloseR = closeR;"
            "  closeR = function(){"
            "    _origCloseR.apply(this, arguments);"
            f"    if (window.location.pathname !== '{BASE_PATH}') history.replaceState(null, '', '{BASE_PATH}#' + {json.dumps(sec_id)});"
            "  };"
            "}"
        )

        page_html = render_page(
            index_html,
            root=root,
            title=title,
            description=desc,
            canonical_url=canonical_url,
            og_type="article",
            og_image=og_img,
            og_image_alt=c["h"],
            json_ld_list=[article_ld, breadcrumb_ld(crumbs_abs)],
            ssr_html=wrap_ssr(ssr_inner),
            init_js=init_js,
        )
        register_page(root / "capsule" / str(n) / "index.html", canonical_url, page_html)

    # 2. Sections & Groups
    for sec_id in sec_map:
        if sec_id == "heaven":
            continue
        sec_info = ar_secs.get(sec_id, [sec_id, ""])
        sec_title, sec_desc = sec_info[0], (sec_info[1] if len(sec_info) > 1 else "")
        title = f"{sec_title} — {SITE_NAME}"
        desc = clean_desc(sec_desc or f"موضوعات وكبسولات قسم {sec_title} في موقع {SITE_NAME}")
        canonical_url = f"{SITE_URL}section/{sec_id}/"
        og_img = abs_asset_url(simg_map.get(sec_id))

        sec_caps = caps_by_sec.get(sec_id, [])
        crumbs_abs = [(SITE_NAME, SITE_URL), (sec_title, canonical_url)]
        col_ld: dict[str, Any] = {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": sec_title,
            "description": desc,
            "url": canonical_url,
            "inLanguage": "ar",
            "image": og_img,
        }

        cap_links = [(c["h"], f"{BASE_PATH}capsule/{c['n']}/") for c in sec_caps]
        extra_links: list[tuple[str, str]] = [("الصفحة الرئيسية", BASE_PATH)]
        if sec_id == "feasts":
            extra_links.extend((ev["n"][0], f"{BASE_PATH}occasion/{ev['id']}/") for ev in ev_list[:12])
        extra_links.extend(all_sec_links)

        ssr_inner = (
            breadcrumb_nav([(SITE_NAME, BASE_PATH), (sec_title, f"{BASE_PATH}section/{sec_id}/")])
            + f"<h1>{html_lib.escape(sec_title)}</h1>"
            + (f"<p>{html_lib.escape(sec_desc)}</p>" if sec_desc else "")
            + links_list(f"محتويات {sec_title}", cap_links)
            + links_list("أقسام الموقع", extra_links)
        )
        init_js = (
            f"history.replaceState(null, '', window.location.pathname + window.location.search + '#{sec_id}');"
            "if (typeof route === 'function') route();"
        )

        page_html = render_page(
            index_html,
            root=root,
            title=title,
            description=desc,
            canonical_url=canonical_url,
            og_type="website",
            og_image=og_img,
            og_image_alt=sec_title,
            json_ld_list=[col_ld, breadcrumb_ld(crumbs_abs)],
            ssr_html=wrap_ssr(ssr_inner),
            init_js=init_js,
        )
        register_page(root / "section" / sec_id / "index.html", canonical_url, page_html)

    ar_bg = bg_titles.get("ar", {})
    ar_bgd = bgd_descs.get("ar", {})
    for grp_id, child_secs in bgr_map.items():
        grp_title = ar_bg.get(grp_id, grp_id)
        grp_desc = ar_bgd.get(grp_id, "")
        title = f"{grp_title} — {SITE_NAME}"
        desc = clean_desc(grp_desc or f"مجموعة {grp_title} في موقع {SITE_NAME}")
        canonical_url = f"{SITE_URL}section/{grp_id}/"
        img_key = "history" if grp_id == "hist" else ("bible" if grp_id == "bib" else ("series" if grp_id == "ser" else "worship"))
        og_img = abs_asset_url(bimg_map.get(img_key) or simg_map.get(child_secs[0]))

        crumbs_abs = [(SITE_NAME, SITE_URL), (grp_title, canonical_url)]
        col_ld = {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": grp_title,
            "description": desc,
            "url": canonical_url,
            "inLanguage": "ar",
            "image": og_img,
        }
        sub_links = [(ar_secs.get(cs, [cs])[0], f"{BASE_PATH}section/{cs}/") for cs in child_secs]
        ssr_inner = (
            breadcrumb_nav([(SITE_NAME, BASE_PATH), (grp_title, f"{BASE_PATH}section/{grp_id}/")])
            + f"<h1>{html_lib.escape(grp_title)}</h1>"
            + (f"<p>{html_lib.escape(grp_desc)}</p>" if grp_desc else "")
            + links_list("الأقسام الفرعية", sub_links)
            + links_list("الصفحة الرئيسية والأقسام", [("الصفحة الرئيسية", BASE_PATH)] + all_sec_links)
        )
        init_js = (
            f"history.replaceState(null, '', window.location.pathname + window.location.search + '#{grp_id}');"
            "if (typeof route === 'function') route();"
        )
        page_html = render_page(
            index_html,
            root=root,
            title=title,
            description=desc,
            canonical_url=canonical_url,
            og_type="website",
            og_image=og_img,
            og_image_alt=grp_title,
            json_ld_list=[col_ld, breadcrumb_ld(crumbs_abs)],
            ssr_html=wrap_ssr(ssr_inner),
            init_js=init_js,
        )
        register_page(root / "section" / grp_id / "index.html", canonical_url, page_html)

    # 3. Church Occasions
    feasts_url = f"{SITE_URL}section/feasts/"
    feasts_title = ar_secs.get("feasts", ["أعياد وتقويم قبطي"])[0]
    for ev_idx, ev in enumerate(ev_list):
        ev_id = ev["id"]
        ev_name = ev["n"][0]
        ev_desc = ev.get("d", "")
        ev_cop = ev.get("cop", "")
        ev_sc = ev.get("sc", "")
        title = f"{ev_name} — {SITE_NAME}"
        desc = clean_desc(f"{ev_desc} ({ev_cop})".strip() if ev_cop else ev_desc or ev_name)
        canonical_url = f"{SITE_URL}occasion/{ev_id}/"
        ev_rel_img = evimg_map.get(ev_id)
        og_img = abs_asset_url(ev_rel_img or simg_map.get("feasts"))

        crumbs_abs = [(SITE_NAME, SITE_URL), (feasts_title, feasts_url), (ev_name, canonical_url)]
        art_ld = {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": ev_name,
            "description": desc,
            "url": canonical_url,
            "mainEntityOfPage": canonical_url,
            "inLanguage": "ar",
            "articleSection": feasts_title,
            "image": og_img,
            "publisher": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL},
        }
        ev_img_html = (
            f'<p><img src="{html_lib.escape(ev_rel_img, quote=True)}" '
            f'alt="{html_lib.escape(ev_name, quote=True)}" loading="lazy" '
            f'style="max-width:100%;height:auto;border-radius:12px"></p>'
            if ev_rel_img
            else ""
        )
        meta_bits = []
        if ev_cop:
            meta_bits.append(f"التقويم القبطي: {ev_cop}")
        if ev_sc:
            meta_bits.append(f"القراءة الإنجيلية: {ev_sc}")
        meta_html = f"<p><small>{html_lib.escape(' • '.join(meta_bits))}</small></p>" if meta_bits else ""

        rel_links: list[tuple[str, str]] = [(feasts_title, f"{BASE_PATH}section/feasts/"), ("الصفحة الرئيسية", BASE_PATH)]
        for cn in ev.get("caps") or []:
            c_obj = cap_by_n.get(int(cn))
            if c_obj:
                rel_links.append((c_obj["h"], f"{BASE_PATH}capsule/{c_obj['n']}/"))
        if ev_idx > 0:
            pe = ev_list[ev_idx - 1]
            rel_links.append((f"مناسبة أخرى: {pe['n'][0]}", f"{BASE_PATH}occasion/{pe['id']}/"))
        if ev_idx + 1 < len(ev_list):
            ne = ev_list[ev_idx + 1]
            rel_links.append((f"مناسبة أخرى: {ne['n'][0]}", f"{BASE_PATH}occasion/{ne['id']}/"))

        ssr_inner = (
            breadcrumb_nav(
                [(SITE_NAME, BASE_PATH), (feasts_title, f"{BASE_PATH}section/feasts/"), (ev_name, f"{BASE_PATH}occasion/{ev_id}/")]
            )
            + f"<h1>{html_lib.escape(ev_name)}</h1>"
            + meta_html
            + ev_img_html
            + f"<p>{html_lib.escape(ev_desc)}</p>"
            + links_list("روابط وموضوعات مرتبطة", rel_links)
        )
        init_js = (
            f"history.replaceState(null, '', window.location.pathname + window.location.search + '#arch-{ev_id}');"
            "if (typeof route === 'function') route();"
        )
        page_html = render_page(
            index_html,
            root=root,
            title=title,
            description=desc,
            canonical_url=canonical_url,
            og_type="article",
            og_image=og_img,
            og_image_alt=ev_name,
            json_ld_list=[art_ld, breadcrumb_ld(crumbs_abs)],
            ssr_html=wrap_ssr(ssr_inner),
            init_js=init_js,
        )
        register_page(root / "occasion" / ev_id / "index.html", canonical_url, page_html)

    # 4. Heaven
    heaven_info = ar_secs.get("heaven", ["رسالة من السما", "رسالة قصيرة من السما لليوم."])
    heaven_title = heaven_info[0]
    heaven_desc = clean_desc(f"{heaven_info[1]} ({len(mqs)} آية مختارة من الكتاب المقدس)".strip())
    heaven_url = f"{SITE_URL}heaven/"
    heaven_img = abs_asset_url(simg_map.get("heaven"))

    verses_html = "".join(
        f'<blockquote><p>{html_lib.escape(v[0])}</p><footer><strong>{html_lib.escape(v[1])}</strong></footer></blockquote>'
        for v in mqs
    )
    heaven_ld = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": heaven_title,
        "description": heaven_desc,
        "url": heaven_url,
        "inLanguage": "ar",
        "image": heaven_img,
    }
    ssr_heaven = (
        breadcrumb_nav([(SITE_NAME, BASE_PATH), (heaven_title, f"{BASE_PATH}heaven/")])
        + f"<h1>{html_lib.escape(heaven_title)}</h1>"
        + f"<p>{html_lib.escape(heaven_info[1] if len(heaven_info) > 1 else '')}</p>"
        + verses_html
        + links_list("أقسام الموقع", [("الصفحة الرئيسية", BASE_PATH)] + all_sec_links)
    )
    heaven_init_js = (
        "history.replaceState(null, '', window.location.pathname + window.location.search + '#heaven');"
        "if (typeof route === 'function') route();"
    )
    heaven_page = render_page(
        index_html,
        root=root,
        title=f"{heaven_title} — {SITE_NAME}",
        description=heaven_desc,
        canonical_url=heaven_url,
        og_type="website",
        og_image=heaven_img,
        og_image_alt=heaven_title,
        json_ld_list=[heaven_ld, breadcrumb_ld([(SITE_NAME, SITE_URL), (heaven_title, heaven_url)])],
        ssr_html=wrap_ssr(ssr_heaven),
        init_js=heaven_init_js,
    )
    register_page(root / "heaven" / "index.html", heaven_url, heaven_page)

    # 5. Privacy policy
    privacy_url = f"{SITE_URL}privacy/"
    privacy_title = f"سياسة الخصوصية — {SITE_NAME}"
    privacy_desc = "توضح سياسة الخصوصية البيانات التي تُحفظ محليًا في المتصفح، ووجود Google Tag Manager، وحدود ما يمكن تأكيده عن أدوات التتبع."
    privacy_crumbs = [(SITE_NAME, SITE_URL), ("سياسة الخصوصية", privacy_url)]
    privacy_ld = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": "سياسة الخصوصية",
        "description": privacy_desc,
        "url": privacy_url,
        "inLanguage": "ar",
        "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": SITE_URL},
    }
    privacy_inner = (
        breadcrumb_nav([(SITE_NAME, BASE_PATH), ("سياسة الخصوصية", f"{BASE_PATH}privacy/")])
        + "<h1>سياسة الخصوصية</h1>"
        + "<p>آخر تحديث: 9 ديسمبر 2026</p>"
        + "<h2>1. البيانات التي تُحفظ على جهازك</h2>"
        + "<p>قد يحفظ الموقع بعض تفضيلاتك ومحتواك داخل مساحة التخزين المحلية في المتصفح (localStorage)، مثل المفضلة، وملاحظات دفتر الرحلة، واختيارات المظهر واللغة، وبعض بيانات التقدم في الألعاب والاختبارات. تظل هذه البيانات مرتبطة بالمتصفح والجهاز المستخدم، وقد تُفقد عند مسح بيانات الموقع أو تغيير المتصفح أو الجهاز.</p>"
        + "<p>لا يوفر الموقع حاليًا حسابات مستخدمين أو مزامنة سحابية لدفتر الرحلة؛ ولا يظهر في كود التطبيق مسار يرسل ملاحظات الدفتر إلى خادم الموقع. لا يعني ذلك أن كل سكربت خارجي محمّل في الصفحة عاجز عن الوصول إلى بيانات المتصفح.</p>"
        + "<h2>2. أدوات الطرف الثالث والقياس</h2>"
        + "<p>يتضمن الموقع تحميل Google Tag Manager من نطاق Google. هذه أداة لإدارة وسوم وخدمات خارجية. لا يمكن من ملفات الموقع العامة وحدها معرفة جميع الوسوم أو الأحداث أو البيانات التي قد تجمعها حاوية GTM؛ إذ يعتمد ذلك على إعدادات الحاوية والخدمات المضافة إليها. لذلك لا نقدم وعدًا بعدم استخدام أدوات قياس أو تتبع قبل مراجعة إعدادات الحاوية نفسها.</p>"
        + "<p>كما يحمّل الموقع ملفات خطوط من Google Fonts. قد يتلقى مزود الخدمة طلبًا تقنيًا عند تحميل هذه الملفات وفق سياسة الخصوصية الخاصة به.</p>"
        + "<h2>3. الروابط الخارجية</h2>"
        + "<p>قد يحتوي الموقع على روابط لخدمات أو مواقع خارجية، مثل قنوات التواصل. عند فتحها، تخضع البيانات لسياسات الجهة الخارجية وشروطها، وليس لهذه الصفحة.</p>"
        + "<h2>4. التحكم في بياناتك</h2>"
        + "<p>يمكنك إدارة البيانات المحلية من إعدادات المتصفح ومسح بيانات الموقع. انتبه إلى أن ذلك قد يحذف المفضلة والملاحظات والتقدم المحفوظ على هذا الجهاز. كما يمكنك استخدام إعدادات المتصفح للتحكم في ملفات تعريف الارتباط وأذونات المواقع، بحسب الإمكانات المتاحة في متصفحك.</p>"
        + "<h2>5. تحديث السياسة</h2>"
        + "<p>قد تتغير هذه السياسة إذا تغيرت وظائف الموقع أو خدمات الطرف الثالث. سنحدّث تاريخ هذه الصفحة عند إجراء تعديل جوهري.</p>"
        + "<p><a href=\"/Coptic-Orthodox/\">العودة إلى الصفحة الرئيسية</a></p>"
    )
    privacy_page = render_page(
        index_html,
        root=root,
        title=privacy_title,
        description=privacy_desc,
        canonical_url=privacy_url,
        og_type="website",
        og_image=DEFAULT_OG_IMAGE,
        og_image_alt=SITE_NAME,
        json_ld_list=[privacy_ld, breadcrumb_ld(privacy_crumbs)],
        ssr_html=wrap_ssr(privacy_inner),
        init_js="document.getElementById('hero')?.setAttribute('hidden', ''); document.getElementById('homeView')?.setAttribute('hidden', '');",
        hide_ssr=False,
    )
    register_page(root / "privacy" / "index.html", privacy_url, privacy_page)

    build_synaxarium_pages(root, register_page)

    # 5. sitemap.xml
    sm_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for loc, lastmod in sitemap_entries:
        sm_lines.append("  <url>")
        sm_lines.append(f"    <loc>{html_lib.escape(loc)}</loc>")
        sm_lines.append(f"    <lastmod>{html_lib.escape(lastmod)}</lastmod>")
        sm_lines.append("  </url>")
    sm_lines.append("</urlset>\n")
    write_if_changed(root / "sitemap.xml", "\n".join(sm_lines))

    # 6. robots.txt
    robots_txt = (
        "User-agent: *\n"
        "Allow: /\n\n"
        f"Sitemap: {SITE_URL}sitemap.xml\n"
    )
    write_if_changed(root / "robots.txt", robots_txt)

    print(
        f"Generated/verified {generated_count} HTML pages, "
        f"{len(sitemap_entries)} sitemap URLs, and robots.txt."
    )


if __name__ == "__main__":
    main()
