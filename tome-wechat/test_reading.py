"""Offline reading regression checks using authored editorial responses."""
import json
import sys
from unittest.mock import patch

from test_reliability import Fixture, a, d, DATA, HERE
sys.path.insert(0, str(HERE.parent / "examples" / "wechat-demo"))
from samples import SAMPLES


LONG = ("先核对入口。\n" * 2200) + "唯一例外是东门临时关闭。\n" + ("后来恢复。\n" * 2700)


class Reading(Fixture):
    def test_six_layouts_and_body_roundtrip(self):
        for sample in SAMPLES:
            with self.subTest(sample=sample["title"]):
                path = self.note(sample["title"], sample["body"])
                task = d.prepare(path)
                result = d.commit(task, sample["data"], "fixture")
                block = path.read_text().split(d.AI_END)[0]
                kind = result["content_type"]
                for heading in d.cards.LAYOUT[kind]:
                    self.assertIn(heading, block)
                self.assertIn("正文第 3 行", block)
                self.assertIn("什么时候用得上", block)
                self.assertIn("编辑提示", block)
                self.assertNotIn("（无）", block)
                self.assertEqual(d.prepare(path)["body"], sample["body"])
                self.assertEqual(result["evidence"][0]["quote"], sample["body"].splitlines()[2])
                record = json.loads(d.store.card_path(path).read_text())
                self.assertEqual(record["revision"], d.store.file_digest(path))

    def test_short_and_image_only(self):
        self.note("短文", "取书前核对柜号。" * 15)
        self.note("图帖", "![[图.png]]\n\n图注｜收银台")
        rc, output = self.distill("--plan")
        self.assertEqual(rc, 0)
        self.assertIn("图帖.md · 待识图", output)
        tasks = json.loads((self.notes / "_distill-plan.json").read_text())["tasks"]
        self.assertEqual([x["title"] for x in tasks], ["短文"])

    def test_table_and_figcaption(self):
        raw = ("<table><thead><tr><th>版本</th><th>完成率</th><th>误操作</th></tr></thead>"
               "<tbody><tr><td>A</td><td>88%</td><td>7%</td></tr>"
               "<tr><td>B</td><td>92%</td><td>3%</td></tr></tbody></table>"
               "<figure><img src='https://example.org/a.png' alt='入口图'><figcaption>西门</figcaption></figure>")
        body, media = a.html_to_markdown(raw)
        for text in ["| 版本 | 完成率 | 误操作 |", "| A | 88% | 7% |", "| B | 92% | 3% |",
                     "配图说明｜入口图", "图注｜西门"]:
            self.assertIn(text, body)
        self.assertEqual(len(media.items), 1)
        body, _ = a.html_to_markdown('<table><tr><td colspan="2">总计</td></tr></table>')
        self.assertIn("合并单元格", body)

    def test_quote_requires_literal_original(self):
        path = self.note(body="不能![图](abc.png)拼图\n不能\n跨行\n不能  改空格\n原话在这里。\n图注｜不是正文")
        quotes = ["不能拼图", "不能跨行", "不能 改空格", "原话在这里。", "不是正文", "abc.png"]
        data = d.commit(d.prepare(path), dict(DATA, quotes=quotes), "fixture")
        self.assertEqual(data["evidence"], [{"line": 5, "quote": quotes[3]}])
        self.assertEqual(data["rejected"], 5)
        self.assertIn("5 条引文未能逐字定位", path.read_text())
        self.assertIn("1 处媒体需看原件", path.read_text())

    def test_long_plan_and_missing_section(self):
        path = self.note(body=LONG)
        initial = path.read_bytes()
        plan = self.prepare_plan()
        task = json.loads(plan.read_text())["tasks"][0]
        parts = [s["text"] for s in task["sections"]]
        self.assertEqual("".join(parts), LONG.strip())
        self.assertLessEqual(max(map(len, parts)), 9000)
        self.assertIn("唯一例外", "".join(parts[1:-1]))
        self.fill(plan, dict(DATA, covered_sections=[1, len(parts)]))
        self.assertNotEqual(self.distill("--apply", plan)[0], 0)
        self.assertEqual(initial, path.read_bytes())
        self.fill(plan, dict(DATA, covered_sections=list(range(1, len(parts) + 1))))
        self.assertEqual(self.distill("--apply", plan)[0], 0)
        self.assertIn(f"已处理 {len(parts)} 节文字", path.read_text())

    def test_model_gets_middle(self):
        path = self.note(body=LONG)
        def answer(model, system, user, **kwargs):
            text = "唯一例外是东门临时关闭。" if "唯一例外" in user else "请核对入口。"
            return json.dumps(dict(DATA, summary=text, quotes=[text]))
        with patch.object(d, "call_ollama", side_effect=answer) as mock:
            data = d.distill_one(path, "fixture")
        self.assertGreater(mock.call_count, len(d.cards.sections(LONG)))
        self.assertIn("唯一例外", data["summary"])
        self.assertIn("唯一例外", data["quotes"][0])
        self.assertEqual(len(d.clean_for_model(LONG, 3500)), 3500)

    def test_partial_failure_does_not_write(self):
        path = self.note(body=LONG)
        initial = path.read_bytes()
        with patch.object(d, "call_ollama", side_effect=[json.dumps(DATA), "{}", "{}"]):
            with self.assertRaises(ValueError):
                d.distill_one(path, "fixture")
        self.assertEqual(initial, path.read_bytes())

    def test_time_scope_unknown_and_reject_marker(self):
        path = self.note()
        with self.assertRaises(ValueError):
            d.commit(d.prepare(path), dict(DATA, why=d.AI_END), "fixture")
        d.commit(d.prepare(path), dict(DATA, content_type="政策"), "fixture")
        self.assertIn("适用范围和时效待核", path.read_text())

    def test_preserve_indentation_markers_and_body_examples(self):
        source = "    第一行\n在正文里提到 ## 正文（原文） 的用法。\n" + d.AI_START + "\n示例\n" + d.AI_END
        path = self.note(body=source)
        for _ in range(2):
            d.commit(d.prepare(path), DATA, "fixture")
        self.assertEqual(d.prepare(path)["body"], source)

    def test_damaged_card_keeps_original(self):
        path = self.note()
        d.commit(d.prepare(path), DATA, "fixture")
        path.write_text(path.read_text().replace(d.AI_END, ""))
        initial = path.read_bytes()
        with self.assertRaises(ValueError):
            d.prepare(path)
        self.assertEqual(path.read_bytes(), initial)
