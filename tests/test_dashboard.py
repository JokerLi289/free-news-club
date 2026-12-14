import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from scripts import dashboard, fetch


class DashboardTests(unittest.TestCase):
    def test_window_dedupe_cache_and_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def issue(day, items):
                (root / f"{day}.json").write_text(json.dumps({
                    "generated_at": f"{day} 14:00", "items": items, "source_status": {"A": "ok"},
                }), encoding="utf-8")
            def item(link, **extra):
                return dict(group="AI与数据", source="A", title="智能体 <script>not a tag</script>", link=link, **extra)
            issue("2026-12-06", [item("https://example.org/old")])
            issue("2026-12-08", [item("https://example.org/a?utm_source=rss"), item("https://example.org/a")])
            issue("2026-12-13", [item("https://example.org/a", cached=True), item("javascript:alert(1)")])
            issue("2026-12-14", [item("https://example.org/a#part"), item("https://example.org/b")])
            (root / "2026-12-15.json").write_text("{broken", encoding="utf-8")
            dates, days, unique, topics = dashboard.collect(root)
            self.assertEqual((dates[0], dates[-1]), (date(2026,12,8),date(2026,12,14)))
            self.assertEqual(len(days), 3)
            self.assertEqual(len(unique), 2)
            t = dict(topics)["智能体"]
            self.assertEqual(t["days"], {date(2026,12,8),date(2026,12,14)})
            result = dashboard.render(root, root)
            self.assertIn("无存档", result)
            self.assertIn("&lt;script&gt;", result)
            self.assertNotIn("<script>", result)
            self.assertNotIn("javascript:", result)

    def test_home_and_archive_links(self):
        self.assertIn('href="dashboard.html"', fetch.build_html([], 0, "2026-12-14 14:00"))
        self.assertIn('href="../dashboard.html"', fetch.build_html([], 0, "2026-12-14 14:00",
                                                                    "../assets/", "../archive.html"))
        self.assertIn('href="dashboard.html"', fetch.build_archive_index([]))

    def test_official_feed_is_capped(self):
        self.assertIn(("AI与数据", "Hugging Face", "https://huggingface.co/blog/feed.xml"), fetch.FEEDS)
        self.assertEqual(fetch.QUOTA["Hugging Face"], 2)
