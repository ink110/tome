"""Publish one manuscript as a continuous offline reader and a native EPUB 3."""
from base64 import b64encode
from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from urllib.parse import quote
import uuid
import xml.etree.ElementTree as ET
import zipfile

from continuous import collect, identify, TYPES
import study_book
import study_render as render

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def resource(ext):
    return (ASSETS / ("continuous" + ext)).read_text(encoding="utf-8")


def mime(filename):
    return TYPES[filename.split(".")[-1]]


class Book:
    def __init__(self, title, author, chapters, assets, names, guide=None):
        self.title, self.author = title, author
        self.chapters, self.assets = chapters, assets
        self.pages, self.titles, self.owners = {}, {}, {}
        self.groups, self.parts = [], {}
        for original, section, label in [(False, "flow", "连读正文"), (True, "source", "完整原文")]:
            keys = []
            for chapter in chapters:
                if not original and not chapter.reading:
                    continue
                i = len(keys) + 1
                key, body = chapter.render(f"{i:02}", original, names)
                self.add(key, chapter.title, body)
                self.parts[key] = chapter.group
                keys.append(key)
            self.groups.append((section, label, keys))
        if guide:
            self.add_guide(guide)
        for key, body in self.pages.items():
            for anchor in re.findall(r'href="#([^"]+)"', body):
                if anchor not in self.owners:
                    raise ValueError(f"{key} 找不到引用位置 {anchor}")

    def add(self, key, title, body):
        ET.fromstring("<article>" + body + "</article>")
        self.titles[key], self.pages[key] = title, body
        for anchor in [key] + re.findall(r' id="([^"]+)"', body):
            if anchor in self.owners:
                raise ValueError(f"重复锚点 {anchor}")
            self.owners[anchor] = key

    def add_guide(self, path):
        plan = json.loads(path.read_text(encoding="utf-8-sig"))
        pages, images = study_book.compose(plan, path.parent, include_appendix=False)
        refs = {c.path: c.key for c in self.chapters}
        targets = {}
        for spec in plan["sources"]:
            src = (path.parent / spec["path"]).resolve()
            if src not in refs:
                raise ValueError(f"导读需要列入同一份原稿 {src.name}")
            targets[spec["id"]] = refs[src]
        media = {k: "media/" + self.assets.add(v) for k, v in images.items()}
        links = {p.id: "#" + p.id for p in pages}
        links["home"] = "#" + self.groups[0][2][0]
        groups = {"主题导读": [], "判断与例外": [], "回顾与练习": [], "参考答案": []}
        for page in pages:
            if page.id in ("home", "sources"):
                continue
            if page.id.startswith("ch"):
                groups["主题导读"].append(page.id)
                # Recall and practice already exist on the dedicated review page.
                page.blocks = [b for b in page.blocks if b.kind not in ("recall", "link", "next")
                               and b.target != "home"]
                for b in page.blocks:
                    if b.kind == "back":
                        ref = re.fullmatch(r"src-(.+)-l(\d+)", b.target)
                        links[b.target] = f"#src-{targets[ref[1]]}-l{ref[2]}"
            elif page.id == "quick":
                groups["判断与例外"].append(page.id)
            elif page.id.startswith("answer"):
                groups["参考答案"].append(page.id)
            else:
                groups["回顾与练习"].append(page.id)
            body = render.content(page, links, media)
            body = body.replace('class="group"', 'class="kicker"').replace('class="image"', 'class="plate"')
            body = body.replace("返回阅读地图", "回到连读正文")
            body = re.sub(r'<p class="quote">(.*?)</p>\s*<p class="back"><a href="(#[^"]+)">.*?</a></p>',
                          r'<p class="quote"><a class="citation" href="\2" title="查看原文">\1</a></p>', body)
            self.add(page.id, render.page_title(page), body)
        self.groups.extend(("guide", label, keys) for label, keys in groups.items() if keys)

    def html(self, output, cover):
        files = dict(self.assets.files)
        if cover:
            files["cover." + identify(cover)[0]] = cover
        # A small sample travels as one HTML. Large collections use lazy-loaded
        # siblings, so opening a chapter does not decode hundreds of pictures.
        sidecar = sum(p.stat().st_size for p in files.values()) > 8 * 1024**2
        if sidecar:
            folder = output.with_suffix(".media")
            folder.mkdir()
            for name, path in files.items():
                shutil.copyfile(path, folder / name)

        def url(key):
            if sidecar:
                return f"{quote(folder.name)}/{key}"
            return f"data:{mime(key)};base64," + b64encode(files[key].read_bytes()).decode()

        pages, menu = [], []
        for section in ("flow", "source", "guide"):
            hidden = "" if section == "flow" else " hidden"
            pages.append(f'<main id="{section}"{hidden}>')
            menu.append(f'<nav data-for="{section}" hidden>')
            for mode, label, keys in self.groups:
                if mode != section:
                    continue
                if mode == "guide":
                    menu.append(f"<h2>{label}</h2>")
                previous = None
                for idx, key in enumerate(keys, 1):
                    if mode != "guide":
                        part = self.parts[key]
                        if part and part != previous:
                            menu.append(f"<h2>{escape(part)}</h2>")
                        previous = part
                    menu.append(f'<a href="#{key}"><span>{idx:02}</span>{escape(self.titles[key])}</a>')
                    pages.append(f'<article id="{key}">{self.pages[key]}</article>')
            pages.append("</main>")
            menu.append("</nav>")
        jacket = ""
        if cover:
            jacket = f'<img width="52" height="78" src="{url("cover." + identify(cover)[0])}" alt="封面"/>'
        values = dict(TITLE=escape(self.title), AUTHOR=escape(self.author or "Tome"),
                      CSS=resource(".css") + resource("-web.css"), COUNT=str(len(self.groups[0][2])),
                      PAGES=re.sub(r'src="media/([^"]+)"', lambda m: f'src="{url(m[1])}"', "\n".join(pages)),
                      JS=resource(".js"), COVER=jacket, TOC="\n".join(menu),
                      GUIDE='<button data-for="guide">主题导读</button>' if len(self.groups) > 2 else "")
        text = re.sub(r"\{\{([A-Z]+)\}\}", lambda m: values[m[1]], resource(".html"))
        output.write_text(text, encoding="utf-8")

    def navigation(self, uid):
        toc, ncx = [], []
        for i, (_, label, keys) in enumerate(self.groups):
            toc.append(f'<li><span>{label}</span><ol>')
            ncx.append(f'<navPoint id="group{i}"><navLabel><text>{label}</text></navLabel>'
                       f'<content src="text/{keys[0]}.xhtml"/>')
            for j, key in enumerate(keys, 1):
                title = f"{j:02}　{escape(self.titles[key])}"
                toc.append(f'<li><a href="text/{key}.xhtml">{title}</a></li>')
                ncx.append(f'<navPoint id="point-{key}"><navLabel><text>{title}</text></navLabel>'
                           f'<content src="text/{key}.xhtml"/></navPoint>')
            toc.append('</ol></li>')
            ncx.append('</navPoint>')
        nav = ('<nav epub:type="toc" id="toc"><h1>目录</h1><ol>' + "".join(toc) + '</ol></nav>'
               '<nav epub:type="landmarks" hidden="hidden"><h2>阅读</h2><ol><li>'
               '<a epub:type="bodymatter" href="text/{first}.xhtml">正文</a></li></ol></nav>')
        nav = nav.replace("{first}", self.groups[0][2][0])
        old = render.XML + f"""<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">
<head><meta name="dtb:uid" content="{uid}"/><meta name="dtb:depth" content="2"/>
<meta name="dtb:totalPageCount" content="0"/><meta name="dtb:maxPageNumber" content="0"/></head>
<docTitle><text>{escape(self.title)}</text></docTitle><navMap>{''.join(ncx)}</navMap></ncx>"""
        return render.xhtml("目录", nav, "study.css"), old

    def epub(self, output, cover):
        uid = uuid.uuid4().urn
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        nav, ncx = self.navigation(uid)
        manifest, spine = [], []
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
            z.writestr("META-INF/container.xml", render.CONTAINER)

            def add(key, name, kind, data, props=""):
                if isinstance(data, Path):
                    z.write(data, "OEBPS/" + name, compress_type=zipfile.ZIP_STORED)
                else:
                    if kind.endswith("+xml"):
                        ET.fromstring(data)
                    z.writestr("OEBPS/" + name, data)
                attr = f' properties="{props}"' if props else ""
                manifest.append(f'<item id="{key}" href="{name}" media-type="{kind}"{attr}/>')

            add("nav", "nav.xhtml", "application/xhtml+xml", nav, "nav")
            add("ncx", "toc.ncx", "application/x-dtbncx+xml", ncx)
            add("style", "study.css", "text/css", resource(".css"))
            meta = ""
            if cover:
                front = "cover." + identify(cover)[0]
                add("cover-image", front, mime(front), cover, "cover-image")
                body = f'<div class="cover"><img src="../{front}" alt="{escape(self.title)}"/></div>'
                add("cover", "text/cover.xhtml", "application/xhtml+xml", render.xhtml("封面", body))
                spine.append('<itemref idref="cover"/>')
                meta = '<meta name="cover" content="cover-image"/>'
            for i, (name, path) in enumerate(self.assets.files.items()):
                add(f"m{i}", "media/" + name, mime(name), path)

            def link(match):
                anchor = match[1]
                owner = self.owners[anchor]
                suffix = "" if owner == anchor else "#" + anchor
                return f'href="{owner}.xhtml{suffix}"'

            for key, text in self.pages.items():
                body = re.sub(r'href="#([^"]+)"', link, text).replace('src="media/', 'src="../media/')
                body = re.sub(r' width="\d+" height="\d+" loading="lazy" decoding="async"', "", body)
                page = render.xhtml(self.titles[key], f'<div id="{key}">{body}</div>')
                add(key, f"text/{key}.xhtml", "application/xhtml+xml", page)
                attr = "" if key.startswith(("flow-", "src-")) else ' linear="no"'
                spine.append(f'<itemref idref="{key}"{attr}/>')
            if self.author:
                meta += f"<dc:creator>{escape(self.author)}</dc:creator>"
            opf = render.XML + f"""<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="uid">{uid}</dc:identifier>
<dc:title>{escape(self.title)}</dc:title><dc:language>zh-CN</dc:language>{meta}
<meta property="dcterms:modified">{now}</meta></metadata>
<manifest>{''.join(manifest)}</manifest><spine toc="ncx">{''.join(spine)}</spine></package>"""
            ET.fromstring(opf)
            z.writestr("OEBPS/content.opf", opf)

    def archive(self, target):
        with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for chapter in self.chapters:
                z.write(chapter.path, chapter.path.relative_to(self.assets.root).as_posix())
            for path in self.assets.files.values():
                if path.is_relative_to(self.assets.root):
                    z.write(path, path.relative_to(self.assets.root).as_posix(), compress_type=zipfile.ZIP_STORED)



