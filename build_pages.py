#!/usr/bin/env python3
"""
build_pages.py — يولّد صفحة حقيقية (بدون #) لكل كبسولة، ويحدّث sitemap.xml.

الفكرة: كل صفحة capsule/<رقم>/index.html هي "باب":
  - جوجل يقرأ منها العنوان والوصف والنص الكامل.
  - الزائر العادي: أول ما يفتحها تحمّل الموقع الحقيقي (index.html) وتفتح الكبسولة فيه،
    فيشوف الموقع بكل تصميمه، مش صفحة منفصلة.

لا يعدّل index.html ولا أي نص. النص بيتقرأ من index.html زي ما هو.
"""
import html, json, os, re, sys, unicodedata
from datetime import datetime, timezone

SITE = "https://thechapterjourney1.github.io/Coptic-Orthodox/"
BASE = "/Coptic-Orthodox/"
ROOT = os.path.dirname(os.path.abspath(__file__))


def load_capsules():
    s = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    i = s.find("const CAPSULES=")
    j = s.find("];\nconst SIMG", i)
    if i < 0 or j < 0:
        sys.exit("ما لقيتش بيانات الكبسولات في index.html")
    return json.loads(s[i + len("const CAPSULES="): j + 1])


def esc_text(t):
    """نفس عرض الموقع: *نص* غامق، والروابط تتحول لروابط. من غير تغيير في الحروف."""
    out = []
    for line in t.split("\n"):
        e = html.escape(line)
        e = re.sub(r"\*([^*\n]+)\*", r"<strong>\1</strong>", e)
        e = re.sub(
            r"(https?://[^\s<]+?)([.,،)]*)(?=\s|<|$)",
            lambda m: '<a href="%s" rel="noopener">%s</a>%s' % (m.group(1), m.group(1), m.group(2)),
            e,
        )
        out.append(e)
    return "\n".join(out)


def clean(x):
    x = re.sub(r"https?://\S+", "", x)
    x = "".join(c for c in x if unicodedata.category(c) not in ("So", "Sk", "Cf", "Mn"))
    x = re.sub(r"[\u064B-\u0652\u0640]", "", x)
    return re.sub(r"\s+", " ", re.sub(r"[*_~]", "", x)).strip()


def describe(c):
    for line in c["t"].split("\n"):
        raw = re.sub(r"[\u064B-\u0652\u0640]", "", line)
        if "كبسولة" in raw:
            continue
        d = clean(line)
        if len(d) >= 30:
            return d if len(d) <= 155 else d[:155].rsplit(" ", 1)[0] + "…"
    return clean(c["h"]) or "رحلة الإصحاح"


PAGE = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | رحلة الإصحاح</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<meta name="robots" content="index,follow,max-image-preview:large">
<meta name="theme-color" content="#0B1624">
<meta property="og:type" content="article">
<meta property="og:site_name" content="رحلة الإصحاح">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:locale" content="ar_AR">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{img}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{img}">
<link rel="icon" type="image/png" href="{base}assets/img/favicon.png">
<script type="application/ld+json">{ld}</script>
<style>html{{background:#0B1624}}body{{margin:0;background:#0B1624;color:#F2EBDA;font:17px/1.9 system-ui,sans-serif}}main{{max-width:720px;margin:0 auto;padding:22px}}</style>
<script>
(function(){{var home="{base}",go=home+"#cap-{n}";
fetch(home+"index.html").then(function(r){{if(!r.ok)throw 0;return r.text()}}).then(function(t){{
history.replaceState(null,"",go);document.open();document.write(t);document.close()}}).catch(function(){{location.replace(go)}})}})();
</script>
</head>
<body>
<main>
<article>
<h1>{title}</h1>
{imgs}<div style="white-space:pre-wrap">{body}</div>
<p><a href="{base}#cap-{n}">افتح الكبسولة في الموقع</a></p>
</article>
</main>
</body>
</html>
"""


def build(c):
    n = c["n"]
    url = "%scapsule/%d/" % (SITE, n)
    img = SITE + c["im"][0] if c.get("im") else SITE + "assets/og-image.png"
    ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": c["h"],
            "inLanguage": "ar",
            "mainEntityOfPage": url,
            "image": img,
            "publisher": {"@type": "Organization", "name": "رحلة الإصحاح", "url": SITE},
        },
        ensure_ascii=False,
    ).replace("</", "<\\/")
    alt = "" if c.get("c") == "answers" else html.escape(c["h"], quote=True)
    imgs = "".join('<img src="%s%s" alt="%s" style="max-width:100%%">\n' % (BASE, u, alt) for u in c.get("im", []))
    return PAGE.format(
        title=html.escape(c["h"]), desc=html.escape(describe(c), quote=True), url=url, img=img,
        base=BASE, n=n, ld=ld, imgs=imgs, body=esc_text(c["t"]),
    )


def main():
    caps = load_capsules()
    n_ok = 0
    for c in caps:
        d = os.path.join(ROOT, "capsule", str(c["n"]))
        os.makedirs(d, exist_ok=True)
        new = build(c)
        p = os.path.join(d, "index.html")
        old = open(p, encoding="utf-8").read() if os.path.exists(p) else None
        if old != new:
            open(p, "w", encoding="utf-8").write(new)
        n_ok += 1
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    rows = [SITE] + ["%scapsule/%d/" % (SITE, c["n"]) for c in sorted(caps, key=lambda x: x["n"])]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    sm += "".join("<url><loc>%s</loc><lastmod>%s</lastmod></url>\n" % (u, today) for u in rows) + "</urlset>\n"
    open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8").write(sm)
    print("تم توليد %d صفحة + sitemap.xml (%d رابط)" % (n_ok, len(rows)))


if __name__ == "__main__":
    main()
