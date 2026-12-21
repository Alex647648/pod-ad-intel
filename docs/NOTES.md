# 维护笔记
- AdManage 页面改版会导致 normalize 解析为空：tests/fixtures 里的真实页面快照用于回归，`make test` 失败时先更新解析正则再更新 fixture。
- Meta 广告库（Adyntel）首页 30 条、后续每页 10 条；continuation_token 不跨周复用。
- 媒体域名：thumbnail2.admanage.ai（缩略图）、files.adscan.ai / media.adscan.ai（MP4）。
- 本仓库 v0 的种子数据来自 2026-12-20 的一次性抓取与 253 条人工标注（标注来源列为空的即人工）。

## Motion（Runneth）卡片补全（2026-12-21）
- `runneth.com/library/<slug>` 每个品牌页列出最近 20 条 Meta 广告，每张卡片内嵌 Motion 缓存的素材（`motionswipefile.blob.core.windows.net/.../swipe-file-source-link/<Meta ad_archive_id>/...mp4|jpg`）和 AI 写的摘要/分镜。
- `fetch_runneth.py` 每周抓 rawHtml；`parse_runneth.py` 解析卡片；`apply_runneth.py` 把卡片累积到 `data/normalized/runneth_items.json`（卡片会滚出“最近 20 条”，所以保留历史），按 `config/runneth_map.yaml`（人工核对/自动/近似）给 Motion 行补媒体，没有对应行的本品牌卡片作为未标注新行加入；写明其他广告主或无关品类的卡片跳过。
- 只在行本身没有媒体时才补，AdManage 媒体优先。`媒体来源` 列标注来源，卡片上有对应标签。
- 视频-only 的行在 runner 上用 ffmpeg 截一帧做封面（`fetch_media.py`）；push 触发的 `make refresh` 不需要任何密钥。
- 仍无媒体的 11 条是 AdManage 的“文案/标题汇总”条目（2024–2025 年的老文案），Meta 广告库只保留约 7 个月，Adyntel 关键词搜索是全库无序结果，均取不回；卡片上给“在 Meta 广告库搜这句文案”链接。