def publish(args, config, parts, project, title, author, subtitle, default_dir, markdown):
    project = Path(project).resolve()
    root = Path(args.vault).expanduser().resolve() if args.vault else project
    chapters, assets, names = collect(parts, project, root)
    guide = Path(args.guide).expanduser().resolve() if args.guide else None
    book = Book(study_book.string(title, "书名"), author, chapters, assets, names, guide)
    print(f"连读 {len(book.groups[0][2])} 篇 · 完整原文 {len(chapters)} 篇 · 本地附件 {len(assets.files)} 份")
    cover_name = args.cover or config.get("cover")
    cover = Path(cover_name).expanduser().resolve() if cover_name and not args.no_cover else None
    if cover and identify(cover)[0] not in ("png", "jpg"):
        raise ValueError("封面请使用 PNG 或 JPEG")
    if args.check:
        return

    outputs = {}

    def target(kind, name, suffix):
        dest = Path(name).expanduser().absolute()
        if dest.suffix.lower() != suffix or dest.exists() or dest.is_symlink():
            raise ValueError(f"请指定空闲的 {suffix} 文件 {dest}")
        outputs[kind] = dest
        return dest

    epub = args.out or config.get("out")
    web = args.html_out or config.get("html_out")
    if epub or not web:
        if not epub and (Path(title).name != title or title in (".", "..")):
            raise ValueError("请通过 --out 指定安全的输出文件名")
        dest = target("epub", epub or default_dir() / (title + ".epub"), ".epub")
        web = web or dest.with_suffix(".html")
    target("html", web, ".html")
    if args.originals_out:
        target("originals", args.originals_out, ".zip")
    md = args.md_out or config.get("md_out")
    if md and not args.no_md:
        target("markdown", md, ".md")

    # Build every file outside the destination. Exclusive creation also protects
    # existing manuscripts and sibling media folders against concurrent builds.
    with TemporaryDirectory(prefix="tome-read-") as tmp:
        temp = Path(tmp)
        if not cover and not args.no_cover:
            from make_cover import render as make_cover
            try:
                cover = make_cover(temp / "jacket.png", title=title, subtitle=subtitle, author=author,
                                   style=config.get("cover_style", "focus"))
            except (OSError, ValueError) as exc:
                if "cover_style" in config:
                    raise
                print(f"未生成书名封面，使用通用封面。{exc}")
                cover = ASSETS / "study-cover.png"
        staged = {}
        for kind, dest in outputs.items():
            folder = temp / kind
            folder.mkdir()
            path = folder / dest.name
            if kind == "epub":
                book.epub(path, cover)
            elif kind == "html":
                book.html(path, cover)
                sidecar = path.with_suffix(".media")
                if sidecar.exists():
                    staged[dest.with_suffix(".media")] = sidecar
            elif kind == "originals":
                book.archive(path)
            elif kind == "markdown":
                path.write_text(markdown(), encoding="utf-8")
            staged[dest] = path
        for dest in staged:
            if dest.is_symlink() or dest.exists():
                raise ValueError(f"不会覆盖已有文件或目录 {dest}")
        for dest, src in staged.items():
            dest.parent.mkdir(exist_ok=True, parents=True)
            if src.is_dir():
                shutil.copytree(src, dest)
            else:
                with src.open("rb") as f, dest.open("xb") as out:
                    shutil.copyfileobj(f, out)
            print("已生成", dest)
