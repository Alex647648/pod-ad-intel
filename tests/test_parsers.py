import json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "pipeline"))
from parse_admanage import parse
from normalize import parse_ads, parse_stats_md
from match import days_of, ad_key
FIX = pathlib.Path(__file__).parent / "fixtures"

def test_brand_html_audience():
    s = parse(open(FIX / "admanage_brand_macorner.html", encoding="utf-8").read(), "Macorner")
    assert ("United States", 75) in s["countries"]
    assert s["gender"]["Women"] == 75 and s["ages"][0][0] == "45–54"

def test_days_regex():
    assert days_of("959") == "959"
    assert days_of("938（5条）") == "938"
    assert days_of("2026-05 投放，5个变体") == ""
    assert days_of("投放于 May 2026") == ""

def test_ad_key_stable():
    assert ad_key("Macorner", "https://admanage.ai/ad/123", "x") == "Macorner|a123"
    assert ad_key("Macorner", "", "Hello  World!") == ad_key("Macorner", "", "hello world")

def test_ad_list_parse():
    md = "\n01. Ran May 2026×5 variantsVideo\n     [Copy text here\\\n    \\\n    ![x](https://thumbnail2.admanage.ai/ad-thumb/480/111/222-thumb.webp)\\\n    \\\n    brand.com\\\n    \\\n    Headline\\\n    \\\n    Shop now\\\n    \\\n    Headline\\\n    \\\n    VideoShop now](https://admanage.ai/ad/9)\n    Video · brand.com\n"
    a = parse_ads(md, "B", "b")[0]
    assert a["creative_id"] == "222" and a["video"].endswith("111/222.mp4") and a["cta"] == "Shop now" and a["headline"] == "Headline"


def test_runneth_cards_have_media_and_ids():
    import parse_runneth
    res = parse_runneth.main("2026-12-21")
    assert len(res) >= 10
    for url, items in res.items():
        assert len(items) == 20, url
        assert all(it["ad_archive_id"].isdigit() for it in items)
        assert all(it["video"] or it["image"] for it in items)
        assert all(it["fmt"] in ("video", "image", "carousel", "dpa", "dco") for it in items)


def test_short_hook_strips_boilerplate():
    import apply_runneth
    assert apply_runneth.short_hook("This ad promotes photo albums as a gift. More.") == "Photo albums as a gift"
    assert apply_runneth.short_hook("This image ad for Desenio showcases a cozy interior.") == "A cozy interior"
