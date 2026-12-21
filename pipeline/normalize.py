"""Stage 2: parse raw AdManage pages into normalized tables.
Outputs data/normalized/{brands,regions,ages,monthly,headlines,landing,copy}.csv and admanage_ads.json."""
import json, re, csv, html as H, sys
from common import *
from parse_admanage import parse as parse_brand_html

FMT = {"Video": ("视频", "视频"), "Image": ("图片", "图片"), "Dynamic": ("目录", "目录·动态商品"), "Catalog": ("目录", "目录"), "Carousel": ("轮播", "轮播")}

def parse_ads(md, brand, slug):
    pat = re.compile(r'\n(\d\d)\. ([^\n]*?)\n\s+\[(.*?)\]\((https://admanage\.ai/ad/\d+)\)\n\s+([A-Za-z ]+?) · ([^\n]+)', re.S)
    out = []
    for m in pat.finditer(md):
        n, status, body, link, fmt, dom = m.groups()
        th = re.search(r'thumbnail2\.admanage\.ai/ad-thumb/\d+/(\d+|google)/([\w-]+)\.webp', body)
        th_any = re.search(r'https://thumbnail2\.admanage\.ai/ad-thumb/\d+/([\w\-/\.]+?\.(?:webp|jpg|jpeg|png))', body)
        lines = [l.strip().strip("\\") for l in body.split("\n")]
        lines = [l for l in lines if l and not l.startswith("![") and l != "Preview unavailable"]
        copy = lines[0] if lines else ""; tail = lines[1:]
        headline = tail[-2] if len(tail) >= 3 else ""; cta = re.sub(r'^(Video|Image|Carousel|Dynamic|Catalog)', '', tail[-1]) if tail else ""
        page, tid = (th.group(1), th.group(2)) if th else ("", "")
        cid = tid.replace("-thumb", "")
        days = re.search(r'(\d+)d live', status); ran = re.search(r'Ran ([A-Za-z]{3} \d{4})', status); var = re.search(r'×(\d+) variants', status)
        out.append(dict(brand=brand, slug=slug, rank=int(n), status=status, days=days.group(1) if days else "", ran=ran.group(1) if ran else "",
            variants=var.group(1) if var else "1", winner="Winner" in status, fmt=fmt.strip(), domain=dom.strip(), copy=copy, headline=headline, cta=cta,
            thumb=f"https://thumbnail2.admanage.ai/ad-thumb/480/{page}/{tid}.webp" if th else (th_any.group(0) if th_any else ""), video=f"https://files.adscan.ai/{page}/{cid}.mp4" if (th and tid.endswith("-thumb") and page != "google") else "",
            creative_id=cid, page_id=page, admanage=link))
    return out

def parse_stats_md(md, meta, s):
    t = md + " " + str(meta.get("description", "")) + " " + str(meta.get("title", ""))
    num = lambda x: int(x.replace(",", ""))
    m = re.search(r'has run ([\d,]+) [^.]*? ads since ([A-Za-z]{3} \d{4}), and ([\d,]+) are live', t)
    if m: s["total"], s["since"], s["live"] = num(m.group(1)), m.group(2), num(m.group(3))
    else:
        m = re.search(r'running ([\d,]+) active [^(]*\(([\d,]+) total', t)
        if m: s["live"], s["total"] = num(m.group(1)), num(m.group(2))
    for k, rx in (("video_pct", r'(\d+)% video'), ("image_pct", r'(\d+)% image'), ("carousel_pct", r'(\d+)% carousel')):
        m = re.search(rx, t); s[k] = int(m.group(1)) if m else s.get(k)
    m = re.search(r'Est\. reach([\d\.]+[KM]?)', md); s["reach"] = m.group(1) if m else s.get("reach")
    m = re.search(r'Top market(\S+ [A-Z]{2})(\d+)%', md)
    if m: s["top_market"], s["top_market_pct"] = m.group(1), int(m.group(2))
    m = re.search(r'send traffic to ([\w\.\-]+)\.', md); s["domain"] = m.group(1) if m else s.get("domain")
    hl = re.search(r'ad headlines.*?\n\n(\|.*?)\n\n', md, re.S)
    if hl: s["headlines"] = [(a.strip(), num(b), int(c)) for a, b, c in re.findall(r'\| (.*?) \| ([\d,]+) \| (\d+)d \|', hl.group(1))]
    cp = re.search(r'Longest-running .*? ad copy\n\n(\|.*?)\n\n', md, re.S)
    if cp: s["top_copy"] = [(a.strip(), num(b), int(c)) for a, b, c in re.findall(r'\| (.*?) \| ([\d,]+) \| (\d+)d \|', cp.group(1))]
    lp = re.search(r'landing pages\n\n(.*?)\n\n## ', md, re.S)
    if lp: s["landing"] = re.findall(r'\d\d\. (\S+?)(?:Product Page|Landing Page|Collection|Home Page|Collection Page|Blog|Other|[A-Za-z ]+?)\n\s+([\d,]+) ads · (\d+)%', lp.group(1))
    mo = re.search(r'new ads per month\n\n.*?\n\n((?:- .*\n?)+)', md, re.S)
    if mo: s["monthly"] = re.findall(r'- ([A-Z][a-z]{2} \d{4})([\d,]+)', mo.group(1))
    return s

