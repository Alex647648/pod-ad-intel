"""Stage 3a: merge AdManage ads into enriched/ads.csv (keyed by brand + creative_id or copy hash),
match to Meta Ad Library records for landing URL / dates / platforms, keep previous annotations."""
import json, csv, re, difflib, ast, hashlib, collections
from common import *

COLS = ["品牌","品类","来源库","素材形式","标题或钩子","文案摘录（原文）","画面或故事线","关键台词","CTA","投放天数","落地页","钩子类型","心理机制","可复用点","来源链接","id","形式大类","天数数值","缩略图","视频","原始广告页","媒体","缩略图原址","视频原址","落地页URL","Meta广告库","投放平台","开始日期","结束日期","是否在投","链接类型","ad_key","首次出现","最近出现","标注置信度","标注来源","媒体来源","Motion卡片"]
FMT = {"Video": ("视频", "视频"), "Image": ("图片", "图片"), "Dynamic": ("目录", "目录·动态商品"), "Catalog": ("目录", "目录"), "Carousel": ("轮播", "轮播")}
norm = lambda s: re.sub(r'[^0-9a-z\u4e00-\u9fff]+', '', (s or '').lower())

def ad_key(brand, admanage_url, copy):
    """Stable key: brand + AdManage ad id (unique per ad); otherwise brand + hash of the first 120 normalized chars of the copy."""
    m = re.search(r'/ad/(\d+)', admanage_url or "")
    return f"{brand}|a{m.group(1)}" if m else f"{brand}|h{hashlib.sha1(norm(copy)[:120].encode()).hexdigest()[:12]}"

def days_of(status):
    m = re.match(r'^\s*([\d,]+)', status or ""); v = m.group(1).replace(",", "") if m else ""
    return "" if (re.match(r'^20\d\d$', v) and re.match(r'^\s*20\d\d(\D|$)', status)) else v

def creative_of(r):
    m = re.search(r'/(\d+)(?:-thumb)?(?:-\d)?\.(?:webp|mp4)', (r.get("缩略图原址") or r.get("视频原址") or ""))
    return m.group(1) if m else ""

def load_prev():
    f = ENR / "ads.csv"
    if not f.exists(): return {}
    out = {}
    for r in csv.DictReader(open(f, encoding="utf-8")):
        k = r.get("ad_key") or f"{r['品牌']}|legacy-{r.get('id') or len(out)}"   # legacy rows keep their own identity
        out[k] = r
    return out

def url_index(prev):
    """AdManage ad url -> existing key (annotated rows first), so a re-fetched ad lands on its existing row."""
    idx = {}
    for k, r in sorted(prev.items(), key=lambda kv: (kv[1].get("心理机制") or "未标注") == "未标注"):
        u = r.get("原始广告页", "")
        if u and u not in idx: idx[u] = k
    return idx

def meta_body(a):
    b = a.get("snapshot", {}).get("body")
    if isinstance(b, str) and b.startswith("{"):
        try: b = ast.literal_eval(b).get("text")
        except Exception: pass
    return (b.get("text") if isinstance(b, dict) else b) or ""

def meta_media(a):
    """(thumb_url, video_url) from a Meta Ad Library snapshot: videos > images > first card."""
    s = a.get("snapshot", {}) or {}
    for v in (s.get("videos") or []):
        if v.get("video_hd_url") or v.get("video_sd_url"): return v.get("video_preview_image_url") or "", v.get("video_hd_url") or v.get("video_sd_url") or ""
    for im in (s.get("images") or []):
        if im.get("original_image_url") or im.get("resized_image_url"): return im.get("original_image_url") or im.get("resized_image_url"), ""
    for c in (s.get("cards") or []):
        if c.get("video_hd_url") or c.get("video_sd_url"): return c.get("video_preview_image_url") or "", c.get("video_hd_url") or c.get("video_sd_url")
        if c.get("original_image_url") or c.get("resized_image_url"): return c.get("original_image_url") or c.get("resized_image_url"), ""
    return "", ""

def meta_link(a):
    u = a.get("snapshot", {}).get("link_url") or ""
    return u if isinstance(u, str) and u.startswith("http") else ""

