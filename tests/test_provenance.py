import json
import tempfile
import unittest
from pathlib import Path

from scripts.fetch import build_html, card, prior_selection


def item(path, **kw):
    return dict(group="快讯", source="华尔街见闻", time="2026-12-18 10:00",
                title="现有链接更新后的标题", link="https://wallstreetcn.com"+path, **kw)


class ProvenanceTests(unittest.TestCase):
    def test_exact_pair_and_separate_links(self):
        page = card(item("/articles/3788405?utm_source=rss"))
        self.assertIn("核对原文", page)
        self.assertIn("www.boj.or.jp", page)
        self.assertIn("7 比 2", page)
        self.assertLess(page.index("</a>"), page.index("primary-reference"))
        self.assertNotIn("核对原文", card(item("/articles/37884051")))

    def test_prev_archive_skips_bad_and_future_dates(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "data"
            data.mkdir()
            (data / "2026-12-16.json").write_text(json.dumps({"items": [item("/articles/3788405")]}))
            (data / "2026-12-17.json").write_text("{")
            (data / "2026-12-19.json").write_text(json.dumps({"items": [item("/articles/3788384")]}))
            day, keys = prior_selection(tmp, "2026-12-18")
            self.assertEqual(day, "2026-12-16")
            self.assertEqual(keys, {"//wallstreetcn.com/articles/3788405"})

    def test_delta_excludes_revised_links_cache_and_secondary_links(self):
        items = [item("/articles/3788405?utm_source=rss"), item("/articles/3788384"),
                 item("/articles/99999", cached=True)]
        page = build_html(items, 12, "2026-12-18 14:21",
                          comparison=("2026-12-16", {"//wallstreetcn.com/articles/3788405"}))
        self.assertEqual(page.count('data-new-link="true"'), 1)
        self.assertEqual(page.count('class="primary-reference"'), 2)
        self.assertIn("现有链接更新后的标题", page)
        self.assertIn("已更新 3 条", page)
        self.assertIn("<strong>1 条</strong>", page)
