"""Stage 3b: download new thumbnails/videos (allowed hosts only), dedupe by sha256, write data/media/index.json.
Video-only rows (Motion cards, some Meta snapshots) get a poster frame extracted with ffmpeg when available,
so cards show a picture before playback. Failed downloads are retried on the next run."""
import csv, json, hashlib, requests, shutil, subprocess, sys, tempfile, urllib.parse
from common import *


def host_ok(u):
    m = CONFIG["media"]; host = urllib.parse.urlparse(u).hostname or ""
    return host in set(m["allowed_hosts"]) | set(m.get("extra_hosts", [])) or any(host.endswith(s) for s in m.get("allowed_suffixes", []))


def local_name(u, sub):
    if "ad-thumb/480/" in u:
        name = u.split("ad-thumb/480/")[-1].replace("/", "_")
        return name if len(name) < 120 else hashlib.sha1(name.encode()).hexdigest()[:16] + "." + name.rsplit(".", 1)[-1]
    path = urllib.parse.urlparse(u).path; ext = path.rsplit(".", 1)[-1].lower() if "." in path.rsplit("/", 1)[-1] else ""
    ext = ext if ext in ("jpg", "jpeg", "png", "webp", "mp4") else ("mp4" if sub == "videos" else "jpg")
    return hashlib.sha1(u.split("?")[0].encode()).hexdigest()[:16] + "." + ext


def poster(video_src, dst):
    """Grab one frame ~0.6s in (falls back to the first frame), scaled to 480px wide. Returns True on success."""
    ff = shutil.which("ffmpeg")
    if not ff: return False
    for ss in ("0.6", "0"):
        try:
            subprocess.run([ff, "-y", "-loglevel", "error", "-ss", ss, "-i", str(video_src), "-frames:v", "1", "-vf", "scale=480:-2", "-q:v", "4", str(dst)],
                           check=True, timeout=90)
            if dst.exists() and dst.stat().st_size > 1000: return True
        except Exception:
            pass
    return False


def main():
    dl_video = CONFIG["media"].get("download_videos", True)
    idxf = MEDIA / "index.json"; index = json.load(open(idxf)) if idxf.exists() else {}
    budget = CONFIG["limits"]["media_max_mb_per_run"] * 1024 * 1024; used = 0
    rows = list(csv.DictReader(open(ENR / "ads.csv", encoding="utf-8")))
    stop = False
    for r in rows:
        if stop: break
        for col, sub in (("缩略图原址", "thumbs"), ("视频原址", "videos")):
            u = r.get(col, "")
            if not u.startswith("http") or index.get(u, {}).get("path") or (sub == "videos" and not dl_video): continue
            if not host_ok(u): index[u] = {"error": "host not allowed"}; continue
            name = local_name(u, sub); dst = MEDIA / sub / name
            try:
                resp = requests.get(u, timeout=120); resp.raise_for_status()
                if used + len(resp.content) > budget: print("budget reached", file=sys.stderr); stop = True; break
                dst.write_bytes(resp.content); used += len(resp.content)
                index[u] = {"path": f"{sub}/{name}", "sha256": hashlib.sha256(resp.content).hexdigest(), "bytes": len(resp.content), "fetched": RUN_DATE}
            except Exception as e:
                index[u] = {"error": str(e)[:120], "fetched": RUN_DATE}
    # poster frames for rows that have a video but no thumbnail
    made = 0
    for r in rows:
        v = r.get("视频原址", "")
        if not v.startswith("http") or r.get("缩略图原址") or index.get(v + "#poster", {}).get("path"): continue
        src = MEDIA / index[v]["path"] if index.get(v, {}).get("path") else (v if host_ok(v) else None)
        if not src: continue
        name = hashlib.sha1(v.split("?")[0].encode()).hexdigest()[:16] + "-poster.jpg"; dst = MEDIA / "thumbs" / name
        if poster(src, dst):
            index[v + "#poster"] = {"path": f"thumbs/{name}", "sha256": sha256(dst), "bytes": dst.stat().st_size, "fetched": RUN_DATE}; made += 1
    for r in rows:
        t = index.get(r.get("缩略图原址", ""), {}).get("path", "") or index.get(r.get("视频原址", "") + "#poster", {}).get("path", "")
        r["缩略图"] = "media/" + t if t else ""
        v = index.get(r.get("视频原址", ""), {}).get("path", "")
        r["视频"] = "media/" + v if v else ""
        r["媒体"] = "有" if (r["缩略图"] or r["视频"] or r.get("缩略图原址") or r.get("视频原址")) else "无"
    with open(ENR / "ads.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    save_json(idxf, index)
    print("media files", sum(1 for v in index.values() if v.get("path")), "posters made", made, "downloaded MB", used // 1048576,
          "errors", sum(1 for v in index.values() if v.get("error")))


if __name__ == "__main__": main()
