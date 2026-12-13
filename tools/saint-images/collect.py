#!/usr/bin/env python3
"""Collect candidate saint images from St-Takla day pages for manual review."""
import html, json, os, re, sys, time, urllib.parse, urllib.request
from html.parser import HTMLParser

MONTH, FOLDER = 4, "04-Keyahk"
BASE = "https://st-takla.org/Full-Free-Coptic-Books/Synaxarium-or-Synaxarion/%s/" % FOLDER
OUT = "saint-images/%02d" % MONTH
SKIP = {"القديس","القديسه","القديسين","الشهيد","الشهداء","شهيد","استشهاد","نياحه","تذكار","الانبا","انبا","البابا","عيد","اسقف","بطريرك","الراهب","العظيم","الاسكندري","قديس"}
SITE = re.compile(r"(logo|banner|button|icon|arrow|facebook|twitter|youtube|spacer|header|footer)", re.I)

def words(text):
    text = re.sub(r"[\u064b-\u065f\u0640]", "", text)
    text = re.sub("[أإآ]", "ا", text).replace("ى", "ي").replace("ة", "ه")
    return {w for w in re.findall(r"[\u0621-\u064a]+", text) if len(w) > 2 and w not in SKIP}

class Page(HTMLParser):
    def __init__(self, url):
        super().__init__(); self.url=url; self.images=[]; self.links=[]; self.href=None; self.text=""
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "img" and a.get("src"):
            label = " ".join(filter(None, [a.get("alt"), a.get("title")]))
            self.images.append((urllib.parse.urljoin(self.url, a["src"]), label))
        if tag == "a" and a.get("href"):
            self.href = urllib.parse.urljoin(self.url, a["href"]); self.text = ""
    def handle_data(self, data):
        if self.href: self.text += data
    def handle_endtag(self, tag):
        if tag == "a" and self.href:
            self.links.append((self.href, self.text)); self.href = None

def get(url):
    url = urllib.parse.quote(url, safe=":/?&=%#")
    req = urllib.request.Request(url, headers={"User-Agent": "ChapterJourney-image-review"})
    with urllib.request.urlopen(req, timeout=40) as r:
        data = r.read(8_000_001)
    time.sleep(1)
    if len(data) > 8_000_000: raise ValueError("too large")
    return data

def page(url):
    raw = get(url)
    enc = "utf-8" if re.search(rb"charset=[\"']?utf-8", raw[:3000], re.I) else "cp1256"
    p = Page(url); p.feed(raw.decode(enc, "replace")); return p

def ours(url):
    return urllib.parse.urlparse(url).hostname in ("st-takla.org", "www.st-takla.org")

def main():
    records = json.load(open("data/saints/calendar/index.json", encoding="utf-8"))["records"]
    saints = [r for r in records if r["copticDate"]["monthIndex"] == MONTH and r["classification"] == "saint"
              and not re.search("كنيس|تكريس", r["name"])]
    os.makedirs(OUT, exist_ok=True)
    days, stories, saved, results, errors = {}, {}, {}, [], []
    for r in saints:
        day, name = r["copticDate"]["day"], words(r["name"])
        url = BASE + "%02d-Keyahk.html" % day
        if day not in days:
            try:
                days[day] = page(url)
            except Exception as e:
                days[day] = None; errors.append("%s: %s" % (url, e))
        found = []
        if days[day] and name:
            need = min(2, len(name))
            pages = [days[day]]
            for link, text in days[day].links:
                if ours(link) and len(name & words(text)) >= need:
                    try:
                        if link not in stories: stories[link] = page(link)
                        pages.append(stories[link])
                    except Exception as e:
                        errors.append("%s: %s" % (link, e))
                    break
            for p in pages:
                for src, label in p.images:
                    if ours(src) and not SITE.search(src) and len(name & words(label)) >= need \
                       and src not in [f["source"] for f in found]:
                        found.append({"source": src, "label": label, "page": p.url})
        for n, f in enumerate(found[:3], 1):
            try:
                if f["source"] not in saved:
                    ext = os.path.splitext(urllib.parse.urlparse(f["source"]).path)[1].lower()
                    if ext not in (".jpg", ".jpeg", ".png", ".gif", ".webp"): continue
                    fn = "%02d-%s-%d%s" % (day, re.sub(r"\W+", "", r["recordKey"])[:40], n, ext)
                    data = get(f["source"])
                    with open(os.path.join(OUT, fn), "wb") as h: h.write(data)
                    saved[f["source"]] = fn
                f["file"] = saved[f["source"]]
            except Exception as e:
                errors.append("%s: %s" % (f["source"], e))
        results.append({"recordKey": r["recordKey"], "day": day, "name": r["name"],
                        "status": "review", "images": [f for f in found[:3] if "file" in f]})
    json.dump({"month": MONTH, "results": results, "errors": errors},
              open(OUT + "/report.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(OUT + "/review.md", "w", encoding="utf-8") as h:
        h.write("# مراجعة صور كيهك\n\n")
        for x in results:
            h.write("## %d كيهك — %s\n\n" % (x["day"], x["name"]))
            for f in x["images"]:
                h.write('<img src="%s" width="220">\n\n%s\n\n[المصدر](%s)\n\n' % (f["file"], html.escape(f["label"]), f["page"]))
            if not x["images"]: h.write("لا توجد صورة مؤكدة.\n\n")
    print(len(saints), "saints;", sum(bool(x["images"]) for x in results), "with candidates;", len(errors), "errors")
    if errors: print("\n".join(errors[:20]))
    if days and not any(days.values()): sys.exit("no day page could be read")

if __name__ == "__main__":
    main()
