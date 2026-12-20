PY=python3
.PHONY: all fetch normalize match media annotate site test
all: fetch normalize match media annotate site
fetch:      ; $(PY) pipeline/fetch_admanage.py && $(PY) pipeline/fetch_meta.py
normalize:  ; $(PY) pipeline/normalize.py
match:      ; $(PY) pipeline/match.py
media:      ; $(PY) pipeline/fetch_media.py
annotate:   ; $(PY) pipeline/annotate.py
site:       ; $(PY) pipeline/build_site.py
test:       ; $(PY) -m pytest -q tests
