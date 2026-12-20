"""Stage 1a: fetch AdManage brand pages (markdown + rawHtml) and single-ad pages for new creatives.
Writes data/raw/<RUN_DATE>/admanage/<slug>.json and ad_<id>.json. Idempotent: existing files are skipped."""
import json, re, sys
from common import *

def main():
    fc = Firecrawl(); out = RAW / RUN_DATE / "admanage"; out.mkdir(parents=True, exist_ok=True)
    for b in BRANDS:
        slug = b.get("admanage_slug")
        if not slug: continue
        f = out / f"{slug}.json"
        if f.exists(): continue
        try:
            d = fc.scrape(f"https://admanage.ai/ad-library/{slug}", ("markdown", "rawHtml"))
            save_json(f, {"brand": b["name"], "slug": slug, "markdown": d.get("markdown", ""), "rawHtml": d.get("rawHtml", ""), "metadata": d.get("metadata", {})})
            print("ok", slug)
        except Exception as e:
            print("FAIL", slug, e, file=sys.stderr)
    # single-ad pages: only for creatives without a known video/thumb (see normalize output of previous week)
    known = {}
    prev = ENR / "ads.csv"
    if prev.exists():
        import csv
        for r in csv.DictReader(open(prev, encoding="utf-8")):
            if r.get("原始广告页"): known[r["原始广告页"]] = bool(r.get("视频原址") or r.get("缩略图原址"))
    todo = []
    for f in out.glob("*.json"):
        if f.name.startswith("ad_"): continue
        md = json.load(open(f, encoding="utf-8"))["markdown"]
        for m in re.finditer(r'\]\((https://admanage\.ai/ad/(\d+))\)', md):
            url, aid = m.groups()
            if known.get(url) is None and "thumbnail2.admanage.ai" not in md[max(0, m.start() - 1500):m.start()]:
                todo.append((url, aid))
    for url, aid in dict.fromkeys(todo):
        f = out / f"ad_{aid}.json"
        if f.exists(): continue
        try:
            d = fc.scrape(url, ("markdown",)); save_json(f, {"url": url, "markdown": d.get("markdown", ""), "metadata": d.get("metadata", {})})
        except Exception as e:
            print("FAIL ad", url, e, file=sys.stderr)

if __name__ == "__main__": main()
