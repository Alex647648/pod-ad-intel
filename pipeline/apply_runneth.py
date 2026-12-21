"""Stage 2b (after match): attach Motion Inspo Library creatives to rows and add the brand's other Motion cards.

1. Parse every data/raw/*/runneth/*.json, merge cards into data/normalized/runneth_items.json keyed by
   Meta ad_archive_id (cards drop off the "20 most recent" list over time, so we keep history).
2. Rows from Motion (来源链接 = runneth.com/library/...) are tied to a card through config/runneth_map.yaml
   (manually verified / auto); unmapped Motion rows are auto-aligned only on a unique, high-scoring hit.
   Media is filled only where the row has none, so AdManage media always wins.
3. Cards of the brand's own page that no row uses are added as new unlabeled rows (来源库 = Motion(Runneth)),
   except cards whose write-up names another advertiser or an unrelated product.
Idempotent: re-running yields the same ads.csv.
"""
import csv, json, math, re, collections, sys
import yaml
from common import *
import parse_runneth

MAP_F = ROOT / "config" / "runneth_map.yaml"
ITEMS_F = NORM / "runneth_items.json"
FOREIGN = ["storyworth", "chatbooks", "dear sam", "uncommon goods", "omgyeshduh", "lulu,", "brand lulu", "weighted blanket", "art exhibition"]
STOP = set("the a an and or of to for in on with your you our we is it this that be are as at by from my me i her his she he they them their its was were has have had not but so just all up out if what when how who can will more get one new".split())
FMT = {"video": ("视频", "视频"), "image": ("图片", "图片"), "carousel": ("轮播", "轮播"), "dpa": ("目录", "目录·动态商品"), "dco": ("视频", "动态创意")}
ZH = {"视频": "video", "图片": "image", "轮播": "carousel", "目录": "dpa"}


def toks(s): return [w for w in re.findall(r"[a-z0-9']+", (s or "").lower()) if len(w) > 2 and w not in STOP]


def section(text, name):
    m = re.search(r"# " + name + r"\s*\n(.+?)(?:\n #|\Z)", text, re.S)
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""


def merge_items():
    items = json.load(open(ITEMS_F, encoding="utf-8")) if ITEMS_F.exists() else {}
    for day in sorted(p.name for p in RAW.iterdir() if (p / "runneth").exists()):
        for url, lst in parse_runneth.main(day).items():
            slug = url.rstrip("/").split("/")[-1]
            brand = next((b["name"] for b in CONFIG["brands"] if b.get("runneth_slug") == slug), slug)
            for it in lst:
                if not it["ad_archive_id"]: continue
                old = items.get(it["ad_archive_id"], {})
                it.update(brand=brand, url=url.rstrip("/"), first_seen=old.get("first_seen", day), last_seen=day)
                items[it["ad_archive_id"]] = it
    save_json(ITEMS_F, items)
    return items


def short_hook(summary):
    """'This ad promotes X as a Father's Day gift. ...' -> 'X as a Father's Day gift'"""
    if not summary: return "—"
    t = summary.split(". ")[0].rstrip(".")
    t = re.sub(r"^(This|The|A|An)\s+(brief\s+|short\s+|simple,?\s+[\w-]+\s+)?(image\s+|video\s+|photo\s+|gallery\s+|lifestyle image\s+)?ad(\s+(by|for|from)\s+[\w&' ]+?)?\s+(promotes|showcases|features|highlights|uses|is for|shows|announces|compares|demonstrates)\s+", "", t, flags=re.I)
    t = re.sub(r"^(A|An)\s+", "", t)
    return (t[:1].upper() + t[1:])[:90]


def auto_align(row, cands):
    """Return (card, score) only for a unique strong hit; else (None, 0)."""
    q = " ".join(x for x in (row["标题或钩子"], row["关键台词"], row["文案摘录（原文）"]) if x and x not in ("—", "无"))
    qt = set(toks(q))
    if not qt or not cands: return None, 0
    df = collections.Counter(w for c in cands for w in set(toks(c["text"])))
    n = len(cands) + 1; den = sum(math.log(n / (1 + df[w])) for w in qt) or 1
    sc = sorted(((sum(math.log(n / (1 + df[w])) for w in qt & set(toks(c["text"]))) / den
                  + (0.15 if ZH.get(row["形式大类"]) == c["fmt"] else 0), i) for i, c in enumerate(cands)), reverse=True)
    best = sc[0][0]; second = sc[1][0] if len(sc) > 1 else 0
    return (cands[sc[0][1]], best) if best >= 0.9 and best - second >= 0.25 else (None, 0)


