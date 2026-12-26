"""Read approved local manuscripts once. Both editions share source-line anchors."""
from __future__ import annotations

from dataclasses import dataclass, field
from html import escape
from pathlib import Path
import re
import struct
from urllib.parse import unquote

from study_book import BAD_XML, ORIGINAL, IMAGE, string


def relative_file(root, name, base=None):
    """No absolute paths, remote downloads, or symlinks out of the approved tree."""
    name = string(name, "文件名")
    if Path(name).is_absolute() or re.match(r"^[a-z]+:|^//", name, re.I):
        raise ValueError(f"请使用本地相对路径 {name}")
    for directory in (base or root, root):
        path = (directory / name).resolve()
        if path.is_relative_to(root) and path.is_file():
            return path
    raise ValueError(f"文件缺失或越出指定目录 {name}")


def dimensions(f):
    """Read the JPEG SOF marker without decoding a potentially very large image."""
    f.seek(2)
    while f.read(1) == b"\xff":
        marker = f.read(1)
        while marker == b"\xff":
            marker = f.read(1)
        size = int.from_bytes(f.read(2), "big")
        if size < 2:
            break
        if marker in (b"\xc0", b"\xc1", b"\xc2", b"\xc3"):
            _, height, width = struct.unpack(">BHH", f.read(5))
            return width, height
        f.seek(size - 2, 1)
    raise ValueError("JPEG 无尺寸")


TYPES = {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif",
         "mp4": "video/mp4", "mp3": "audio/mpeg"}


def identify(path):
    with path.open("rb") as f:
        head = f.read(24)
        try:
            if head.startswith(b"\x89PNG\r\n\x1a\n") and head[12:16] == b"IHDR":
                return "png", struct.unpack(">II", head[16:24])
            if head.startswith(b"\xff\xd8\xff"):
                return "jpg", dimensions(f)
            if head.startswith((b"GIF87a", b"GIF89a")):
                return "gif", struct.unpack("<HH", head[6:10])
            if head[4:8] == b"ftyp" and path.suffix.lower() == ".mp4":
                return "mp4", None
            if path.suffix.lower() == ".mp3" and (head.startswith(b"ID3") or
                    len(head) > 1 and head[0] == 255 and head[1] & 224 == 224):
                return "mp3", None
        except (struct.error, ValueError):
            pass
    raise ValueError(f"不支持或损坏的附件 {path.name}，请检查 PNG / JPEG / GIF / MP3 / MP4")


class Attachments:
    def __init__(self, root):
        self.root = root
        self.files = {}
        self.names = {}
        self.sizes = {}

    def add(self, path):
        if path not in self.names:
            ext, size = identify(path)
            key = f"m{len(self.files)+1}.{ext}"
            self.names[path] = key
            self.files[key] = path
            self.sizes[key] = size
        return self.names[path]

    def tag(self, match, parent):
        if match[1]:
            name, _, alt = match[1].partition("|")
            path = relative_file(self.root, name, self.root if (self.root / name).is_file() else parent)
        else:
            name, alt = match[3], match[2]
            name = re.sub(r'\s+"[^"]*"$', '', name).strip("<>")
            path = relative_file(self.root, unquote(name), parent)
        key = self.add(path)
        label = escape(alt if alt and not alt.isdigit() else path.stem)
        src = f'src="media/{key}"'
        if self.sizes[key]:
            w, h = self.sizes[key]
            return (f'<div class="plate"><div class="callout"><p><img {src} alt="{label}" '
                    f'width="{w}" height="{h}" loading="lazy" decoding="async"/></p></div></div>')
        tag = "video" if key.endswith(".mp4") else "audio"
        return (f'<{tag} controls="controls" preload="none" {src}>'
                f'<p>{label} · 请在离线网页中播放</p></{tag}>')


