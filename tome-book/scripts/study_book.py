#!/usr/bin/env python3
"""Build a question-led reading edition from an editor's plan and local evidence."""
from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass, field
import json
import tempfile
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

from study_render import Page, epub, html_book, index_links, markdown, reading_map

ASSETS = Path(__file__).resolve().parents[1] / "assets"
ORIGINAL = re.compile(r"^#{1,6}\s*(?:正文（原文）|(?:附[：:]\s*)?(?:完整|原文|原始)?口播稿(?:[（(].*[）)])?)\s*$")
IMAGE = re.compile(r"!\[\[([^]\n]+)\]\]|!\[([^]\n]*)\]\((<[^>]+>|[^)\n]+)\)")
BAD_XML = re.compile(r"[\x00-\x08\x0b-\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def string(value, where):
    if not isinstance(value, str) or not value.strip() or BAD_XML.search(value):
        raise ValueError(f"{where} 需要非空文本，不能含非法控制字符")
    return value.strip()


def record(obj, where, required, optional=""):
    if not isinstance(obj, dict):
        raise ValueError(f"{where} 需要一个对象")
    unknown = set(obj) - set((required + " " + optional).split())
    if unknown:
        raise ValueError(f"{where} 未知字段 {sorted(unknown)}")
    for key in required.split():
        string(obj.get(key), where + "." + key)
    return obj


def entries(obj, key):
    rows = obj.get(key)
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{key} 需要非空列表")
    return rows


def local(root, name, base=None):
    name = string(name, "文件路径")
    path = ((base or root) / name).resolve()
    if Path(name).is_absolute() or not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"文件缺失或不在方案目录内，请核对相对路径 {name}")
    return path


def media(path, assets):
    with path.open("rb") as f:
        data = f.read(16)
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        ext = "png"
    elif data.startswith(b"\xff\xd8\xff"):
        ext = "jpg"
    else:
        raise ValueError(f"图片需为 PNG 或 JPEG，无法识别 {path.name}")
    for key, existing in assets.items():
        if existing == path:
            return key
    key = f"image{len(assets) + 1}.{ext}"
    assets[key] = path
    return key


def original_rows(path, spec):
    """Keep source line numbers, never match an AI summary as a transcript."""
    if path.suffix.lower() not in (".txt", ".md", ".markdown"):
        raise ValueError(f"只支持 Markdown 或纯文本来源 {path.name}")
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    start, end = 0, len(lines)
    if lines and lines[0].strip() == "---":
        try:
            start = lines.index("---", 1) + 1
        except ValueError:
            raise ValueError(f"{path.name} 的文件头没有结束")

    def marker(key):
        value = string(spec[key], key)
        found = [i for i in range(start, end) if lines[i].strip() == value]
        if len(found) != 1:
            raise ValueError(f"{path.name} 需要唯一的 {key} 行 {value}")
        return found[0]

    if "start" in spec:
        start = marker("start") + 1
    else:
        hits = [i for i in range(start, end) if ORIGINAL.fullmatch(lines[i].strip())]
        if len(hits) == 1:
            start = hits[0] + 1
        elif hits or spec.get("whole") is not True or any(
                "wechat-ai:" in line or line.startswith(("## 核心观点速览", "## 学习记录"))
                for line in lines[start:]):
            raise ValueError(f"{path.name} 无法确定原文，请用 start 指定分隔行，纯原稿可用 whole")
    if "stop" in spec:
        end = marker("stop")
    rows = [(i + 1, lines[i].strip()) for i in range(start, end) if lines[i].strip()]
    if not rows or any(BAD_XML.search(s) for _, s in rows):
        raise ValueError(f"{path.name} 原文为空或含非法控制字符")
    return rows