def main():
    items = merge_items()
    mp = (yaml.safe_load(open(MAP_F, encoding="utf-8")) or {}).get("map", {}) if MAP_F.exists() else {}
    f = ENR / "ads.csv"; rows = list(csv.DictReader(open(f, encoding="utf-8")))
    cols = list(rows[0].keys())
    for c in ("媒体来源", "Motion卡片"):
        if c not in cols: cols.append(c)
    by_brand = collections.defaultdict(list)
    for it in items.values(): by_brand[it["brand"]].append(it)
    used = set(); stats = collections.Counter()
    for r in rows:
        r.setdefault("媒体来源", ""); r.setdefault("Motion卡片", "")
        src = r.get("缩略图原址", "") + " " + r.get("视频原址", "")
        if src.strip() and not r["媒体来源"]:
            r["媒体来源"] = "Meta快照" if "fbcdn" in src else ("AdManage缓存" if ("admanage" in src or "adscan" in src) else "")
        if "runneth.com" not in r.get("来源链接", ""): continue
        ent = mp.get(r["ad_key"]); card = None; conf = ""
        if ent and ent.get("id") in items: card, conf = items[ent["id"]], ent.get("conf", "auto")
        elif r.get("Motion卡片") in items: card, conf = items[r["Motion卡片"]], "auto"
        else:
            cands = [c for c in by_brand.get(r["品牌"], []) if c["ad_archive_id"] not in used]
            card, s = auto_align(r, cands); conf = "auto" if card else ""
        if not card: stats["motion_unmatched"] += 1; continue
        used.add(card["ad_archive_id"]); r["Motion卡片"] = card["ad_archive_id"]
        if not (r.get("缩略图原址") or r.get("视频原址")):
            r["视频原址"] = card["video"]; r["缩略图原址"] = card["image"]
            r["媒体来源"] = {"manual": "Motion卡片·人工核对", "auto": "Motion卡片·自动对齐", "medium": "Motion卡片·近似"}.get(conf, "Motion卡片")
            stats["motion_filled_" + conf] += 1
        if not r.get("Meta广告库"): r["Meta广告库"] = f"https://www.facebook.com/ads/library/?id={card['ad_archive_id']}"
        if r.get("是否在投", "") in ("", "—"): r["是否在投"] = "是" if card["active"] else "否"
        big = FMT.get(card["fmt"], (None,))[0]
        if big and r.get("形式大类") != big and conf in ("manual", "auto"): r["形式大类"] = big
    # new rows for the brand's other cards
    existing = {r.get("Motion卡片") for r in rows}
    ids = [int(m.group(1)) for r in rows for m in [re.match(r"ad(\d+)$", r.get("id", ""))] if m]
    nxt = max(ids or [0]) + 1
    domain = {b["name"]: b.get("domain", "") for b in CONFIG["brands"]}
    cat = {b["name"]: b.get("category", "") for b in CONFIG["brands"]}
    for aid, c in sorted(items.items(), key=lambda kv: (kv[1]["brand"], kv[1]["pos"])):
        if aid in used or aid in existing: continue
        low = c["text"].lower()
        if any(w in low for w in FOREIGN): stats["skipped_foreign"] += 1; continue
        big, form = FMT.get(c["fmt"], ("其他", c["fmt"]))
        summary = section(c["text"], "Ad summary")
        hook = section(c["text"], "Hooks"); hook = re.sub(r"^(Headline|Hook|Text overlay)\s*:\s*", "", hook)[:90]
        story = "; ".join(re.findall(r"\d\d:\d\d–\d\d:\d\d\s*(?:\d\d:\d\d-\d\d:\d\d\s*)?([^\n]{10,120})", c["text"])[:3])
        cta = section(c["text"], "Call to action")
        r = {k: "" for k in cols}
        r.update({"品牌": c["brand"], "品类": cat.get(c["brand"], ""), "来源库": "Motion(Runneth)", "素材形式": form + ("·" + "/".join(c["tags"][:2]) if c["tags"] else ""),
                  "形式大类": big, "标题或钩子": hook if hook and "object Object" not in hook else short_hook(summary),
                  "文案摘录（原文）": "—", "画面或故事线": (story or summary)[:300], "关键台词": "—", "CTA": "无" if (not cta or cta.lower().startswith("none")) else cta[:60],
                  "投放天数": ("在投" if c["active"] else "已停") + (f"，{c['variants']} 个变体" if c["variants"] > 1 else ""), "天数数值": "",
                  "落地页": domain.get(c["brand"], ""), "心理机制": "未标注", "来源链接": c["url"], "id": f"ad{nxt:03d}",
                  "缩略图原址": c["image"], "视频原址": c["video"], "Meta广告库": f"https://www.facebook.com/ads/library/?id={aid}",
                  "是否在投": "是" if c["active"] else "否", "ad_key": f"{c['brand']}|m{aid}", "首次出现": c["first_seen"], "最近出现": c["last_seen"],
                  "标注来源": "Motion 卡片（未标注）", "媒体来源": "Motion卡片·品牌页新增", "Motion卡片": aid,
                  "落地页URL": "https://" + domain.get(c["brand"], "") if domain.get(c["brand"]) else "", "链接类型": "品牌主页（未匹配到单条）" if domain.get(c["brand"]) else ""})
        rows.append(r); used.add(aid); nxt += 1; stats["new_rows"] += 1
    with open(f, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
    print("runneth cards", len(items), dict(stats), "rows", len(rows))


if __name__ == "__main__": main()
