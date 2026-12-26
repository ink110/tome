"""Exercise the reader path on local files, with no provider or Eagle required."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from unittest.mock import patch
from urllib.parse import unquote

from test_reliability import Fixture, d, DATA, HERE
sys.path.insert(0, str(HERE.parent / "examples" / "wechat-demo"))
from samples import SAMPLES

BOOK = HERE.parent / "tome-book/scripts/study_book.py"


class Guide(Fixture):
    def setUp(self):
        super().setUp()
        self.reports = self.project / "_meta/reports"
        self.guide = self.reports / "_reading-guide.md"
        self.study = self.project / "study.json"

    def add(self, n, title=None, tail=""):
        sample = SAMPLES[n]
        path = self.note(title or sample["title"], sample["body"] + tail,
                         "https://example.org/sample/" + str(n))
        d.commit(d.prepare(path), sample["data"], "fixture")
        return path

    def check_links(self, report):
        links = re.findall(r"\]\(([^)]*)\)", report.read_text())
        self.assertTrue(links)
        for link in links:
            self.assertTrue((report.parent / unquote(link)).resolve().is_file(), link)

    def test_paths_reprint_and_two_questions(self):
        paths = [self.add(n) for n in range(6)]
        paths.append(self.add(0, "周报转载 · 新客找路"))
        paths.append(self.note("图帖", "![[图.png]]"))
        before = [path.read_bytes() for path in paths]
        rc, output = self.distill("--guide", "--study-out", self.study)
        self.assertEqual(rc, 0, output)
        report = self.guide.read_text()
        main, skipped = report.split("## 可略读")
        self.assertIn("周报转载", skipped)
        self.assertNotIn("周报转载", main)
        self.assertIn("待识图", skipped)
        self.assertEqual(main.count("**对照读**"), 2)
        self.assertLess(main.index(SAMPLES[5]["title"]), main.index(SAMPLES[4]["title"]))
        self.check_links(self.guide)
        self.check_links(self.project / "index.md")
        self.assertEqual(before, [path.read_bytes() for path in paths])
        data = json.loads(self.study.read_text())
        self.assertEqual(len(data["chapters"]), 2)
        self.assertEqual(len(data["sources"]), 6)
        for chapter in data["chapters"]:
            for case in chapter["cases"]:
                source = next(s for s in data["sources"] if s["id"] == case["source"])
                rows = (self.project / source["path"]).read_text().splitlines()
                self.assertGreater(case["line"], rows.index("## 正文（原文）"))
                self.assertIn(case["quote"], rows[case["line"]-1])
        book = self.project / "阅读.epub"
        subprocess.run([sys.executable, "-B", BOOK, "--config", self.study, "--out", book],
                       check=True, capture_output=True)
        self.assertGreater(book.stat().st_size, 0)

    def test_exact_duplicates_not_capped(self):
        for i in range(11):
            self.note(f"文章{i}")
        rc, output = self.distill("--dedup-only")
        self.assertEqual(rc, 0, output)
        report = self.reports / "_dedup.md"
        self.assertIn("候选 55 对 · 正文相同 55 对", report.read_text())
        self.assertIn("10 篇正文相同", self.guide.read_text())
        self.check_links(report)
        self.net.assert_not_called()

    def test_model_cap_and_failures_visible(self):
        for i in range(11):
            self.note(f"文章{i}", "同一主题的核对内容。" * 20 + str(i))
        items = d.load_for_dedup(self.notes)
        pairs = d.candidate_pairs(items)
        self.assertEqual(len(pairs), 55)
        verdict = {"relation": "series", "confidence": 1., "reason": "同系列"}
        with patch.object(d, "judge_pair", side_effect=[ValueError("未完成")] + [verdict]*39) as mock:
            report = d.write_dedup(self.notes, items, pairs, "mock")
        self.assertEqual(mock.call_count, 40)
        self.assertIn("模型已判断 39 对 · 待核 16 对", report.read_text())
        self.assertEqual(report.read_text().count("\n- "), 55)
        self.distill("--guide")
        self.assertIn("0 篇正文相同", self.guide.read_text())

    def test_stale_card_excluded(self):
        path = self.add(0)
        path.write_text(path.read_text() + "\n有新变化。\n")
        self.assertNotEqual(self.distill("--study-out", self.study)[0], 0)
        self.assertIn("笔记已改动", self.guide.read_text())
        self.assertFalse(self.study.exists())
        self.assertNotIn("**先读**", self.guide.read_text())

    def test_unfinished_or_occupied(self):
        self.add(1)
        self.assertNotEqual(self.distill("--study-out", self.study)[0], 0)
        self.assertFalse(self.study.exists())
        self.add(0)
        self.study.write_text("已有方案")
        self.assertNotEqual(self.distill("--study-out", self.study)[0], 0)
        self.assertEqual(self.study.read_text(), "已有方案")
        self.assertNotEqual(self.distill("--study-out", self.root / "other.json")[0], 0)
        self.assertFalse((self.root / "other.json").exists())

    def test_invalid_or_repaired_media(self):
        self.add(0, tail="\n\n![](../assets/image.png)")
        self.assertNotEqual(self.distill("--study-out", self.study)[0], 0)
        self.assertFalse(self.study.exists())
        (self.project / "assets").mkdir()
        self.picture("", self.project / "assets/image.png")
        self.assertEqual(self.distill("--study-out", self.study)[0], 0)

    def test_obsidian_vault_handoff(self):
        with patch.dict(os.environ, TOME_STORAGE="obsidian"):
            self.add(0, tail="\n\n![[eagle-cache/a.png]]")
            (self.ws / "eagle-cache").mkdir()
            self.picture("", self.ws / "eagle-cache/a.png")
            config = self.ws / "study.json"
            rc, output = self.distill("--study-out", config)
            self.assertEqual(rc, 0, output)
            self.assertTrue(config.is_file())

    def test_different_dates_and_negation_not_hidden(self):
        self.add(0)
        self.add(0, title="跟着第一次来取书的人走一遍 2", tail="\n\n周日不适用。")
        self.distill("--guide")
        report = self.guide.read_text()
        self.assertIn("**对照读**", report)
        self.assertIn("0 篇正文相同", report)
        self.assertIn("周日不适用", next(self.notes.glob("*2.md")).read_text())

    def test_report_does_not_link_missing_results(self):
        path = self.note()
        plan = self.prepare_plan()
        self.fill(plan, DATA, path)
        rc, output = self.distill("--apply", plan, "--no-dedup")
        self.assertEqual(rc, 0, output)
        self.check_links(self.reports / "_ai-report.md")
        self.check_links(self.project / "index.md")
        self.assertFalse((self.reports / "_dedup.md").exists())