@dataclass
class Source:
    id: str
    title: str
    path: Path
    rows: list
    url: str = ""
    kind: str = "原稿"
    returns: dict = field(default_factory=lambda: defaultdict(list))

    def cite(self, quote, line, chapter, label):
        hit = self.rows[0]
        if line is not None and (type(line) is not int or line < 1):
            raise ValueError(f"{self.title} 的 line 应为正整数")
        if quote or line is not None:
            matches = [(n, s) for n, s in self.rows
                       if (line is None or line == n) and quote in s]
            if not matches:
                raise ValueError(f"{self.title} 未在原文找到原句或指定行 {quote!r}，请核对出处或改作案例转述")
            if len(matches) != 1:
                raise ValueError(f"{self.title} 该句出现多次，请用 line 指明原文件行号")
            hit = matches[0]
        n, text = hit
        self.returns[n].append((chapter, label))
        stamp = re.match(r"^\[([0-9:]+)\]", text)
        loc = stamp[1] if stamp else f"第 {n} 行"
        return f"src-{self.id}-l{n}", loc

    def appendix(self, root, assets):
        page = Page(f"src-{self.id}", self.title, "原始资料")
        scope = {"原稿": "以下为来源文本，保留原顺序。", "摘录": "仅收录选段，完整语境请查原出处。",
                 "整理稿": "以下是整理稿，转述和编辑判断不作原话引用。", "实测记录": "以下为本次核查记录，结论限于所列样本。"}
        page.add("note", scope[self.kind] + "点引用处的返回链接可回到案例。")
        if self.url:
            page.add("external", "打开原始来源", self.url)
        for n, text in self.rows:
            anchor = f"src-{self.id}-l{n}"
            pos = 0
            chunks = []
            for m in IMAGE.finditer(text):
                if text[pos:m.start()].strip():
                    chunks.append(("source", text[pos:m.start()].strip(), ""))
                if m[1]:
                    name, _, alt = m[1].partition("|")
                    base = root if (root / name).is_file() else self.path.parent
                else:
                    name, alt = unquote(m[3].strip("<>")), m[2]
                    base = self.path.parent
                image = media(local(root, name, base), assets)
                chunks.append(("image", alt if alt and not alt.isdigit() else "原文配图", image))
                pos = m.end()
            if text[pos:].strip():
                chunks.append(("source", text[pos:].strip(), ""))
            for j, (kind, value, target) in enumerate(chunks):
                if kind == "source" and ("![" in value or "<img" in value.lower()):
                    raise ValueError(f"{self.title} 第 {n} 行有未识别的配图，请整理成独立的本地图或改用保留版")
                page.add(kind, value, target, anchor if j == 0 else "")
            for target, label in self.returns.get(n, []):
                page.add("back", "回到 " + label, target)
        page.add("link", "查看全部来源", "sources")
        return page


def sources(plan, root):
    result = {}
    seen = set()
    for spec in entries(plan, "sources"):
        record(spec, "来源", "id title path", "start stop url whole kind")
        sid = spec["id"]
        if not re.fullmatch(r"[A-Za-z0-9_-]+", sid) or sid.lower() in seen:
            raise ValueError(f"来源编号需唯一（忽略大小写），只用英文字母、数字、短横线或下划线 {sid}")
        seen.add(sid.lower())
        if "whole" in spec and type(spec["whole"]) is not bool:
            raise ValueError(f"{sid} 的 whole 需要布尔值")
        path = local(root, spec["path"])
        url = string(spec["url"], "url") if "url" in spec else ""
        if url:
            parts = urlsplit(url)
            if (parts.scheme not in ("https", "http") or not parts.hostname or
                    parts.username is not None or re.search(r'[\s<>"\\]', url)):
                raise ValueError(f"{sid} 来源网址无效")
        kind = spec.get("kind", "原稿")
        if kind not in ("原稿", "摘录", "整理稿", "实测记录"):
            raise ValueError(f"{sid} 请标明原稿、摘录、整理稿或实测记录")
        result[sid] = Source(sid, spec["title"], path, original_rows(path, spec), url, kind)
    return result


