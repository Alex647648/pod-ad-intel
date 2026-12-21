"""Stage 3b: download new thumbnails/videos (allowed hosts only), dedupe by sha256, write data/media/index.json."""
import csv, json, hashlib, requests, sys, urllib.parse
from common import *

def main():
    allowed = set(CONFIG["media"]["allowed_hosts"]); dl_video = CONFIG["media"].get("download_videos", True)
    idxf = MEDIA / "index.json"; index = json.load(open(idxf)) if idxf.exists() else {}
    budget = CONFIG["limits"]["media_max_mb_per_run"] * 1024 * 1024; used = 0
    rows = list(csv.DictReader(open(ENR / "ads.csv", encoding="utf-8")))
    for r in rows:
        for col, sub in (("缩略图原址", "thumbs"), ("视频原址", "videos")):
            u = r.get(col, "")
            if not u.startswith("http") or index.get(u, {}).get("path") or (sub == "videos" and not dl_video): continue
            host = urllib.parse.urlparse(u).hostname or ""
            if host not in allowed and not any(host.endswith(suf) for suf in CONFIG["media"].get("allowed_suffixes", [])): index[u] = {"error": "host not allowed"}; continue
            if "ad-thumb/480/" in u: name = u.split("ad-thumb/480/")[-1].replace("/", "_"); name = name if len(name) < 120 else hashlib.sha1(name.encode()).hexdigest()[:16] + "." + name.rsplit(".", 1)[-1]
            else: name = hashlib.sha1(u.split("?")[0].encode()).hexdigest()[:16] + (".mp4" if sub == "videos" else ".jpg")
            dst = MEDIA / sub / name
            try:
                resp = requests.get(u, timeout=120); resp.raise_for_status()
                if used + len(resp.content) > budget: print("budget reached", file=sys.stderr); break
                dst.write_bytes(resp.content); used += len(resp.content)
                index[u] = {"path": f"{sub}/{name}", "sha256": hashlib.sha256(resp.content).hexdigest(), "bytes": len(resp.content), "fetched": RUN_DATE}
            except Exception as e:
                index[u] = {"error": str(e)[:120], "fetched": RUN_DATE}
    for r in rows:
        r["缩略图"] = index.get(r.get("缩略图原址", ""), {}).get("path", "") and "media/" + index[r["缩略图原址"]]["path"]
        r["视频"] = index.get(r.get("视频原址", ""), {}).get("path", "") and "media/" + index[r["视频原址"]]["path"]
        r["媒体"] = "有" if (r["缩略图"] or r["视频"]) else "无"
    with open(ENR / "ads.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    save_json(idxf, index); print("media files", sum(1 for v in index.values() if v.get("path")), "downloaded MB", used // 1048576)

if __name__ == "__main__": main()
