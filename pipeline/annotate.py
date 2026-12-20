"""Stage 3c: label new ads (心理机制 / 钩子类型 / 可复用点) with Claude, using config/taxonomy.yaml.
Only rows whose 心理机制 is empty or 未标注 are sent. Low-confidence rows are copied to data/enriched/review.csv."""
import csv, json, os, sys
from common import *

PROMPT = """你是广告素材分析师。给定一条 Meta 广告（品牌、品类、文案、标题、画面描述），从下面的分类体系中选择：
主心理机制（必须是 mechanisms 里的 name 之一）、次机制（可空）、钩子类型（hook_types 之一或"其他"）、可复用点（一句话，≤20字）、置信度 0-1。
只输出 JSON：{"心理机制":"","次机制":"","钩子类型":"","可复用点":"","置信度":0.0}
分类体系：
%s
"""

def main():
    key = os.environ.get("ANTHROPIC_API_KEY")
    rows = list(csv.DictReader(open(ENR / "ads.csv", encoding="utf-8")))
    todo = [r for r in rows if not r.get("心理机制") or r["心理机制"] == "未标注"]
    if not todo: print("nothing to annotate"); return
    if not key: print(f"ANTHROPIC_API_KEY missing; {len(todo)} rows left unlabeled", file=sys.stderr); return
    import anthropic
    client = anthropic.Anthropic(api_key=key); model = os.environ.get("ANNOTATE_MODEL", "claude-haiku-5-5")
    tax = yaml_dump({"mechanisms": [{"name": m["name"], "examples": m.get("examples", [])[:1]} for m in TAXONOMY["mechanisms"]], "hook_types": TAXONOMY["hook_types"]})
    names = {m["name"] for m in TAXONOMY["mechanisms"]}; thr = float(CONFIG["limits"]["annotate_min_confidence"]); review = []
    for r in todo:
        msg = f"品牌：{r['品牌']}（{r['品类']}）\n标题：{r['标题或钩子']}\n文案：{r['文案摘录（原文）'][:800]}\n画面：{r.get('画面或故事线','')}\nCTA：{r.get('CTA','')}"
        try:
            out = client.messages.create(model=model, max_tokens=300, temperature=0, system=PROMPT % tax, messages=[{"role": "user", "content": msg}])
            txt = out.content[0].text; j = json.loads(txt[txt.find("{"):txt.rfind("}") + 1])
        except Exception as e:
            print("annotate fail", r["id"], e, file=sys.stderr); continue
        if j.get("心理机制") not in names: j["置信度"] = min(float(j.get("置信度", 0)), 0.3)
        r["心理机制"] = j.get("心理机制") or "未标注"; r["钩子类型"] = j.get("钩子类型", ""); r["可复用点"] = j.get("可复用点", "")
        r["标注置信度"] = j.get("置信度", ""); r["标注来源"] = f"llm:{model}"
        if float(j.get("置信度", 0)) < thr: review.append(r)
    with open(ENR / "ads.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    if review:
        with open(ENR / "review.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(review)
    print("annotated", len(todo), "review", len(review))

def yaml_dump(o):
    import yaml; return yaml.safe_dump(o, allow_unicode=True, sort_keys=False)

if __name__ == "__main__": main()
