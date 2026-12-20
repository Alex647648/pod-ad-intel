"""Stage 1b: Meta Ad Library via Adyntel (Firecrawl Alexandria). First page 30 ads, later pages 10, sorted by impressions.
Writes data/raw/<RUN_DATE>/meta/<brand>.json with all pages merged."""
import json, sys
from common import *

def main():
    fc = Firecrawl(); out = RAW / RUN_DATE / "meta"; out.mkdir(parents=True, exist_ok=True)
    pages = int(CONFIG["limits"]["meta_pages_per_brand"])
    for b in BRANDS:
        f = out / (b["name"].replace("/", "_") + ".json")
        if f.exists(): continue
        opts = {"country_code": "ALL", "active_status": "all"}
        if b.get("meta_page_id"): opts["facebook_url"] = f"https://www.facebook.com/{b['meta_page_id']}"
        elif b.get("domain"): opts["company_domain"] = b["domain"]
        else: continue
        ads, token, meta = [], None, {}
        for i in range(pages):
            o = dict(opts)
            if token: o["continuation_token"] = token
            try: d = fc.alexandria("adyntel", "meta-ads/library/advertiser", o)
            except Exception as e: print("FAIL", b["name"], i, e, file=sys.stderr); break
            if not d: break
            res = d.get("results") or []
            ads += [a for g in res for a in (g if isinstance(g, list) else [g])]
            meta = {k: d.get(k) for k in ("page_id", "number_of_ads", "unique_landing_pages")}
            token = d.get("continuation_token")
            if not token or d.get("is_result_complete"): break
        seen = {}
        for a in ads: seen.setdefault(a.get("ad_archive_id"), a)
        save_json(f, {"brand": b["name"], "meta": meta, "ads": list(seen.values())}); print("ok", b["name"], len(seen))

if __name__ == "__main__": main()