# Only recognized structural markers select a shorter route. Unfamiliar prose
# (including unrecognized headings) remains in the reading sequence by default.
HEADING = re.compile(r"^(#{1,6})\s+(.+)$")
TRANSCRIPT = re.compile(r"^#{1,6}\s+(?:附[：:]\s*)?(?:完整)?(?:录音整理稿|演讲逐字稿|演讲全文|逐字稿)(?:（.*）)?$")
STAMP = re.compile(r"^\[(?:\d{1,3}:)?\d{1,3}:\d{2}(?:[.,]\d+)?\]\s*")
DIVIDER = re.compile(r"^([-*_])\1{2,}$")
WIKI = re.compile(r"\[\[([^|\]]+)(?:\|([^]]+))?\]\]")
TABLE_RULE = re.compile(r"\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)+\|?")
FENCE = re.compile(r"^(\x60{3,}|~{3,})")
META = re.compile(r"<!--\s*wechat-ai:(?:start|end)\s*-->")


def inline(text, links):
    def link(m):
        target = links.get(m[1].split("#")[0])
        label = m[2] or m[1]
        return f'<a href="#src-{target}">{label}</a>' if target else label

    # Never execute embedded HTML, Markdown URLs, styles or script fragments.
    text = escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\x60([^\x60]+)\x60", r"<code>\1</code>", text)
    return WIKI.sub(link, text)


@dataclass
class Row:
    number: int
    kind: str
    text: str
    markup: str = ""
    level: int = 0


