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

    def test_delta_shared_keys_and_missing_dates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "data"
            data.mkdir()
            def row(path, **kw):
                return dict(group="快讯", source="A", title="新闻", time="2026-12-25 12:00",
                            link="https://example.org" + path, **kw)
            def issue(day, rows, stamp=None):
                (data / (day + ".json")).write_text(json.dumps({
                    "generated_at": stamp or day + " 14:00", "items": rows}), encoding="utf-8")
            issue("2026-12-18", [row("/old")])
            issue("2026-12-20", [row("/old?utm_source=rss"), row("/path/")])
            issue("2026-12-22", [row("/old")], stamp="2026-12-19 14:00")
            (data / "2026-12-23.json").write_text("{broken", encoding="utf-8")
            items = [row("/old#updated"), row("/path"), row("/fresh"), row("/fresh?fbclid=1"),
                     row("/unseen", cached=True)]
            issue("2026-12-25", items)
            dates, days, unique, topics = dashboard.collect(data)
            self.assertEqual(days[date(2026,12,20)]["baseline"], "2026-12-18")
            self.assertEqual(days[date(2026,12,20)]["new_count"], 1)
            self.assertEqual(days[date(2026,12,25)]["baseline"], "2026-12-20")
            self.assertEqual(days[date(2026,12,25)]["new_count"], 2)
            # Homepage canonical comparison preserves trailing slash; dashboard's existing totals do not.
            self.assertEqual(len(unique), 4)
            comparison = fetch.prior_selection(root, "2026-12-25")
            home = fetch.build_html(items, 8, "2026-12-25 14:00", comparison=comparison)
            self.assertIn("<strong>2 条</strong>", home)
            page = dashboard.render(data, root)
            self.assertIn("新增 <b>2</b> 条", page)
            self.assertIn("较 2026-12-20", page)
            self.assertIn("无存档", page)
            issue("2026-12-26", items)
            self.assertEqual(dashboard.collect(data)[1][date(2026,12,26)]["new_count"], 0)
            self.assertIn("新增 <b>0</b> 条", dashboard.render(data, root))

    def test_delta_no_baseline_or_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "2026-12-25.json").write_text(json.dumps({
                "generated_at": "2026-12-25 14:00", "items": [
                    dict(group="快讯", source="A", title="原文", link="https://example.org/a")
                ]}), encoding="utf-8")
            self.assertIsNone(dashboard.collect(root)[1][date(2026,12,25)]["new_count"])
            self.assertIn("无可比存档", dashboard.render(root, root))
            self.assertIn("—", dashboard.render(root, root))

    def test_home_and_archive_links(self):
        self.assertIn('href="dashboard.html"', fetch.build_html([], 0, "2026-12-14 14:00"))
        self.assertIn('href="../dashboard.html"', fetch.build_html([], 0, "2026-12-14 14:00",
                                                                    "../assets/", "../archive.html"))
        self.assertIn('href="dashboard.html"', fetch.build_archive_index([]))

    def test_official_feed_is_capped(self):
        self.assertIn(("AI与数据", "Hugging Face", "https://huggingface.co/blog/feed.xml"), fetch.FEEDS)
        self.assertEqual(fetch.QUOTA["Hugging Face"], 2)