def compose(plan, root, *, include_appendix=True):
    record(plan, "全书", "title author opening", "cover cover_design sources chapters")
    if "cover_design" in plan:
        design = plan["cover_design"]
        record(design, "封面设计", "", "style subtitle author kicker year accent")
        from make_cover import template
        if any(not isinstance(v, str) for v in design.values()):
            raise ValueError("封面设计参数应为文本")
        template(plan["title"], **design)
    refs = sources(plan, root)
    assets = {}
    chapters = entries(plan, "chapters")
    home = Page("home", plan["title"], "开始阅读")
    home.add("note", plan["author"])
    home.add("lead", plan["opening"])
    home.add("route", "快速阅读　·　先看判断与例外", "quick")
    home.add("route", "深度阅读　·　跟着案例做决定", "ch1")
    home.add("route", "复习与实践　·　换个场景试试", "review")
    home.add("sub", "从一个问题开始")
    quick = Page("quick", "判断与例外", "快速阅读")
    review = Page("review", "合上书，还能想起来吗？", "复习与实践")
    review.add("lead", "先用自己的话回答，再点开新场景。明天回来，从最难解释的那个问题开始。")
    index = Page("sources", "按来源查原文", "查证")
    for source in refs.values():
        index.add("link", source.title, "src-" + source.id)
    deep, tasks, answers = [], [], []
    for i, item in enumerate(chapters, 1):
        record(item, f"第 {i} 章", "label question rule limit action recall", "cases practice intro bridge")
        label = f"{i:02d}　{item['label']}"
        chapter, task, answer = f"ch{i}", f"try{i}", f"answer{i}"
        home.add("link", f"{i:02d}　{item['question']}", chapter)
        quick.add("sub", label)
        quick.add("rule", item["rule"])
        quick.add("limit", item["limit"])
        quick.add("link", item["question"], chapter)
        review.add("sub", label)
        review.add("text", item["recall"])
        review.add("link", "换个场景做判断", task)
        page = Page(chapter, item["question"], "深度阅读　/　" + label)
        if "intro" in item:
            page.add("lead", string(item["intro"], label + ".intro"))
        for j, case in enumerate(entries(item, "cases"), 1):
            record(case, label, "source text", "quote line image caption")
            src = refs.get(case["source"])
            if src is None:
                raise ValueError(f"{label} 找不到来源 {case['source']}")
            anchor = f"{chapter}-case{j}"
            quote = string(case["quote"], "quote") if "quote" in case else ""
            if "line" in case and case["line"] is None:
                raise ValueError(f"{label} 的 line 不可为空")
            target, loc = src.cite(quote, case.get("line"), anchor, label)
            page.add("note", f"案例转述　/　{src.title}", anchor=anchor)
            for paragraph in re.split(r"\n\s*\n", case["text"].strip()):
                page.add("text", paragraph)
            if "image" in case or "caption" in case:
                page.add("image", string(case.get("caption"), "图注"),
                         media(local(root, case.get("image")), assets))
            if quote:
                if src.kind == "整理稿":
                    raise ValueError(f"{label} 整理稿不能当原话引用，请用 line 定位或改用原稿")
                page.add("quote", quote)
            page.add("back", f"核对原文　·　{loc}" if quote or "line" in case else "查阅来源", target)
        page.add("sub", "编辑归纳")
        page.add("rule", item["rule"])
        page.add("limit", item["limit"])
        page.add("sub", "下一次可以这样做")
        page.add("text", item["action"])
        if "bridge" in item:
            page.add("text", string(item["bridge"], label + ".bridge"))
        page.add("recall", item["recall"])
        page.add("link", "试一题　·　" + item["label"], task)
        if i < len(chapters):
            page.add("next", "继续下一章", f"ch{i+1}")
        else:
            page.add("next", "读完了，试着回忆", "review")
        deep.append(page)

        test = record(item.get("practice"), label + " 练习", "scene answer change revised")
        prompt = Page(task, label, "复习与实践　/　虚构练习")
        prompt.add("lead", test["scene"])
        prompt.add("text", "先说出你的选择，再指出最支持它的那条观察。")
        prompt.add("sub", "只改一个条件")
        prompt.add("text", test["change"])
        prompt.add("text", "原来的判断还成立吗？先说理由，再看参考。")
        prompt.add("route", "看两次判断的依据", answer)
        prompt.add("back", "返回复习页", "review")
        tasks.append(prompt)
        key = Page(answer, label, "参考判断")
        key.add("sub", "最初的场景")
        key.add("text", test["answer"])
        key.add("sub", "条件改变后")
        key.add("text", test["revised"])
        key.add("link", "回到问题，再试一次", task)
        key.add("link", "重读案例", chapter)
        if i < len(chapters):
            key.add("next", "继续下一题", f"try{i+1}")
        else:
            key.add("next", "回到复习页", "review")
        answers.append(key)
    home.add("link", "按来源查原文", "sources")
    quick.add("next", "用新场景检验判断", "review")
    original = [src.appendix(root, assets) for src in refs.values()] if include_appendix else []
    pages = [home, *deep, quick, review, *tasks, *answers, index, *original]
    for page in pages[1:]:
        page.add("back", "返回阅读地图", "home")
    return pages, assets


def draft(path, notes):
    if not notes:
        raise ValueError("--init 后需指定要编入的原稿路径")
    refs = []
    for i, name in enumerate(notes, 1):
        file = Path(name).expanduser().resolve()
        if not file.is_file() or not file.is_relative_to(path.parent.resolve()):
            raise ValueError(f"请将方案放在全部素材的公共父目录内 {name}")
        spec = {"id": f"s{i}", "title": file.stem, "path": file.relative_to(path.parent.resolve()).as_posix()}
        rows = file.read_text(encoding="utf-8-sig").splitlines()
        if not any(ORIGINAL.fullmatch(row.strip()) for row in rows):
            spec["whole"] = False
        refs.append(spec)
    return {"title": "", "author": "", "opening": "", "sources": refs, "chapters": [
        {"label": "", "question": "", "cases": [{"source": "s1", "text": ""}],
         "rule": "", "limit": "", "action": "", "recall": "",
         "practice": {"scene": "", "answer": "", "change": "", "revised": ""}}]}