def write_csv(name, rows):
    if not rows: return
    with open(NORM / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

def main():
    src = RAW / RUN_DATE / "admanage"
    files = sorted(src.glob("*.json")) if src.exists() else []
    if not files: print("no raw admanage pages for", RUN_DATE, file=sys.stderr); return
    cats = {b["name"]: b.get("category", "") for b in CONFIG["brands"]}
    ads, stats = [], {}
    for f in files:
        if f.name.startswith("ad_"): continue
        d = json.load(open(f, encoding="utf-8"))
        ads += parse_ads(d["markdown"], d["brand"], d["slug"])
        s = parse_brand_html(d["rawHtml"], d["brand"]) if d.get("rawHtml") else {"brand": d["brand"]}
        stats[d["brand"]] = parse_stats_md(d["markdown"], d.get("metadata", {}), s)
    # single-ad pages: video url + thumb
    fix = {}
    for f in src.glob("ad_*.json"):
        d = json.load(open(f, encoding="utf-8")); vid = ""
        for j in (d.get("metadata", {}).get("jsonLd") or []):
            if isinstance(j, dict) and j.get("@type") == "VideoObject": vid = j.get("contentUrl", "")
        th = re.search(r'https://thumbnail2\.admanage\.ai/ad-thumb/\d+/([\w\-/\.]+?\.(?:webp|jpg|jpeg|png))', d["markdown"])
        fix[d["url"]] = (vid, th.group(0) if th else "")
    for a in ads:
        v, t = fix.get(a["admanage"], ("", ""))
        a["video"] = a["video"] or v; a["thumb"] = a["thumb"] or t
    save_json(NORM / "admanage_ads.json", ads); save_json(NORM / "brand_stats.json", stats)
    B, R, A, M, Hh, L, C = [], [], [], [], [], [], []
    rn = lambda s: int(float(s[:-1]) * {"K": 1e3, "M": 1e6}[s[-1]]) if s and s[-1] in "KM" else (int(float(s)) if s else "")
    for b, s in stats.items():
        g = s.get("gender") or {}; ages = s.get("ages") or []; cs = s.get("countries") or []
        us = next((p for n, p in cs if n == "United States"), 0); uk = next((p for n, p in cs if n == "United Kingdom"), 0)
        B.append({"品牌": b, "品类": cats.get(b, ""), "落地域名": s.get("domain", ""), "在投广告数": s.get("live"), "累计广告数": s.get("total"), "投放起始": s.get("since", ""),
            "Meta估算触达": s.get("reach", ""), "触达数值": rn(s.get("reach", "")), "视频占比": s.get("video_pct"), "图片占比": s.get("image_pct"), "轮播占比": s.get("carousel_pct") or 0,
            "最长投放天数": s.get("longest_days"), "主要市场": (s.get("top_market", "").split(" ")[-1] if s.get("top_market") else (cs[0][0] if cs else "")),
            "主要市场占比": s.get("top_market_pct") or (cs[0][1] if cs else ""), "美国占比": us, "英国占比": uk, "其他市场占比": max(0, 100 - us - uk) if cs else "",
            "女性占比": g.get("Women", ""), "男性占比": g.get("Men", ""), "主力年龄段": ages[0][0] if ages else "", "主力年龄段占比": ages[0][1] if ages else "",
            "近12月新增广告": sum(int(n.replace(",", "")) for _, n in (s.get("monthly") or [])), "来源": "https://admanage.ai/ad-library/", "数据日期": RUN_DATE})
        R += [{"品牌": b, "国家": n, "触达占比": p, "数据日期": RUN_DATE} for n, p in cs]
        A += [{"品牌": b, "年龄段": n, "触达占比": p, "数据日期": RUN_DATE} for n, p in ages]
        M += [{"品牌": b, "月份": mth, "新增广告数": int(n.replace(",", ""))} for mth, n in (s.get("monthly") or [])]
        Hh += [{"品牌": b, "标题": h, "使用广告数": n, "最长投放天数": dd} for h, n, dd in (s.get("headlines") or [])]
        L += [{"品牌": b, "落地页": u, "广告数": int(n.replace(",", "")), "占比": int(p)} for u, n, p in (s.get("landing") or [])]
        C += [{"品牌": b, "文案": c, "使用广告数": n, "最长投放天数": dd} for c, n, dd in (s.get("top_copy") or [])]
    for name, rows in (("brands", B), ("regions", R), ("ages", A), ("monthly", M), ("headlines", Hh), ("landing", L), ("copy", C)): write_csv(name, rows)
    print("brands", len(B), "ads", len(ads))

if __name__ == "__main__": main()
