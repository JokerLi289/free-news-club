import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from scripts import fetch


def item(title="新的行业资讯", link="https://example.test/a", source="示例", **extra):
    return dict(group="快讯", source=source, title=title, link=link, time="",
                summary="", **extra)


class NewsTests(unittest.TestCase):
    def test_retired_feed_is_not_configured(self):
        self.assertEqual(len(fetch.FEEDS), 12)
        self.assertNotIn("Import AI", {source for _, source, _ in fetch.FEEDS})

    def test_tracking_parameters_do_not_prevent_deduplication(self):
        items = [item(), item("测试标题", "https://example.test/a?utm_source=rss#section"),
                 item("另一条快讯", "https://example.test/a?id=2")]
        self.assertEqual(len(fetch.select({"示例": ("快讯", items)})), 2)

    def test_english_substrings_do_not_trigger_keywords(self):
        self.assertFalse(fetch.keyword_hit("the retail report", "ai"))
        self.assertTrue(fetch.keyword_hit("release: ai models", "ai"))
        self.assertTrue(fetch.keyword_hit("最新通胀消息", "通胀"))

    def test_invalid_links_are_discarded(self):
        self.assertFalse(fetch.valid_link("mailto:example@example.test"))
        self.assertEqual(fetch.select({"示例": ("快讯", [item(link="/path")])}), [])

    def test_formats_publication_times_in_beijing(self):
        parsed = (2026, 11, 30, 9, 30, 1)
        fed = fetch.publication_time({}, "Fed", parsed)
        nbs = fetch.publication_time({"published": "2026-11-30 09:30:01"}, "国家统计局", parsed)
        self.assertEqual(fetch.fmt_time({}, fed), "2026-11-30 17:30")
        self.assertEqual(fetch.fmt_time({}, nbs), "2026-11-30 09:30")

    def test_failed_feed_keeps_previous_items_marked(self):
        configs = [("快讯", "示例", "https://example.test/rss"), ("快讯", "另一个源", "https://example.test/rss2")]
        with patch.object(fetch, "FEEDS", configs), patch.object(fetch, "fetch_feed",
                side_effect=lambda cfg: (cfg[0], cfg[1], [])):
            candidates, raw, health = fetch.fetch_candidates([item()])
        self.assertEqual(raw, 0)
        self.assertEqual(health, {"示例": "cached", "另一个源": "error"})
        self.assertTrue(candidates["示例"][1][0]["cached"])

    def test_fresh_highlights_before_stale_or_cached(self):
        now = datetime.fromisoformat("2026-12-03T14:00:00+08:00").timestamp()
        stale = item("旧闻", published_at="2026-10-01T12:00:00+08:00", score=120)
        cached = item("旧版缓存", cached=True, score=200)
        fresh = item("当日新闻", published_at="2026-12-03T11:00:00+08:00", score=1)
        self.assertIs(fetch.highlights_of([stale, cached, fresh], now)[0], fresh)

    def test_archived_page_uses_parent_paths(self):
        page = fetch.build_html([item()], 1, "2026-12-03 14:00", asset_prefix="../assets/",
                                archive_href="../archive.html", source_status={"示例": "ok"})
        self.assertIn('href="../archive.html"', page)
        self.assertIn('src="../assets/reader.js"', page)
        self.assertIn('href="../assets/editorial.css"', page)
        self.assertIn('src="../assets/editorial-hero.svg"', page)
        self.assertIn("信源：1/1 正常", page)

    def test_total_outage_never_overwrites_previous_json(self):
        with tempfile.TemporaryDirectory() as root, patch.object(fetch, "ROOT", root), patch.object(
                fetch, "fetch_candidates", return_value=({}, 0, {"示例": "cached"})):
            latest = Path(root) / "data" / "latest.json"
            latest.parent.mkdir()
            before = json.dumps({"items": [item()]})
            latest.write_text(before)
            self.assertEqual(fetch.main(), 1)
            self.assertEqual(latest.read_text(), before)


if __name__ == "__main__":
    unittest.main()
