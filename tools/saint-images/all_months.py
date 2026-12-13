#!/usr/bin/env python3
"""Candidate saint images for every month, for manual review."""
import json, os, re, urllib.parse
import collect as c

ROOT = "saint-images/all"
FOLDERS = ["01-Toot","02-Babah","03-Hatoor","04-Keyahk","05-Topah","06-Amsheer","07-Baramhat",
           "08-Bermodah","09-Bashans","10-Bawoonah","11-Abeeb","12-Mesraa","13-Nasea"]
HOME = "https://st-takla.org/Full-Free-Coptic-Books/Synaxarium-or-Synaxarion/"
BAD = re.compile(r"AI art|Gallery Images|Divider", re.I)
EXT = (".jpg", ".jpeg", ".png", ".gif", ".webp")

def main():
    records = json.load(open("data/saints/calendar/index.json", encoding="utf-8"))["records"]
    cache = {}
    def load(url):
        if url not in cache:
            try: cache[url] = c.page(url)
            except Exception as e: cache[url] = None; print(url, e, flush=True)
        return cache[url]
    for month, folder in enumerate(FOLDERS, 1):
        if month == 4: continue
        out = "%s/%02d" % (ROOT, month); os.makedirs(out, exist_ok=True)
        saints = [r for r in records if r["copticDate"]["monthIndex"] == month and r["classification"] == "saint"
                  and not re.search("كنيس|تكريس", r["name"])]
        results, saved = [], {}
        for r in saints:
            day, name, found = r["copticDate"]["day"], c.words(r["name"]), []
            first = load("%s%s/%02d-%s.html" % (HOME, folder, day, folder[3:]))
            if first and name:
                links = sorted((l for l in first.links if c.ours(l[0]) and name & c.words(l[1])),
                               key=lambda l: -len(name & c.words(l[1])))
                for p in [first] + [load(u) for u in list(dict.fromkeys(l[0] for l in links))[:2]]:
                    for src, label in (p.images if p else []):
                        score = len(name & c.words(label))
                        if score and c.ours(src) and not c.SITE.search(src) and not BAD.search(label) \
                           and src not in [f["source"] for f in found]:
                            found.append({"source": src, "label": label, "page": p.url,
                                          "match": "strong" if score >= min(2, len(name)) else "weak",
                                          "score": score})
            keep = []
            for f in sorted(found, key=lambda f: -f["score"])[:2]:
                ext = os.path.splitext(urllib.parse.urlparse(f["source"]).path)[1].lower()
                if ext not in EXT: continue
                try:
                    if f["source"] not in saved:
                        data = c.get(f["source"])
                        fn = "%02d-%03d%s" % (day, len(saved) + 1, ext)
                        with open(os.path.join(out, fn), "wb") as h: h.write(data)
                        saved[f["source"]] = fn
                    keep.append(dict(f, file=saved[f["source"]]))
                except Exception as e:
                    print(f["source"], e, flush=True)
            results.append({"recordKey": r["recordKey"], "day": day, "name": r["name"], "images": keep})
        with open(out + "/report.json", "w", encoding="utf-8") as h:
            json.dump({"month": month, "results": results}, h, ensure_ascii=False, indent=1)
        print(folder, len(saints), "saints;", sum(bool(x["images"]) for x in results), "with candidates", flush=True)

if __name__ == "__main__":
    main()
