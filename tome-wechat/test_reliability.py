"""Offline regression fixtures. No network, real models, Eagle or user notes."""
import contextlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import wechat_article as a
import wechat_distill as d

URL = "https://mp.weixin.qq.com/s?__biz=studioA&mid=1234&idx=1"
OTHER = URL.replace("studioA", "studioB")
TEXT = "顾客带了取件码，却看不见取书柜。先观察顾客从哪里进门，核对入口指引。" * 10
HTML = '<meta property="og:title" content="交接"><div id="js_content"><p>' + TEXT + '</p><p><img data-src="https://example.org/p.png"/></p></div>'
DATA = {"summary": "取件先核实顾客遇到的障碍。", "content_type": "案例",
        "topic_key": "取书", "key_points": ["观察顾客动线，再决定是否更换指示牌。"],
        "quotes": ["顾客带了取件码，却看不见取书柜。"], "tags": ["服务设计", "门店交接"]}


class Fixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.ws = self.root / "workspace"
        self.project = self.ws / "专题"
        self.notes = self.project / "00-收集"
        self.notes.mkdir(parents=True)
        env = patch.dict(os.environ, HOME=str(self.root), TOME_STORAGE="folder",
                         TOME_PROVIDER="claude", TOME_WORKSPACE=str(self.ws),
                         TOME_CONFIG=str(self.root / "config.json"), TOME_VAULT=str(self.ws))
        env.start()
        self.addCleanup(env.stop)
        net = patch("urllib.request.urlopen", side_effect=AssertionError("unexpected connection"))
        self.net = net.start()
        self.addCleanup(net.stop)
        self.urls = self.root / "list.txt"
        self.urls.write_text(URL, encoding="utf8")

    def note(self, name="文章", body=TEXT, url=URL):
        path = self.notes / (name + ".md")
        path.write_text(a.build_note(name, "编辑", "2026-12-26", "", url, body), encoding="utf8")
        return path

    def batch(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            rc = a.main(["--list", str(self.urls), "--interval", "0", "--topic", "专题", *args])
        return rc, out.getvalue()

    def distill(self, *args):
        cmd = ["wechat_distill.py", "--dir", str(self.notes), *map(str, args)]
        out = io.StringIO()
        with patch.object(sys, "argv", cmd), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            rc = d.main()
        return rc, out.getvalue()

    def prepare_plan(self):
        self.assertEqual(self.distill("--plan")[0], 0)
        return self.notes / "_distill-plan.json"

    def fill(self, plan, data=DATA, path=None):
        obj = json.loads(plan.read_text(encoding="utf8"))
        obj["results"] = [{"path": str(path or obj["tasks"][0]["path"]), "data": data}]
        plan.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf8")

    @staticmethod
    def picture(url, path):
        shutil.copyfile(HERE.parent / "examples/mini-demo/study/tasks.png", path)


class Reliable(Fixture):
    def test_account_identity(self):
        self.urls.write_text(URL + "\n" + OTHER, encoding="utf8")
        rc, out = self.batch("--list-only", "--json")
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["unique_count"], 2)

    def test_local_without_eagle_and_relative_paths(self):
        with patch.object(a, "fetch_html", return_value=HTML), patch.object(a, "download", self.picture):
            rc, out = self.batch("--no-post-dedupe")
        self.assertEqual(rc, 0, out)
        self.net.assert_not_called()
        file, = self.notes.glob("*.md")
        ref = re.search(r"!\[\]\((.+?)\)", file.read_text())[1]
        self.assertTrue((file.parent / unquote(ref)).is_file())

    def test_shared_cache_same_title(self):
        refs = []
        with patch.dict(os.environ, TOME_STORAGE="obsidian"), patch.object(a, "fetch_html", return_value=HTML):
            for i, url in enumerate([URL, OTHER]):
                def pic(src, path):
                    shutil.copyfile(HERE.parent / ("examples/mini-demo/study/tasks.png" if not i else
                                                   "examples/mini-demo/study/cover.png"), path)
                with patch.object(a, "download", pic):
                    result = a.process_article(url, topic=f"项目{i}", verbose=False)
                ref = re.search(r"!\[\[(.+?)\]\]", Path(result["note_path"]).read_text())[1]
                refs.append(self.ws / ref)
        self.assertNotEqual(refs[0].read_bytes(), refs[1].read_bytes())

    def test_retry_keeps_notes_and_only_fetches_failed(self):
        with patch.object(a, "fetch_html", return_value=HTML), patch.object(a, "download", side_effect=OSError("offline")):
            self.assertEqual(self.batch("--no-post-dedupe")[0], 3)
        file, = self.notes.glob("*.md")
        file.write_text(file.read_text() + "\n我的批注\n")
        with patch.object(a, "download", side_effect=self.picture) as pic:
            self.assertEqual(self.batch("--no-post-dedupe")[0], 0)
            self.assertEqual(self.batch("--no-post-dedupe")[0], 0)
            self.assertEqual(pic.call_count, 1)
        self.assertIn("我的批注", file.read_text())
        self.assertNotIn("下载失败", file.read_text())

    def test_stale_result_rejected(self):
        file = self.note()
        plan = self.prepare_plan()
        self.fill(plan)
        file.write_text(file.read_text() + "\n已经修订")
        before = file.read_bytes()
        self.assertNotEqual(self.distill("--apply", plan)[0], 0)
        self.assertEqual(file.read_bytes(), before)

    def test_outside_and_off_list_rejected(self):
        self.note()
        plan = self.prepare_plan()
        other = self.note("临时新稿")
        self.fill(plan, path=other)
        self.assertNotEqual(self.distill("--apply", plan)[0], 0)
        outside = other.rename(self.root / other.name)
        self.fill(plan, path=outside)
        self.assertNotEqual(self.distill("--apply", plan)[0], 0)
        self.assertFalse(d.is_distilled(str(outside)))

    def test_empty_is_not_complete(self):
        file = self.note()
        plan = self.prepare_plan()
        self.fill(plan, {})
        self.assertNotEqual(self.distill("--apply", plan)[0], 0)
        self.assertFalse(d.is_distilled(str(file)))

    def test_repeated_plan_preserves_results(self):
        self.note()
        plan = self.prepare_plan()
        self.fill(plan)
        before = plan.read_bytes()
        self.distill("--plan")
        self.assertEqual(plan.read_bytes(), before)

    def test_repeated_edit_preserves_user_tags(self):
        file = self.note()
        out = self.prepare_plan()
        self.fill(out)
        self.assertEqual(self.distill("--apply", out)[0], 0)
        d.commit(d.prepare(str(file)), dict(DATA, tags=["新标签"]), "claude")
        fm, _ = d.split_note(file.read_text())
        self.assertNotIn("门店交接", fm)
        self.assertIn("clippings", fm)
        self.assertIn("新标签", fm)

    def test_no_cross_project_rewrite(self):
        import post_batch_dedupe as post
        for topic in ["专题", "其他"]:
            p = self.ws / topic
            (p / "assets").mkdir(parents=True)
            (p / "assets/logo.png").write_bytes(topic.encode() * 1024)
            (p / "read.md").write_text("![](assets/logo.png)")
        (self.project / "assets/a.png").write_bytes((self.project / "assets/logo.png").read_bytes())
        (self.project / "more.md").write_text("![](assets/a.png)\n" * 4)
        with patch.object(post.subprocess, "run"):
            post.dedupe_obsidian(str(self.ws), True)
        self.assertEqual((self.ws / "其他/read.md").read_text(), "![](assets/logo.png)")


    def test_restore_and_reject_edits_after_backup(self):
        file = self.note()
        old = file.read_bytes()
        plan = self.prepare_plan()
        self.fill(plan)
        self.assertEqual(self.distill("--apply", plan.name)[0], 0)
        backup, = (a.tc.backup_dir() / "wechat").iterdir()
        self.assertEqual(self.distill("--restore", backup)[0], 0)
        self.assertEqual(file.read_bytes(), old)
        file.write_text("后来补写的批注")
        self.assertNotEqual(self.distill("--restore", backup)[0], 0)
        self.assertEqual(file.read_text(), "后来补写的批注")

    def test_reuse_and_repair_missing_file(self):
        self.urls.write_text(URL + "\n" + OTHER)
        with patch.object(a, "fetch_html", return_value=HTML), patch.object(a, "download", self.picture):
            self.assertEqual(self.batch()[0], 0)
        cached, = (self.project / "assets").glob("*.png")
        self.assertEqual(len(list(self.notes.glob("*.md"))), 2)
        cached.unlink()
        with patch.object(a, "download", side_effect=self.picture) as retry:
            self.assertEqual(self.batch()[0], 0)
            self.assertEqual(retry.call_count, 1)
        self.assertTrue(cached.is_file())

    def test_eagle_failure_keeps_local_and_retries_sync_only(self):
        with patch.object(a.tc, "eagle_enabled", return_value=True), \
             patch.object(a, "eagle_library_root"), patch.object(a, "resolve_or_create_folder", return_value="demo"), \
             patch.object(a, "fetch_html", return_value=HTML), patch.object(a, "download", side_effect=self.picture) as pic:
            with patch.object(a, "eagle_add_from_path", side_effect=OSError("simulation")):
                self.assertEqual(self.batch()[0], 3)
            with patch.object(a, "eagle_add_from_path", return_value="saved"):
                self.assertEqual(self.batch()[0], 0)
            self.assertEqual(pic.call_count, 1)
        file, = self.notes.glob("*.md")
        self.assertIn("eagle://item/saved", file.read_text())

    def test_legacy_preview_read_only(self):
        import post_batch_dedupe as post
        folder = self.project / "assets"
        folder.mkdir()
        for name in ("short.png", "duplicate.png"):
            (folder / name).write_bytes(b"X" * 2048)
        file = self.note(body="![](../assets/duplicate.png)")
        before = file.read_bytes()
        self.assertEqual(post.dedupe_obsidian(self.project)["changed_reference_files"], 1)
        self.assertEqual(before, file.read_bytes())
        post.dedupe_obsidian(self.project, True)
        self.assertIn("../assets/short.png", file.read_text())
        self.assertTrue((folder / "duplicate.png").exists())

    def test_album_and_list_identity_agree(self):
        data = {"base_info": {"article_count":1, "title":"合辑"}, "article_list":
                [{"msgid":"1234","itemidx":"1","title":"阅读", "url":URL}]}
        with patch.object(a, "fetch_album_page", return_value=data):
            _, rows = a.enumerate_album("https://mp.weixin.qq.com/mp/appmsgalbum?__biz=studioA&album_id=123")
        self.assertEqual(rows[0]["key"], a.article_key(URL))
        self.assertNotEqual(rows[0]["key"], a.article_key(OTHER))

    def test_repair_changes_body_only(self):
        with patch.object(a, "fetch_html", return_value=HTML), patch.object(a, "download", side_effect=OSError()):
            self.assertEqual(self.batch()[0], 3)
        path, = self.notes.glob("*.md")
        d.commit(d.prepare(path), DATA, "fixture")
        text = path.read_text()
        warning = next(line for line in text.splitlines() if "下载失败" in line)
        path.write_text(text.replace(d.AI_END, warning + "\n" + d.AI_END))
        with patch.object(a, "download", side_effect=self.picture):
            self.assertEqual(self.batch()[0], 0)
        card, original = path.read_text().split("## 正文（原文）")
        self.assertIn(warning, card)
        self.assertNotIn(warning, original)

    def test_album_owner_fallback(self):
        url = "https://mp.weixin.qq.com/s?mid=1234&idx=1"
        album = {"name": "书店", "id": "12", "order": 1,
                 "url": "https://mp.weixin.qq.com/mp/appmsgalbum?__biz=studioA&album_id=12"}
        body = a.build_note("新客", "编辑", "2026-12-26", "", url, TEXT, albums=[album])
        (self.notes / "新客.md").write_text(body)
        with patch.object(a, "fetch_html") as fetch:
            rc, output = self.batch()
        self.assertEqual(rc, 0, output)
        fetch.assert_not_called()
