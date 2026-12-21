PY=python3
.PHONY: all fetch normalize match media annotate site test refresh
all: fetch normalize match media annotate site
fetch:      ; $(PY) pipeline/fetch_admanage.py && $(PY) pipeline/fetch_meta.py && $(PY) pipeline/fetch_runneth.py
normalize:  ; $(PY) pipeline/normalize.py
match:      ; $(PY) pipeline/match.py && $(PY) pipeline/apply_runneth.py
media:      ; $(PY) pipeline/fetch_media.py
annotate:   ; $(PY) pipeline/annotate.py
site:       ; $(PY) pipeline/build_site.py
test:       ; $(PY) -m pytest -q tests
# 不需要任何密钥：用已有原始数据重新对齐 Motion 卡片、补下载媒体/封面帧、重建站点（push 时自动跑）
refresh:    ; $(PY) pipeline/apply_runneth.py && $(PY) pipeline/fetch_media.py && $(PY) pipeline/build_site.py
