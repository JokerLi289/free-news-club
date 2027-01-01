import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from scripts import fetch, dashboard

def item(path, group="快讯", **extra):
    return dict(group=group, source="示例", title="测试 <新闻>", link="https://example.test/" + path, time="2027-01-01 12:00", summary="", **extra)

class OverviewTests(unittest.TestCase):
    def test_snapshot_metrics_and_cached_exclusion(self):
        rows=[item("old"), item("fresh","AI与数据"), item("cached",cached=True)]
        page=fetch.build_html(rows,42,"2027-01-01 14:00",source_status={"A":"ok","B":"cached","C":"error"},
            comparison=("2026-12-31",{fetch.link_key(rows[0]["link"])}),
            trend=[(date(2026,12,30),None),(date(2026,12,31),0),(date(2027,1,1),1)])
        self.assertIn('id="overview-title">本期资讯速览',page)
        self.assertIn('新增入选链接</span><strong>1</strong>',page)
        self.assertIn('信源正常</span><strong>1/3</strong>',page)
        self.assertIn('缓存 1 · 未取回 1',page)
        self.assertIn('本期精选</span><strong>3</strong>',page)
        self.assertEqual(page.count('data-new-link="true"'),1)
        self.assertIn('overview-day missing"><b>—</b>',page)
        self.assertIn('overview-day zero"><b>0</b>',page)
        self.assertIn('overview-day current"><b>1</b>',page)
        self.assertIn('data-prior-day="2026-12-31"',page)
        self.assertIn('管理后台 · 登录',page)
        self.assertIn('overview-headlines',page)

    def test_archived_page_and_no_baseline(self):
        page=fetch.build_html([item("fresh")],1,"2027-01-01 14:00")
        self.assertIn('新增入选链接</span><strong>—</strong>',page)
        self.assertIn('信源正常</span><strong>—</strong>',page)
        self.assertNotIn('data-prior-day=',page)
        archived=fetch.build_html([item("fresh")],1,"2027-01-01 14:00",asset_prefix="../assets/",archive_href="../archive.html")
        self.assertNotIn('edition-overview',archived)
        self.assertNotIn('admin-toolbar',archived)
        self.assertNotIn('overview-headlines',archived)

    def test_trend_matches_dashboard_and_current_edition(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"data").mkdir()
            for day, rows in [("2026-12-28",[item("old")]),("2026-12-30",[item("old"),item("new")]),("2027-01-01",[item("old"),item("cached",cached=True),item("latest")])]:
                (root/"data"/f"{day}.json").write_text(json.dumps({"generated_at":day+" 14:00","items":rows}))
            trend=fetch.edition_trend(root,"2027-01-01")
            dates,days,*_=dashboard.collect(root/"data")
            self.assertEqual(trend,[(d,days.get(d,{}).get("new_count")) for d in dates])
            self.assertEqual(len(trend),7)
            self.assertEqual(trend[-1][1],1)
            self.assertIsNone(dict(trend)[date(2026,12,31)])
            self.assertEqual(fetch.edition_trend(root,"2026-12-30"),[])