def build(args):
    path = Path(args.config or args.init).expanduser().absolute()
    outputs = {}

    def target(value, ext):
        dest = Path(value).expanduser().absolute()
        if dest.suffix.lower() != ext or dest.exists() or dest.is_symlink():
            raise ValueError(f"请指定未占用的 {ext} 文件 {dest}")
        return dest

    if args.init:
        if args.out or args.html_out or args.md_out or args.map_out or args.check or args.cover or args.cover_style:
            raise ValueError("--init 仅创建方案草稿")
        data = draft(path, args.notes)
        outputs[target(path, ".json")] = (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()
    else:
        if args.notes or ((args.cover or args.cover_style) and not (args.out or args.html_out)):
            raise ValueError("原稿路径仅用于 --init，封面用于 EPUB 或 HTML")
        if args.check and (args.out or args.html_out or args.md_out or args.map_out):
            raise ValueError("--check 仅校稿，不写输出")
        root = path.resolve().parent
        plan = json.loads(path.read_text(encoding="utf-8-sig"))
        pages, assets = compose(plan, root)
        index_links(pages)
        if args.cover:
            cover = Path(args.cover).expanduser()
        elif "cover" in plan and not args.cover_style:
            cover = local(root, plan["cover"])
        else:
            cover = None
        if cover:
            media(cover, {})
        if args.out or args.html_out:
            with tempfile.TemporaryDirectory(prefix="tome-study-") as temp:
                if not cover:
                    fields = {"author": plan["author"], **plan.get("cover_design", {})}
                    if args.cover_style:
                        fields["style"] = args.cover_style
                    try:
                        from make_cover import render
                        cover = render(Path(temp) / "cover.png", title=plan["title"], **fields)
                        print("已生成书名封面", fields.get("style", "focus"))
                    except (OSError, ValueError, ImportError) as exc:
                        if args.cover_style or "cover_design" in plan:
                            raise ValueError(f"未生成指定封面，请核对封面设置或提供本地图片。{exc}") from exc
                        print(f"使用通用封面。{exc}")
                        cover = ASSETS / "study-cover.png"
                if args.out:
                    outputs[target(args.out, ".epub")] = epub(pages, assets, plan["author"], cover)
                if args.html_out:
                    outputs[target(args.html_out, ".html")] = html_book(pages, assets, cover).encode()
        if args.md_out:
            dest = target(args.md_out, ".md")
            outputs[dest] = markdown(pages, assets, dest.parent).encode()
        if args.map_out:
            dest = target(args.map_out, ".md")
            if dest.resolve() in {p.resolve() for p in outputs}:
                raise ValueError("学习版与阅读地图需要不同的输出路径")
            outputs[dest] = reading_map(plan, root, dest.parent).encode()
        if not outputs and not args.check:
            raise ValueError("请选择 --check、--out、--html-out、--md-out 或 --map-out")
        cases = [c for ch in plan["chapters"] for c in ch["cases"]]
        print(f'学习版 · {len(plan["chapters"])} 章，{len(plan["sources"])} 份来源，'
              f'{sum("quote" in c for c in cases)} 处原文匹配，{len(assets)} 张配图')
        used = {c["source"] for c in cases}
        for ref in plan["sources"]:
            if ref["id"] not in used:
                print("仅收入原文区，正文未使用 ·", ref["title"])
    for dest, data in outputs.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as f:
            f.write(data)
        print("已写入", dest)
    if args.init:
        print("草稿待编辑。请核对原文范围，按问题填写章节后执行 --check。")
    if args.out:
        print("EPUB 已生成，交付前还需运行 epub_reader_check.py 并抽读。")


def main():
    parser = argparse.ArgumentParser(description="Tome 学习版 · 按问题串联案例、练习与原文")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--config", help="编辑完成的学习方案 JSON")
    action.add_argument("--init", help="从明确指定的原稿新建方案草稿 JSON")
    parser.add_argument("notes", nargs="*", help="--init 的原稿路径")
    parser.add_argument("--check", action="store_true", help="只核对方案与原文，不写文件")
    parser.add_argument("--out", help="微信读书 EPUB")
    jacket = parser.add_mutually_exclusive_group()
    jacket.add_argument("--cover", help="指定 EPUB 和 HTML 的封面 PNG/JPEG")
    jacket.add_argument("--cover-style", choices=("focus", "orbit", "fold", "classic"),
                        help="根据本书书名生成封面，优先于方案中的 cover")
    parser.add_argument("--html-out", help="离线交互试读 HTML")
    parser.add_argument("--map-out", help="按章列出问题、判断、适用边界和本地来源的 Markdown 阅读地图")
    parser.add_argument("--md-out", help="学习版 Markdown")
    try:
        build(parser.parse_args())
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
