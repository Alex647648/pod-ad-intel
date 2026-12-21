"""Parse Motion / Runneth library pages (runneth.com/library/<slug>) into per-ad gallery items.

Each <article class="gallery-item"> carries one cached creative on motionswipefile.blob.core.windows.net
(<video><source src=...mp4> or <img src=...jpg>), the path segment after swipe-file-source-link/ is the
Meta ad archive id, plus format/variants/active badge, format tags and an AI write-up (summary, storyline,
text overlays) that we use to align Motion rows (which were written from the same write-ups).
"""
import html as H, json, re, sys
from pathlib import Path

ITEM = re.compile(r'<article class="gallery-item">(.*?)</article>', re.S)
TAG = re.compile(r'<[^>]+>')


def text_of(fragment):
    t = re.sub(r'<(br|/p|/li|/h\d|/div)[^>]*>', '\n', fragment)
    t = H.unescape(TAG.sub(' ', t))
    t = re.sub(r'[ \t]+', ' ', t)
    return re.sub(r'\n\s*\n+', '\n', t).strip()


def parse_items(raw):
    out = []
    for i, m in enumerate(ITEM.finditer(raw), 1):
        b = m.group(1)
        vids = re.findall(r'<source[^>]+src="([^"]+\.mp4)"', b)
        imgs = re.findall(r'<img[^>]+src="(https://motionswipefile[^"]+/swipe-file-source-link/[^"]+)"', b)
        src = (vids or imgs or [""])[0]
        aid = re.search(r'swipe-file-source-link/(\d+)/', src)
        meta = text_of((re.search(r'<p class="gallery-meta">(.*?)</p>', b, re.S) or [None, ""])[1]) if '<p class="gallery-meta">' in b else ""
        fmt = re.search(r'\b(video|image|carousel|dpa|dco)\b', meta)
        var = re.search(r'(\d+) variants?', meta)
        tags = [H.unescape(TAG.sub('', t)).replace('↗', '').strip() for t in re.findall(r'<a class="tag-pill[^"]*"[^>]*>(.*?)</a>', b, re.S)]
        body = text_of(b)
        out.append(dict(pos=i, ad_archive_id=aid.group(1) if aid else "", video=vids[0] if vids else "", image=imgs[0] if imgs else "",
                        active="Active" in meta, fmt=fmt.group(1) if fmt else "", variants=int(var.group(1)) if var else 1, tags=tags, text=body))
    return out


def main(day):
    src = Path(__file__).resolve().parents[1] / "data" / "raw" / day / "runneth"
    res = {}
    for f in sorted(src.glob("*.json")):
        d = json.load(open(f, encoding="utf-8"))
        res[d["url"].rstrip("/")] = parse_items(d["rawHtml"])
    return res


if __name__ == "__main__":
    r = main(sys.argv[1] if len(sys.argv) > 1 else "2026-12-21")
    for u, items in r.items():
        print(u.split("/")[-1], len(items), "media", sum(1 for x in items if x["video"] or x["image"]), "ids", sum(1 for x in items if x["ad_archive_id"]))
