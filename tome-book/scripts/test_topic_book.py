"""Offline checks for topic books. No browser, remote calls or user files."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from study_book import compose
from study_render import index_links, reading_map

DEMO = Path(__file__).resolve().parents[2] / "examples/mini-demo"


class TopicBook(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((DEMO / "study.json").read_text(encoding="utf8"))

    def test_scope_and_transition(self):
        self.plan["sources"][0]["kind"] = "摘录"
        chapter = self.plan["chapters"][0]
        chapter.update(intro="先看一条反馈", bridge="下一次现场会发生什么？")
        chapter["cases"][0]["text"] = "第一段\n\n第二段"
        pages, _ = compose(self.plan, DEMO)
        index_links(pages)
        chapter_text = [b.text for b in pages[1].blocks]
        self.assertEqual(chapter_text[:1] + chapter_text[2:4], ["先看一条反馈", "第一段", "第二段"])
        self.assertIn("下一次现场会发生什么？", chapter_text)
        self.assertTrue(any("仅收录选段" in b.text for p in pages for b in p.blocks))
        guide, _ = compose(self.plan, DEMO, include_appendix=False)
        self.assertEqual(guide[1].blocks, pages[1].blocks)

    def test_never_quote_a_paraphrase(self):
        self.plan["sources"][0]["kind"] = "整理稿"
        with self.assertRaisesRegex(ValueError, "整理稿不能"):
            compose(self.plan, DEMO)

    def test_map_keeps_cross_chapter_links_and_deduplicates_within_chapter(self):
        from urllib.parse import unquote
        self.plan["sources"][0]["kind"] = "摘录"
        doc = unquote(reading_map(self.plan, DEMO, DEMO / "输出"))
        self.assertEqual(doc.count("../00-收集/001"), 2)
        self.assertEqual(doc.count("· 摘录"), 2)
        self.assertIn(self.plan["chapters"][0]["limit"], doc)

    def test_map_cli_conflicts_and_standalone_export(self):
        script = Path(__file__).with_name("study_book.py")
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "阅读地图.md"
            command = [sys.executable, "-B", str(script), "--config", str(DEMO / "study.json"),
                       "--map-out", str(dest)]
            for extra in (["--check"], ["--md-out", str(dest)]):
                proc = subprocess.run(command + extra, capture_output=True)
                self.assertEqual(proc.returncode, 2)
                self.assertFalse(dest.exists())
            subprocess.run(command, capture_output=True, check=True)
            self.assertIn(self.plan["chapters"][0]["question"], dest.read_text(encoding="utf8"))
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 2)

    def test_invalid_scope(self):
        self.plan["sources"][0]["kind"] = "全文待补"
        with self.assertRaisesRegex(ValueError, "请标明"):
            compose(self.plan, DEMO)
