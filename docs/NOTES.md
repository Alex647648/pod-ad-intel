# 维护笔记
- AdManage 页面改版会导致 normalize 解析为空：tests/fixtures 里的真实页面快照用于回归，`make test` 失败时先更新解析正则再更新 fixture。
- Meta 广告库（Adyntel）首页 30 条、后续每页 10 条；continuation_token 不跨周复用。
- 媒体域名：thumbnail2.admanage.ai（缩略图）、files.adscan.ai / media.adscan.ai（MP4）。
- 本仓库 v0 的种子数据来自 2026-12-20 的一次性抓取与 253 条人工标注（标注来源列为空的即人工）。
