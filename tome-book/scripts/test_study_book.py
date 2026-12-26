"""Behavioral tests. Only disposable files and the public example are read."""
import json
from pathlib import Path
import posixpath
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

HERE = Path(__file__).resolve().parent
DEMO = HERE.parents[1] / "examples" / "mini-demo"
BOOK = HERE / "study_book.py"


class StudyBook(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.plan = self.root / "学习方案.json"
        self.note = self.root / "值班 记录.md"
        self.note.write_text("---\nprivate: 不可引用\n---\n<!-- wechat-ai:start -->\n"
                             "编辑推测，电池故障。\n<!-- wechat-ai:end -->\n"
                             "## 正文（原文）\n电源线断开了。\n重新插好就亮了。\n", encoding="utf-8")
        self.data = {
            "title": "断电 & 恢复", "author": "练习组", "opening": "下一步先查哪里？",
            "sources": [{"id": "A", "path": self.note.name, "title": "手记"}],
            "chapters": [{"label": "观察", "question": "屏幕黑了怎么办？",
                          "cases": [{"source": "A", "text": "供电问题", "quote": "电源线断开了。"}],
                          "rule": "先检查接线", "limit": "屏幕亮起时重新判断",
                          "action": "记录指示灯状态", "recall": "为什么要查接线？",
                          "practice": {"scene": "没有指示灯", "change": "指示灯亮着",
                                       "answer": "参考判断甲", "revised": "参考判断乙"}}]
        }
        self.dest = self.root / "新书.epub"

    def cli(self, *args, success=True):
        proc = subprocess.run([sys.executable, "-B", BOOK, *args], cwd=self.root,
                              capture_output=True, text=True, timeout=15)
        self.assertEqual(proc.returncode, 0 if success else 2, proc.stdout + proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        return proc.stdout + proc.stderr

    def run_plan(self, *args, success=True):
        self.plan.write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")
        return self.cli("--config", self.plan, *args, success=success)

    def test_read_only_and_no_summary_leak(self):
        before = (self.note.read_bytes(), self.note.stat().st_mtime_ns)
        self.run_plan("--md-out", "书.md")
        content = (self.root / "书.md").read_text(encoding="utf-8")
        self.assertNotIn("不可引用", content)
        self.assertNotIn("电池故障", content)
        self.assertIn("重新插好就亮了。", content)
        self.assertEqual(before, (self.note.read_bytes(), self.note.stat().st_mtime_ns))

    def test_reject_quote_in_summary_only(self):
        self.data["chapters"][0]["cases"][0]["quote"] = "电池故障"
        self.assertIn("未在原文", self.run_plan("--out", self.dest, success=False))
        self.assertFalse(self.dest.exists())

    def test_repeated_quote_needs_specific_source_line(self):
        with self.note.open("a", encoding="utf-8") as f:
            f.write("电源线断开了。\n")
        self.assertIn("出现多次", self.run_plan("--check", success=False))
        self.data["chapters"][0]["cases"][0]["line"] = 10
        self.run_plan("--md-out", "书.md")
        self.assertIn("](#src-a-l10)", (self.root / "书.md").read_text(encoding="utf-8"))

    def test_github_source_anchors_and_case_collisions(self):
        self.run_plan("--md-out", "书.md")
        md = (self.root / "书.md").read_text(encoding="utf-8")
        self.assertIn('id="src-a-l8"', md)
        self.assertIn('](#src-a-l8)', md)
        self.data["sources"].append(dict(self.data["sources"][0], id="a"))
        self.run_plan("--check", success=False)

    def test_supplied_line_must_match(self):
        self.data["chapters"][0]["cases"][0]["line"] = 9
        self.run_plan("--check", success=False)

    def test_excerpt_boundaries(self):
        self.data["sources"][0].update(start="## 正文（原文）", stop="重新插好就亮了。")
        self.run_plan("--html-out", "书.html")
        self.assertNotIn("重新插好就亮了。", (self.root / "书.html").read_text(encoding="utf-8"))

    def test_bili_headers(self):
        for title in ("原始口播稿（带时间戳）", "附：原文口播稿", "附：完整口播稿（带时间戳）"):
            self.note.write_text(f"## 学习记录\n测试\n## {title}\n[01:20] 电源线断开了。", encoding="utf-8")
            self.run_plan("--check")

    def test_plain_text_requires_explicit_selection(self):
        self.note.write_text("电源线断开了。", encoding="utf-8")
        self.run_plan("--check", success=False)
        self.data["sources"][0]["whole"] = True
        self.run_plan("--check")

    def test_duplicate_or_unknown_sources(self):
        self.data["sources"].append(self.data["sources"][0])
        self.run_plan("--check", success=False)
        self.data["sources"].pop()
        self.data["chapters"][0]["cases"][0]["source"] = "unknown"
        self.run_plan("--check", success=False)

    def test_practice_requires_boundary_and_revision(self):
        chapter = self.data["chapters"][0]
        chapter["limit"] = " "
        self.run_plan("--check", success=False)
        chapter["limit"] = "条件"
        del chapter["practice"]["revised"]
        self.run_plan("--check", success=False)

    def test_external_link_is_not_code(self):
        self.data["sources"][0]["url"] = "javascript:alert(1)"
        self.run_plan("--check", success=False)
        self.data["sources"][0]["url"] = "https://example.org/?x=1&y=2"
        self.data["opening"] = "<script>alert(1)</script>"
        self.run_plan("--html-out", "书.html")
        text = (self.root / "书.html").read_text(encoding="utf-8")
        self.assertIn("&lt;script&gt;", text)
        self.assertNotIn("<script>alert", text)
        self.assertIn("?x=1&amp;y=2", text)

    def test_missing_or_remote_image_stops_build(self):
        for image in ("![图](missing.png)", "![[丢失.png]]", "![图](https://example.org/image.png)"):
            self.note.write_text(f"## 正文（原文）\n电源线断开了。\n{image}", encoding="utf-8")
            self.run_plan("--out", self.dest, success=False)
            self.assertFalse(self.dest.exists())

    def test_wiki_and_relative_images(self):
        image = DEMO / "study" / "tasks.png"
        (self.root / "图 片.png").write_bytes(image.read_bytes())
        with self.note.open("a", encoding="utf-8") as f:
            f.write("看图 ![[图 片.png|200]] 核实\n![示意](图%20片.png)\n")
        self.run_plan("--out", self.dest)
        with zipfile.ZipFile(self.dest) as z:
            self.assertEqual(z.read("OEBPS/media/image1.png"), image.read_bytes())
            self.assertEqual(z.read("OEBPS/text/src-A.xhtml").count(b"<img "), 2)

    def test_no_overwrite_or_partial_outputs_on_bad_destination(self):
        self.dest.write_bytes(b"keep")
        self.run_plan("--out", self.dest, success=False)
        self.assertEqual(self.dest.read_bytes(), b"keep")
        self.run_plan("--out", "other.epub", "--md-out", self.note, success=False)
        self.assertFalse((self.root / "other.epub").exists())

    def test_init_only_named_sources_and_new_plan(self):
        self.cli("--init", self.plan, self.note)
        self.assertEqual(json.loads(self.plan.read_text(encoding="utf-8"))["sources"][0]["path"], self.note.name)
        self.cli("--init", self.plan, self.note, success=False)
        self.cli("--config", self.plan, "--check", success=False)

    def test_outside_paths_refused(self):
        sub = self.root / "one"
        sub.mkdir()
        self.plan = sub / "study.json"
        self.data["sources"][0]["path"] = "../" + self.note.name
        self.run_plan("--check", success=False)

    def test_answers_separate_and_reading_routes(self):
        self.run_plan("--out", self.dest)
        with zipfile.ZipFile(self.dest) as z:
            def read(key):
                return z.read("OEBPS/text/" + key + ".xhtml").decode()
            for key in ("quick", "review", "ch1"):
                self.assertIn(f'href="{key}.xhtml"', read("title_page"))
            self.assertIn("屏幕亮起时重新判断", read("quick"))
            self.assertIn("指示灯亮着", read("try1"))
            self.assertNotIn("参考判断甲", read("try1"))
            self.assertIn("参考判断乙", read("answer1"))
            self.assertIn("src-A.xhtml#src-A-l8", read("ch1"))
            self.assertIn("ch1.xhtml#ch1-case1", read("src-A"))
            self.assertIn("answer1.xhtml", read("try1"))

    def test_demo_all_links_and_navigation(self):
        self.cli("--config", DEMO / "study.json", "--out", self.dest, "--md-out", "book.md")
        with zipfile.ZipFile(self.dest) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(z.infolist()[0].filename, "mimetype")
            self.assertEqual(z.infolist()[0].compress_type, zipfile.ZIP_STORED)
            docs = {name: ET.fromstring(z.read(name)) for name in z.namelist()
                    if name.endswith((".xhtml", ".opf", ".ncx"))}
            for name, doc in docs.items():
                ids = [node.get("id") for node in doc.iter() if node.get("id")]
                self.assertEqual(len(ids), len(set(ids)), name)
                for node in doc.iter():
                    ref = node.get("href") or node.get("src")
                    if not ref or ref.startswith(("http:", "https:")):
                        continue
                    path, _, anchor = ref.partition("#")
                    full = posixpath.normpath(posixpath.join(posixpath.dirname(name), path)) if path else name
                    self.assertIn(full, z.namelist(), (name, ref))
                    if anchor:
                        self.assertIn(anchor, {n.get("id") for n in docs[full].iter()})
            nav = [n.get("href") for n in docs["OEBPS/nav.xhtml"].iter() if n.get("href", "").endswith(".xhtml")]
            ncx = [n.get("src") for n in docs["OEBPS/toc.ncx"].iter() if n.get("src")]
            self.assertEqual(nav, ncx)
            self.assertEqual(len(nav), len(set(nav)))
            self.assertIn("text/ch2.xhtml", nav)
            self.assertIn("src-S01.xhtml", z.read("OEBPS/text/ch2.xhtml").decode())
            self.assertIn("src-S03.xhtml", z.read("OEBPS/text/ch2.xhtml").decode())
        md = (self.root / "book.md").read_text(encoding="utf-8")
        self.assertFalse(set(re.findall(r"\]\(#([^)]+)\)", md)) - set(re.findall(r'<a id="([^"]+)"', md)))
        subprocess.run([sys.executable, "-B", HERE / "validate.py", self.dest],
                       check=True, capture_output=True, cwd=self.root)


if __name__ == "__main__":
    unittest.main()
