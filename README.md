# pod-ad-intel — 美国 POD 对标品牌 Meta 广告情报流水线

每周自动抓取 21 个个性化礼品 / POD 对标品牌在 Meta 上的广告素材与投放数据，匹配落地页，标注心理机制，构建一个任何人凭链接即可浏览的静态看板，并保留历史快照。

- 看板（GitHub Pages）：`https://<user>.github.io/pod-ad-intel/`，历史版本在 `/<YYYY-MM-DD>/`
- 数据来源：AdManage（Meta 广告库索引，含缓存缩略图/视频）、Meta 广告库（经 Adyntel/Firecrawl Alexandria，提供单条广告的落地页、起止日期、平台）
- 方案文档：见 `docs/` 或 Claude 文档《POD 广告情报看板 GitHub 工程化方案》

## 结构
```
config/brands.yaml       品牌名单（加品牌只改这里）+ 限额
config/taxonomy.yaml     心理机制 / 钩子类型分类体系（LLM 标注与人工复核共用）
pipeline/
  common.py              配置、路径、Firecrawl 客户端
  fetch_admanage.py      品牌页 + 新素材的单条页        -> data/raw/<date>/admanage/
  fetch_meta.py          Meta 广告库分页（每品牌 4 页）  -> data/raw/<date>/meta/
  normalize.py           解析 -> data/normalized/*.csv, admanage_ads.json, brand_stats.json
  match.py               合并到 data/enriched/ads.csv（稳定 ad_key），匹配 Meta 落地页
  fetch_media.py         下载缩略图/视频，sha256 去重      -> data/media/
  annotate.py            Claude 标注新素材；低置信度进 review.csv
  build_site.py          templates/dashboard.html + 数据 -> site/（含日期归档）
templates/dashboard.html 看板模板（纯静态，d3 + 内联 dash 垫片）
tests/                   解析器回归测试（fixtures 为真实页面快照）
.github/workflows/weekly.yml  每周一 02:00 UTC 运行并部署 Pages
```

## 本地运行
```bash
pip install -r requirements.txt
export FIRECRAWL_API_KEY=...   ANTHROPIC_API_KEY=...   # 只有 fetch 与 annotate 需要
make all          # 或分步：make fetch normalize match media annotate site
make test
python -m http.server -d site 8000
```
没有密钥也能从仓库里的 raw 快照重建：`RUN_DATE=2026-12-20 make normalize match media site`。

## 数据表
| 文件 | 主键 | 内容 |
| --- | --- | --- |
| data/enriched/ads.csv | ad_key | 素材文案、形式、投放天数、落地页 URL、Meta 起止/平台、媒体路径、心理机制、钩子、置信度、首次/最近出现 |
| data/normalized/brands.csv | 品牌 | 在投/累计、触达、形式占比、最长投放、美/英/其他占比、性别、主力年龄 |
| regions / ages / monthly / headlines / landing / copy | 品牌 + 维度 | 触达地区、年龄段、每月新增、Top 标题、Top 落地页、最长投放文案 |
| data/enriched/history/ads_<date>.csv | — | 每周快照 |

## 口径
- “效果”用投放天数和变体数代替：Meta 不公开单条花费与转化。
- 触达、地区、人群占比为品牌级（Meta 对该品牌全部广告的报告），不下推到单条。
- 落地页：实线 CTA = 按 creative_id 或文案相似度 ≥0.6 匹配到的 Meta 单条记录的 link_url；虚线 = 未匹配，回退品牌主页。
- 公开站点默认只含缩略图（`site.include_videos: false`），视频跳转原始文件；视频文件保存在 `data/media/videos/`（已 gitignore，可改用 LFS）。

## 密钥
GitHub → Settings → Secrets and variables → Actions：`FIRECRAWL_API_KEY`、`ANTHROPIC_API_KEY`。Pages：Settings → Pages → Source 选 GitHub Actions。
