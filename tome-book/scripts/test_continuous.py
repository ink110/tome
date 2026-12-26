"""Offline, renderer-independent tests for the default book command."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

from epub_reader_check import structural

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = Path(__file__).with_name("build_book.py")
COVER = ROOT / "examples/continuous/cover.png"
DEMO = ROOT / "examples/mini-demo"


class Continuous(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.image = (DEMO / "study/tasks.png").read_bytes()
        (self.root / "图 1.png").write_bytes(self.image)
        self.a = self.root / "乙.md"
        self.a.write_text("---\ntitle: 原稿\n---\n# 开头\n<!-- wechat-ai:start -->\n"
                          "编辑提问\n<!-- wechat-ai:end -->\n## 正文（原文）\n第一段\n"
                          "## 另一个标题\n![图](图%201.png)\n最后一句 <script>alert(1)</script>\n",
                          encoding="utf8")
        self.b = self.root / "甲.md"
        self.b.write_text("# 第二篇\n[[乙]]\n![[图 1.png]]\n"
                          "## 附：完整口播稿（带时间戳）\n<details>\n<summary>展开稿件</summary>\n"
                          "[00:01] 记录里的句子。\n[01:02] 收尾。\n</details>\n"
                          "## 来源\n| 日期 | 数量 |\n| --- | --- |\n| 昨天 | 18 |\n", encoding="utf8")

    def cli(self, *arguments, ok=True, cwd=None):
        proc = subprocess.run([sys.executable, "-B", SCRIPT, "--cover", COVER, *arguments],
                              cwd=cwd or self.root, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0 if ok else 2, proc.stdout + proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        return proc.stdout + proc.stderr

    def test_complete_default_and_archive(self):
        snapshot = {p.name: p.read_bytes() for p in self.root.iterdir()}
        self.cli("--notes", self.a, self.b, "--out", "书.epub", "--originals-out", "原稿.zip",
                 "--title", "测试 <&> 正文", "--pandoc", "does-not-exist")
        self.assertFalse(structural(self.root / "书.epub"))
        with zipfile.ZipFile(self.root / "原稿.zip") as z:
            self.assertEqual({k: z.read(k) for k in z.namelist()}, snapshot)
        for name, data in snapshot.items():
            self.assertEqual((self.root / name).read_bytes(), data)
        with zipfile.ZipFile(self.root / "书.epub") as z:
            self.assertEqual([z.read(k) for k in z.namelist() if "/media/" in k], [self.image])
            for entry in z.namelist():
                if entry.endswith((".xhtml", ".opf", ".ncx")):
                    ET.fromstring(z.read(entry))
            opf = z.read("OEBPS/content.opf").decode()
            self.assertEqual(re.findall(r'<itemref idref="([^"]+)"', opf),
                             ["cover", "flow-n1", "flow-n2", "src-n1", "src-n2"])
            src = z.read("OEBPS/text/src-n2.xhtml").decode()
            self.assertIn('[01:02] 收尾。', src)
            self.assertIn('src-n1.xhtml', src)
            self.assertIn("昨天", src)
            self.assertIn("18", src)
        page = (self.root / "书.html").read_text()
        flow, sources = page.split('<main id="source"')
        flow = flow.split('<main id="flow">')[1]
        self.assertLess(flow.index("最后一句"), flow.index("记录里的句子"))
        self.assertIn("另一个标题", flow)
        self.assertIn("收尾。", flow)
        self.assertNotRegex(flow, r"编辑提问|下一章|<details|01:02|<button|<script>")
        self.assertIn("编辑提问", sources)
        self.assertIn('id="flow-n2-l7"', flow)
        self.assertIn('id="src-n2-l7"', sources)
        self.assertNotIn("<script>alert", page)
        self.assertNotIn(str(self.root), page)

    def test_explicit_ranges_do_not_truncate_originals(self):
        spec = {"parts": [{"items": [{"path": "乙.md", "original_only": True},
                                      {"path": "甲.md", "reading": {"start": "## 附：完整口播稿（带时间戳）",
                                       "stop": "## 来源", "plates": [[3, 7]]}}]}]}
        (self.root / "book.json").write_text(json.dumps(spec))
        self.cli("--config", "book.json", "--html-out", "sample.html")
        flow, source = (self.root / "sample.html").read_text().split('<main id="source"')
        self.assertNotIn("flow-n1", flow)
        self.assertLess(flow.index("记录里的句子"), flow.index("<img"))
        self.assertIn('id="src-n1"', source)
        self.assertIn("昨天", source)
        self.assertNotIn("昨天", flow)

    def test_refuses_missing_external_or_outside_attachments(self):
        for image in ("![[缺件.png]]", "![](https://example.org/a.jpg)", "![[../escape.jpg]]"):
            self.b.write_text("开始\n" + image)
            err = self.cli("--notes", self.b, "--out", "error.epub", ok=False)
            self.assertIn("第 2 行", err)
            self.assertFalse((self.root / "error.epub").exists())
            self.assertFalse((self.root / "error.html").exists())

    def test_only_declared_inputs_and_no_overwrite(self):
        (self.root / "无关.md").write_text("![[缺件.png]]")
        self.cli("--notes", self.b, "--check")
        self.assertEqual(len(list(self.root.iterdir())), 4)
        (self.root / "book.html").write_text("保留")
        self.cli("--notes", self.b, "--out", "book.epub", ok=False)
        self.assertFalse((self.root / "book.epub").exists())
        self.assertEqual((self.root / "book.html").read_text(), "保留")

    def test_guide_and_source_mapping(self):
        target = self.root / "sample.epub"
        self.cli("--config", "examples/continuous/book.json", "--guide", DEMO / "study.json",
                 "--out", target, cwd=ROOT)
        self.assertFalse(structural(target))
        html = target.with_suffix(".html").read_text()
        guide = html.split('<main id="guide"')[1]
        essays = guide.split('<article id="quick">')[0]
        self.assertNotRegex(essays, r"试一题|停一下|继续下一章")
        self.assertIn('href="#src-n1-l76"', essays)
        self.assertIn('id="try1"', guide)
        self.assertIn('id="answer1"', guide)
        self.assertIn('id="src-n1-l76"', html)
        self.assertIn("核心观点速览", html)

    def test_plain_project_and_fenced_code(self):
        folder = self.root / "00-收集"
        folder.mkdir()
        (folder / "未编号.md").write_text("开篇\n~~~\n![[code.png]]\n~~~\n末段")
        (folder / "01.md").write_text("第一句话")
        self.cli("--project", self.root, "--html-out", "offline.html")
        text = (self.root / "offline.html").read_text()
        self.assertLess(text.index("第一句话"), text.index("末段"))
        self.assertIn("![[code.png]]", text)


if __name__ == "__main__":
    unittest.main()
