"""Shared helpers: paths, config, Firecrawl client, run date."""
import os, json, yaml, time, hashlib, datetime, pathlib, requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load(open(ROOT / "config" / "brands.yaml", encoding="utf-8"))
TAXONOMY = yaml.safe_load(open(ROOT / "config" / "taxonomy.yaml", encoding="utf-8"))
RUN_DATE = os.environ.get("RUN_DATE", datetime.date.today().isoformat())[:10]
RAW = ROOT / "data" / "raw"; NORM = ROOT / "data" / "normalized"; ENR = ROOT / "data" / "enriched"; MEDIA = ROOT / "data" / "media"
for p in (RAW, NORM, ENR, ENR / "history", MEDIA / "thumbs", MEDIA / "videos"): p.mkdir(parents=True, exist_ok=True)

BRANDS = [b for b in CONFIG["brands"] if b.get("admanage_slug") or b.get("domain")]

def sha256(path):
    h = hashlib.sha256(); h.update(open(path, "rb").read()); return h.hexdigest()

def save_json(path, obj):
    path = pathlib.Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    json.dump(obj, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

class Firecrawl:
    """Minimal Firecrawl v2 client: scrape (markdown/rawHtml) and Alexandria provider calls."""
    BASE = "https://api.firecrawl.dev/v2"
    def __init__(self, key=None):
        self.key = key or os.environ.get("FIRECRAWL_API_KEY")
        if not self.key: raise SystemExit("FIRECRAWL_API_KEY missing")
        self.s = requests.Session(); self.s.headers["Authorization"] = f"Bearer {self.key}"
    def scrape(self, url, formats=("markdown",), retries=3):
        for i in range(retries):
            r = self.s.post(f"{self.BASE}/scrape", json={"url": url, "formats": list(formats), "onlyMainContent": False}, timeout=120)
            if r.status_code == 200: return r.json().get("data", {})
            time.sleep(2 * (i + 1))
        r.raise_for_status()
    def alexandria(self, provider, capability, options, retries=3):
        body = {"alexandria": {"provider": provider, "capability": capability, "options": options}}
        for i in range(retries):
            r = self.s.post(f"{self.BASE}/scrape", json=body, timeout=120)
            if r.status_code == 200:
                d = r.json().get("data", {}).get("alexandria") or []
                return (d[0] if d else {}).get("data") or {}
            if r.status_code == 204: return {}
            time.sleep(2 * (i + 1))
        r.raise_for_status()