@dataclass
class Chapter:
    key: str
    title: str
    path: Path
    group: str
    options: dict
    rows: list = field(default_factory=list)
    reading: list = field(default_factory=list)
    label: str = ""

    def read(self, assets, links):
        lines = self.path.read_text(encoding="utf-8-sig").splitlines()
        if not lines or any(BAD_XML.search(s) for s in lines):
            raise ValueError(f"{self.path.name} 为空或含非法控制字符")
        front = 0
        if lines[0].strip() == "---":
            front = next((i for i, s in enumerate(lines[1:], 2) if s.strip() in ("---", "...")), 0)
        fence = ""
        for n, raw in enumerate(lines, 1):
            text = raw.strip()
            mark = FENCE.match(text)
            if n <= front:
                row = Row(n, "metadata", raw)
            elif fence:
                row = Row(n, "literal", raw)
                if re.fullmatch(fence[0] + "{" + str(len(fence)) + ",}", text):
                    fence = ""
            elif mark:
                fence = mark[1]
                row = Row(n, "literal", raw)
            elif not text or text in ("<details>", "</details>") or META.fullmatch(text):
                continue
            elif text.startswith("<summary>") and text.endswith("</summary>"):
                row = Row(n, "summary", text[9:-10].removeprefix("展开：").removeprefix("展开"))
            elif IMAGE.search(text):
                try:
                    pieces = []
                    pos = 0
                    for m in IMAGE.finditer(text):
                        before = text[pos:m.start()]
                        if before.strip():
                            pieces.append('<p class="prose">' + inline(before, links) + '</p>')
                        pieces.append(assets.tag(m, self.path.parent))
                        pos = m.end()
                    if text[pos:].strip():
                        pieces.append('<p class="prose">' + inline(text[pos:], links) + '</p>')
                    if "![" in IMAGE.sub("", text) or "<img" in text.lower():
                        raise ValueError("未识别的内嵌图片")
                    row = Row(n, "picture" if IMAGE.fullmatch(text) else "mixed", text, "".join(pieces))
                except ValueError as exc:
                    raise ValueError(f"{self.path.name} 第 {n} 行 · {exc}") from exc
            elif "![" in text or re.search(r"<(?:img|video|audio)\b", text, re.I):
                raise ValueError(f"{self.path.name} 第 {n} 行 · 请先转为本地 Markdown 附件")
            elif HEADING.fullmatch(text):
                mark, name = HEADING.fullmatch(text).groups()
                row = Row(n, "heading", name, level=len(mark))
            elif DIVIDER.fullmatch(text):
                row = Row(n, "rule", text)
            elif text.startswith("|") and text.count("|") >= 2:
                row = Row(n, "separator" if TABLE_RULE.fullmatch(text) else "cells", text)
            elif text.startswith(">"):
                row = Row(n, "passage", text.lstrip("> "))
            elif text.startswith(("- ", "* ")):
                row = Row(n, "point", text[2:])
            else:
                row = Row(n, "prose", text)
            self.rows.append(row)
        content = [r for r in self.rows if r.kind != "metadata"]
        if not content:
            raise ValueError(f"{self.path.name} 没有正文")
        if type(self.options.get("original_only", False)) is not bool:
            raise ValueError("original_only 应为布尔值")
        if self.options.get("auto_title"):
            self.title = next((r.text for r in content if r.level == 1), self.title)
        if not self.options.get("original_only"):
            self.reading = self.select(content, lines)

    def select(self, rows, lines):
        opts = self.options.get("reading", {})
        if not isinstance(opts, dict) or set(opts) - {"start", "stop", "plates", "label", "captions"}:
            raise ValueError(f"{self.title} 的 reading 设置无效")
        self.label = string(opts["label"], "label") if "label" in opts else ""

        def boundary(name):
            token = string(opts[name], name)
            found = [i for i, row in enumerate(rows) if lines[row.number-1].strip() == token]
            if len(found) != 1:
                raise ValueError(f"{self.title} 请指定唯一的 {name} 分隔行 {token}")
            return found[0]

        if "start" in opts or "stop" in opts:
            start = boundary("start") + 1 if "start" in opts else 0
            stop = boundary("stop") if "stop" in opts else len(rows)
            rows = rows[start:stop]
        else:
            matches = [i for i, row in enumerate(rows) if row.kind == "heading" and
                       (ORIGINAL.fullmatch(lines[row.number-1].strip()) or
                        TRANSCRIPT.fullmatch(lines[row.number-1].strip()))]
            if len(matches) == 1:
                i = matches[0]
                # WeChat's body may itself have H2 or H1 headings.
                if rows[i].text == "正文（原文）":
                    rows = rows[i+1:]
                else:
                    stop = next((j for j in range(i+1, len(rows)) if
                                 rows[j].kind == "heading" and rows[j].level <= rows[i].level
                                 and rows[j].text in ("原始文件", "来源", "参考资料", "学习记录")), len(rows))
                    rows = rows[i+1:stop]
        if rows and rows[0].kind == "heading" and rows[0].level == 1 and rows[0].text == self.title:
            rows = rows[1:]
        rows = [r for r in rows if r.kind != "summary"]
        if "captions" in opts:
            numbers = opts["captions"]
            allowed = {b.number for a, b in zip(self.rows, self.rows[1:]) if
                       a.kind == "picture" and b.kind in ("prose", "passage", "point")}
            if not isinstance(numbers, list) or any(type(n) != int or n not in allowed for n in numbers):
                raise ValueError(f"{self.title} captions 仅可指定跟在图片后的图注行号")
            rows = [r for r in rows if r.number not in numbers]
        if "plates" in opts:
            # Placement is editorial and optional. Never guess that a paragraph
            # following an image is merely a caption.
            plates = opts["plates"]
            if not isinstance(plates, list):
                raise ValueError("plates 需要列表")
            by_line = {r.number: r for r in self.rows}
            rows = [r for r in rows if r.kind != "picture"]
            for pair in reversed(plates):
                if not isinstance(pair, list) or len(pair) != 2 or any(type(x) != int for x in pair):
                    raise ValueError("每张插图请指定 [图片行号, 放在哪一行后]")
                image, after = pair
                positions = [j for j, r in enumerate(rows) if r.number == after]
                if not positions or image not in by_line or by_line[image].kind != "picture" or by_line[image] in rows:
                    raise ValueError(f"{self.title} 插图或位置无效 {pair}")
                rows.insert(positions[0]+1, by_line[image])
        # Compress only runs of adjacent, standalone slides. All are still in the original.
        selected = []
        for row in rows:
            if "plates" not in opts and row.kind == "picture" and selected and selected[-1].kind == "picture":
                continue
            selected.append(row)
        if not any(r.kind not in ("rule", "separator") for r in selected):
            raise ValueError(f"{self.title} 连读范围为空，请检查来源")
        return selected


    def render(self, idx, original, links):
        key = ("src-" if original else "flow-") + self.key
        prefix = "完整原文" if original else "第 " + idx + " 章"
        group = ("　/　" + self.group) if self.group else ""
        out = [f'<p class="kicker">{escape(prefix + group)}</p>']
        rows = self.rows if original else self.reading
        if not original or not any(r.kind == "heading" and r.level == 1 for r in rows):
            out.append(f"<h1>{escape(self.title)}</h1>")
        if not original and self.label:
            out.append(f'<p class="byline">{escape(self.label)}</p>')

        table = False
        for row in rows:
            kind, text = row.kind, row.text
            anchor = f'id="{key}-l{row.number}"'
            if table and kind not in ("cells", "separator"):
                out.append("</tbody></table>")
                table = False
            if kind == "separator" and table:
                out.append(f'<tr {anchor} class="separator"><td></td></tr>')
            elif kind == "cells":
                if not table:
                    out.append("<table><tbody>")
                    table = True
                cells = re.split(r"(?<!\\)\|", text[1:].removesuffix("|"))
                out.append(f'<tr {anchor}>' + "".join(
                    "<td>" + inline(c.replace("\\|", "|").strip(), links) + "</td>" for c in cells) + "</tr>")
            elif kind == "heading":
                level = min(3, row.level) if original else (2 if row.level <= 3 else 3)
                out.append(f'<h{level} class="section" {anchor}>{inline(text, links)}</h{level}>')
            elif row.markup:
                out.append(f'<div {anchor}>{row.markup}</div>')
            elif kind == "rule":
                out.append(f"<hr {anchor}/>")
            elif kind in ("metadata", "literal"):
                out.append(f'<div class="{kind}" {anchor}>{escape(text)}</div>')
            else:
                if not original and kind == "prose":
                    text = STAMP.sub("", text)
                    if not text:
                        continue
                if not original and kind == "point":
                    kind = "prose"
                tag = "h3" if kind == "summary" else "p"
                out.append(f'<{tag} class="{kind}" {anchor}>{inline(text, links)}</{tag}>')
        if table:
            out.append("</tbody></table>")
        return key, "\n".join(out)


def collect(parts, project, root):
    chapters, seen, names = [], set(), {}
    for part in parts:
        for spec in part["items"]:
            path = Path(spec["path"]).resolve()
            if path in seen:
                raise ValueError(f"原稿重复 {path.name}")
            if not path.is_file() or not path.is_relative_to(project) or not path.is_relative_to(root):
                raise ValueError(f"请检查原稿路径及项目范围 {path.name}")
            if path.suffix.lower() not in (".txt", ".md", ".markdown"):
                raise ValueError(f"不支持的原稿 {path.name}")
            seen.add(path)
            key = f"n{len(seen)}"
            for alias in (path.stem, path.name, path.relative_to(root).as_posix(),
                          path.relative_to(root).with_suffix("").as_posix()):
                alias = escape(alias)
                names[alias] = key if names.get(alias, key) == key else None
            chapters.append(Chapter(key, string(spec["title"], "篇名"), path,
                                    part.get("title", ""), spec))
    if not chapters:
        raise ValueError("没有可读原稿")
    assets = Attachments(root)
    for chapter in chapters:
        chapter.read(assets, names)
    if not any(c.reading for c in chapters):
        raise ValueError("至少需要一篇连读正文")
    return chapters, assets, names
