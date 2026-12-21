"""Stage 4: build site/ from templates/dashboard.html + enriched/normalized tables. Also archives a dated copy under site/<RUN_DATE>/."""
import hashlib, csv, json, shutil
from common import *

SITE = ROOT / "site"

def read(name, folder):
    f = folder / f"{name}.csv"
    return list(csv.DictReader(open(f, encoding="utf-8"))) if f.exists() else []

def main():
    include_videos = CONFIG["site"].get("include_videos", False)
    ads = read("ads", ENR)
    (SITE / "media").mkdir(parents=True, exist_ok=True)
    for r in ads:
        for col in ("缩略图", "视频"):
            p = r.get(col, "")
            if p.startswith("media/"):
                src = MEDIA / p[len("media/"):]
                if src.exists() and (col == "缩略图" or include_videos):
                    dst = SITE / "media" / src.name
                    if not dst.exists(): shutil.copy(src, dst)
                    r[col] = "media/" + src.name
                else:
                    r[col] = r.get("视频原址", "") if col == "视频" else r.get("缩略图原址", "")
            elif not p:
                r[col] = r.get("视频原址", "") if col == "视频" else r.get("缩略图原址", "")
        r["媒体"] = "有" if (r["缩略图"] or r["视频"]) else "无"
    data = {"ads": ads, "generated": RUN_DATE}
    for n in ("brands", "monthly", "headlines", "landing", "regions", "ages"): data[n] = read(n, NORM)
    json.dump(data, open(SITE / "data.json", "w", encoding="utf-8"), ensure_ascii=False)
    html = open(ROOT / "templates" / "dashboard.html", encoding="utf-8").read().replace("数据截至 2026-12-20", f"数据截至 {RUN_DATE}")
    open(SITE / "index.html", "w", encoding="utf-8").write(html)
    sw = open(ROOT / "templates" / "sw.js", encoding="utf-8").read().replace("__VER__", RUN_DATE + "-" + hashlib.sha1(html.encode()).hexdigest()[:8])
    open(SITE / "sw.js", "w", encoding="utf-8").write(sw)
    # weekly snapshot of the data (not media) + history table
    hist = ENR / "history" / f"ads_{RUN_DATE}.csv"
    if not hist.exists(): shutil.copy(ENR / "ads.csv", hist)
    arch = SITE / RUN_DATE; arch.mkdir(exist_ok=True)
    open(arch / "index.html", "w", encoding="utf-8").write(html.replace('fetch(\'data.json\')', 'fetch(\'data.json\')').replace("media/", "../media/"))
    json.dump(data, open(arch / "data.json", "w", encoding="utf-8"), ensure_ascii=False)
    print("site built:", len(ads), "ads,", sum(1 for r in ads if r['媒体'] == '有'), "with media")

if __name__ == "__main__": main()