def main():
    prev = load_prev(); byurl = url_index(prev); doms = {b["name"]: b.get("domain", "") for b in CONFIG["brands"]}
    admanage = json.load(open(NORM / "admanage_ads.json", encoding="utf-8"))
    meta = {}
    src = RAW / RUN_DATE / "meta"
    if src.exists():
        for f in src.glob("*.json"):
            d = json.load(open(f, encoding="utf-8")); meta[d["brand"]] = d["ads"]
    byid = {a["ad_archive_id"]: a for l in meta.values() for a in l}
    idx = {b: [(norm(meta_body(a))[:90], norm(a["snapshot"].get("title") or "")[:60], a) for a in l] for b, l in meta.items()}
    rows = {k: dict(v) for k, v in prev.items()}
    for k in rows: rows[k].setdefault("首次出现", RUN_DATE); rows[k]["ad_key"] = k
    for m in admanage:
        k = byurl.get(m["admanage"]) or ad_key(m["brand"], m["admanage"], m["copy"]); big, form = FMT.get(m["fmt"], ("其他", m["fmt"]))
        r = rows.get(k) or {c: "" for c in COLS}
        st = (m["days"] + " 天仍在投" if m["days"] else ("投放于 " + m["ran"] if m["ran"] else "—")) + ("，Winner" if m["winner"] else "") + (f"，{m['variants']} 个变体" if m["variants"] != "1" else "")
        r.update({"品牌": m["brand"], "来源库": r.get("来源库") or "AdManage", "素材形式": r.get("素材形式") or form, "形式大类": r.get("形式大类") or big,
                  "标题或钩子": r.get("标题或钩子") or m["headline"] or m["copy"][:60], "文案摘录（原文）": r.get("文案摘录（原文）") or m["copy"], "CTA": r.get("CTA") or m["cta"] or "无",
                  "投放天数": st, "天数数值": days_of(st), "落地页": r.get("落地页") or m["domain"], "来源链接": f"https://admanage.ai/ad-library/{m['slug']}", "原始广告页": m["admanage"],
                  "缩略图原址": m["thumb"] or r.get("缩略图原址", ""), "视频原址": m["video"] or r.get("视频原址", ""), "心理机制": r.get("心理机制") or "未标注", "ad_key": k, "最近出现": RUN_DATE})
        r.setdefault("首次出现", RUN_DATE); rows[k] = r
    hit = 0
    for r in rows.values():
        if r.get("链接类型") == "单条广告落地页" and r.get("落地页URL"): continue
        best, bs = None, 0
        mm = re.search(r'/(\d+)(?:-thumb)?(?:-\d)?\.(?:webp|mp4)', r.get("缩略图原址") or r.get("视频原址") or "")
        if mm and mm.group(1) in byid: best, bs = byid[mm.group(1)], 1.0
        else:
            c = norm(r["文案摘录（原文）"])[:90]; t = norm(r["标题或钩子"])[:60]
            for nb, nt, a in idx.get(r["品牌"], []):
                sc = max(difflib.SequenceMatcher(None, c, nb).ratio() if c and nb else 0, difflib.SequenceMatcher(None, t, nt).ratio() if t and nt and len(t) > 12 else 0)
                if sc > bs: bs, best = sc, a
        if best and bs >= 0.6:
            hit += 1
            r.update({"落地页URL": meta_link(best), "Meta广告库": best.get("url") or f"https://www.facebook.com/ads/library/?id={best['ad_archive_id']}",
                      "投放平台": "/".join(p.title() for p in (best.get("publisher_platform") or [])), "开始日期": (best.get("start_date_string") or "")[:10],
                      "结束日期": (best.get("end_date_string") or "")[:10], "是否在投": "是" if best.get("is_active") else "否", "链接类型": "单条广告落地页" if meta_link(best) else ""})
        if not r.get("落地页URL"):
            dom = doms.get(r["品牌"], ""); m1 = re.search(r'https?://[\w\.-]+/[\w\-/\.\?=&%]+', r["文案摘录（原文）"] or "")
            if m1: r["落地页URL"], r["链接类型"] = m1.group(0).rstrip('.)'), "文案内链接"
            elif dom: r["落地页URL"], r["链接类型"] = "https://" + dom, "品牌主页（未匹配到单条）"
    # media fallback: rows without AdManage media but matched to a Meta record get the snapshot's preview/video (signed CDN urls, refreshed weekly)
    filled = 0
    for r in rows.values():
        if r.get("缩略图原址") or r.get("视频原址"): continue
        mid = re.search(r'id=(\d+)', r.get("Meta广告库") or "")
        if mid and mid.group(1) in byid:
            mt, mv = meta_media(byid[mid.group(1)])
            if mt or mv: r["缩略图原址"], r["视频原址"], r["媒体来源"] = mt, mv, "Meta快照"; filled += 1
    print("meta media fallback", filled)
    out = sorted(rows.values(), key=lambda r: (r["品牌"], -(int(r["天数数值"]) if r.get("天数数值") else 0)))
    used_ids = [int(m.group(1)) for r in out for m in [re.match(r"ad(\d+)$", r.get("id") or "")] if m]; nxt = max(used_ids or [0]) + 1
    for r in out:
        if not r.get("id"): r["id"] = f"ad{nxt:03d}"; nxt += 1
    with open(ENR / "ads.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore"); w.writeheader(); w.writerows(out)
    print("rows", len(out), "meta matched this run", hit)

if __name__ == "__main__": main()
