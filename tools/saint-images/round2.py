#!/usr/bin/env python3
"""Second pass: looser matching for saints that still have no image."""
import html, json, os, re, urllib.parse
import collect as c

OUT = "saint-images/04-second"
BAD = re.compile(r"AI art|Gallery Images", re.I)
BANNER = re.compile(r"Pope (Athanasius III|Abraham|Mark VIII|Gabriel VI)")

def main():
    first = json.load(open(c.OUT + "/report.json", encoding="utf-8"))["results"]
    todo = [x for x in first if not x["images"] or BANNER.search(x["images"][0]["label"])]
    os.makedirs(OUT, exist_ok=True)
    cache, results = {}, []
    def load(url):
        if url not in cache:
            try: cache[url] = c.page(url)
            except Exception as e: cache[url] = None; print(url, e)
        return cache[url]
    for x in todo:
        name, found = c.words(x["name"]), []
        day = load(c.BASE + "%02d-Keyahk.html" % x["day"])
        if day and name:
            links = sorted((l for l in day.links if c.ours(l[0]) and name & c.words(l[1])),
                           key=lambda l: -len(name & c.words(l[1])))
            for p in [day] + [load(u) for u in list(dict.fromkeys(l[0] for l in links))[:3]]:
                for src, label in (p.images if p else []):
                    if c.ours(src) and not c.SITE.search(src) and not BAD.search(label) \
                       and name & c.words(label) and src not in [f["source"] for f in found]:
                        found.append({"source": src, "label": label, "page": p.url,
                                      "score": len(name & c.words(label))})
        found = sorted(found, key=lambda f: -f["score"])[:2]
        for n, f in enumerate(found, 1):
            ext = os.path.splitext(urllib.parse.urlparse(f["source"]).path)[1].lower()
            if ext not in (".jpg", ".jpeg", ".png", ".gif", ".webp"): continue
            fn = "%02d-%s-%d%s" % (x["day"], re.sub(r"\W+", "", x["recordKey"])[:40], n, ext)
            try:
                data = c.get(f["source"])
                with open(os.path.join(OUT, fn), "wb") as h: h.write(data)
                f["file"] = fn
            except Exception as e:
                print(f["source"], e)
        results.append(dict(x, images=[f for f in found if "file" in f]))
    with open(OUT + "/report.json", "w", encoding="utf-8") as h:
        json.dump({"results": results}, h, ensure_ascii=False, indent=1)
    with open(OUT + "/review.md", "w", encoding="utf-8") as h:
        for x in results:
            h.write("## %d كيهك — %s\n\n" % (x["day"], x["name"]))
            for f in x["images"]:
                h.write('<img src="%s" width="220">\n\n%s\n\n[المصدر](%s)\n\n' % (f["file"], html.escape(f["label"]), f["page"]))
    print(len(todo), "checked;", sum(bool(x["images"]) for x in results), "with candidates")

if __name__ == "__main__":
    main()
