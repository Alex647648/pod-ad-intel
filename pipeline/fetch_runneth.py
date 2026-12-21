"""Stage 1c: fetch Motion Inspo Library brand pages (runneth.com/library/<runneth_slug>) as rawHtml.
Each page lists the brand's 20 most recent Meta ads with a cached creative (mp4/jpg) and an AI write-up.
Writes data/raw/<RUN_DATE>/runneth/<slug>.json. Idempotent."""
import sys
from common import *


def main():
    fc = Firecrawl(); out = RAW / RUN_DATE / "runneth"; out.mkdir(parents=True, exist_ok=True)
    for b in CONFIG["brands"]:
        slug = b.get("runneth_slug")
        if not slug: continue
        f = out / f"{slug}.json"
        if f.exists(): continue
        url = f"https://runneth.com/library/{slug}"
        try:
            d = fc.scrape(url, ("rawHtml",))
            save_json(f, {"brand": b["name"], "url": url, "slug": slug, "rawHtml": d.get("rawHtml", ""), "metadata": d.get("metadata", {})})
            print("ok", slug)
        except Exception as e:
            print("FAIL", slug, e, file=sys.stderr)


if __name__ == "__main__": main()
