"""One set of reading routes, with native links in EPUB, HTML and Markdown."""
from __future__ import annotations

from base64 import b64encode
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html import escape as esc
import io
import os
from pathlib import Path
import re
from urllib.parse import quote
import uuid
import xml.etree.ElementTree as ET
import zipfile

ASSETS = Path(__file__).resolve().parents[1] / "assets"
LINKS = {"link", "route", "next", "back", "external"}
LABELS = {"limit": "适用边界", "quote": "原文", "recall": "停一下，试着回忆"}


@dataclass
class Block:
    kind: str
    text: str
    target: str = ""
    anchor: str = ""


@dataclass
class Page:
    id: str
    title: str
    group: str
    blocks: list = field(default_factory=list)

    def add(self, *args, **kwargs):
        self.blocks.append(Block(*args, **kwargs))


def filename(page_id):
    return ("title_page" if page_id == "home" else page_id) + ".xhtml"


def index_links(pages):
    owners = {}
    for page in pages:
        for anchor in [page.id] + [b.anchor for b in page.blocks if b.anchor]:
            if anchor in owners:
                raise ValueError(f"重复锚点 {anchor}")
            owners[anchor] = page.id
    for page in pages:
        for b in page.blocks:
            if b.kind in LINKS - {"external"} and b.target not in owners:
                raise ValueError(f"失效的书内链接 {b.target}")
    return owners


def md_text(text):
    return re.sub(r"([\\{}*_\[\]#|!~+>~-]|\x60)", r"\\\1",
                  esc(text, quote=False)).replace("\n", "  \n")


def reading_map(plan, root, parent):
    """Link each question to its local evidence, once per source per chapter."""
    refs = {r["id"]: r for r in plan["sources"]}
    out = ["# " + md_text(plan["title"]) + " · 阅读地图", md_text(plan["opening"])]
    for i, chapter in enumerate(plan["chapters"], 1):
        out.extend([f"## {i:02d}　" + md_text(chapter["question"]),
                    md_text(chapter["rule"]), "**适用边界**　" + md_text(chapter["limit"])])
        links = []
        for key in dict.fromkeys(case["source"] for case in chapter["cases"]):
            ref = refs[key]
            path = Path(os.path.relpath(root / ref["path"], parent)).as_posix()
            links.append(f'- [{md_text(ref["title"])}]({quote(path)}) · {ref.get("kind", "原稿")}')
        out.append("\n".join(links))
        if "bridge" in chapter:
            out.append(md_text(chapter["bridge"]))
    return "\n\n".join(out) + "\n"


def markdown(pages, assets, parent):
    # GitHub normalizes explicit HTML IDs to lowercase, but not link destinations.
    index_links(pages)
    out = []
    for page in pages:
        out.extend([f'<a id="{page.id.lower()}"></a>', md_text(page.group), "# " + md_text(page.title)])
        for b in page.blocks:
            if b.anchor:
                out.append(f'<a id="{b.anchor.lower()}"></a>')
            text = md_text(b.text)
            if b.kind in LINKS:
                href = quote(b.target, safe=":/?&=%+#") if b.kind == "external" else "#" + b.target.lower()
                out.append(f"[{text}]({href})")
            elif b.kind == "image":
                path = Path(os.path.relpath(assets[b.target], parent)).as_posix()
                out.append(f"![{text}]({quote(path)})\n\n{text}")
            elif b.kind == "sub":
                out.append("## " + text)
            else:
                prefix = "> " if b.kind == "quote" else ""
                if b.kind in LABELS:
                    prefix += "**" + LABELS[b.kind] + "**　"
                out.append(prefix + text)
    return "\n\n".join(out) + "\n"


def content(page, links, images):
    out = [f'<p class="group">{esc(page.group)}</p>',
           f'<h1 class="book-title">{esc(page.title)}</h1>']
    for b in page.blocks:
        attr = f' class="{b.kind}"' + (f' id="{b.anchor}"' if b.anchor else "")
        text = esc(b.text).replace("\n", "<br/>")
        if b.kind in LINKS:
            href = b.target if b.kind == "external" else links[b.target]
            out.append(f'<p{attr}><a href="{esc(href)}">{text}</a></p>')
        elif b.kind == "image":
            out.append(f'<div{attr}><div class="callout"><p><img src="{images[b.target]}" '
                       f'alt="{esc(b.text)}"/></p></div><div class="caption">{text}</div></div>')
        elif b.kind == "sub":
            out.append(f'<h2{attr}>{text}</h2>')
        else:
            if b.kind in LABELS:
                text = f'<strong>{LABELS[b.kind]}</strong>　{text}'
            out.append(f'<p{attr}>{text}</p>')
    return "\n".join(out)


def mime(key):
    return "image/png" if key.endswith(".png") else "image/jpeg"


def html_book(pages, assets, cover=None):
    links = {anchor: "#" + anchor for anchor in index_links(pages)}
    images = {k: f"data:{mime(k)};base64," + b64encode(p.read_bytes()).decode()
              for k, p in assets.items()}
    chapters = "\n".join(f'<article tabindex="-1" id="{page.id}">{content(page, links, images)}</article>'
                         for page in pages)
    if cover:
        data = cover.read_bytes()
        fmt = "png" if data.startswith(b"\x89PNG") else "jpeg"
        jacket = (f'<button class="jacket" aria-label="放大封面" type="button">'
                  f'<img alt="{esc(pages[0].title)} 封面" '
                  f'src="data:image/{fmt};base64,{b64encode(data).decode()}"></button>')
        chapters = chapters.replace('id="home">', 'id="home">' + jacket, 1)
    css = (ASSETS / "study.css").read_text(encoding="utf-8")
    template = (ASSETS / "reader.html").read_text(encoding="utf-8")
    return template.replace("{{CSS}}", css).replace("{{TITLE}}", esc(pages[0].title)).replace(
        "{{PAGES}}", chapters)


XML = '<?xml version="1.0" encoding="utf-8"?>\n'
CONTAINER = XML + """<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>"""


def xhtml(title, body, css="../study.css"):
    return XML + f"""<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="zh-CN" xml:lang="zh-CN">
<head><meta charset="utf-8"/><title>{esc(title)}</title>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<link rel="stylesheet" type="text/css" href="{css}"/></head>
<body>{body}</body></html>"""


def page_title(page):
    if page.id.startswith("try"):
        return "练习 · " + page.title
    if page.id.startswith("answer"):
        return "解答 · " + page.title
    return page.title


def navigation(pages, uid):
    # Group the linear spine without duplicating destinations in either TOC.
    groups = []
    for i, page in enumerate(pages, 1):
        if page.id in {"home", "quick", "review", "sources"}:
            groups.append([])
        groups[-1].append((i, page))

    def item(pair, children):
        i, page = pair
        href = "text/" + filename(page.id)
        title = esc(page_title(page))
        html = f'<li><a href="{href}">{title}</a>'
        point = (f'<navPoint id="n{i}" playOrder="{i}"><navLabel><text>{title}</text></navLabel>'
                 f'<content src="{href}"/>')
        if children:
            nested = [item(child, []) for child in children]
            html += "<ol>" + "".join(h for h, _ in nested) + "</ol>"
            point += "".join(p for _, p in nested)
        return html + "</li>", point + "</navPoint>"

    nav, ncx = zip(*(item(group[0], group[1:]) for group in groups))
    toc = '<nav epub:type="toc" id="toc"><h1>目录</h1><ol>' + "".join(nav) + '</ol></nav>'
    old = XML + f"""<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">
<head><meta name="dtb:uid" content="{uid}"/><meta name="dtb:depth" content="2"/>
<meta name="dtb:totalPageCount" content="0"/><meta name="dtb:maxPageNumber" content="0"/></head>
<docTitle><text>{esc(pages[0].title)}</text></docTitle><navMap>{''.join(ncx)}</navMap></ncx>"""
    return xhtml("目录", toc, "study.css"), old


def epub(pages, assets, author, cover):
    owners = index_links(pages)
    links = {a: filename(pid) + ("" if a == pid else "#" + a) for a, pid in owners.items()}
    uid = uuid.uuid4().urn
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    nav, ncx = navigation(pages, uid)
    files, manifest, spine = {}, [], []

    def add(key, path, media_type, data, props="", reading=False):
        if media_type.endswith("+xml"):
            ET.fromstring(data)
        files[path] = data
        prop = f' properties="{props}"' if props else ""
        manifest.append(f'<item id="{key}" href="{path}" media-type="{media_type}"{prop}/>')
        if reading:
            spine.append(f'<itemref idref="{key}"/>')

    add("nav", "nav.xhtml", "application/xhtml+xml", nav, "nav")
    add("ncx", "toc.ncx", "application/x-dtbncx+xml", ncx)
    add("css", "study.css", "text/css", (ASSETS / "study.css").read_bytes())
    cover_data = cover.read_bytes()
    front = "cover.png" if cover_data.startswith(b"\x89PNG") else "cover.jpg"
    add("cover-image", front, mime(front), cover_data, "cover-image")
    body = f'<div class="cover"><img src="../{front}" alt="{esc(pages[0].title)}"/></div>'
    add("cover", "text/cover.xhtml", "application/xhtml+xml", xhtml("封面", body), reading=True)
    images = {}
    for i, (key, path) in enumerate(assets.items()):
        images[key] = "../media/" + key
        add(f"img{i}", "media/" + key, mime(key), path.read_bytes())
    for page in pages:
        body = content(page, links, images)
        add(page.id, "text/" + filename(page.id), "application/xhtml+xml",
            xhtml(page_title(page), body), reading=True)
    files["content.opf"] = XML + f"""<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid" xml:lang="zh-CN">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="uid">{uid}</dc:identifier><dc:title>{esc(pages[0].title)}</dc:title>
<dc:creator>{esc(author)}</dc:creator><dc:language>zh-CN</dc:language>
<meta property="dcterms:modified">{now}</meta><meta name="cover" content="cover-image"/>
</metadata><manifest>{''.join(manifest)}</manifest>
<spine toc="ncx">{''.join(spine)}</spine></package>"""
    ET.fromstring(files["content.opf"])
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", CONTAINER)
        for key, data in files.items():
            z.writestr("OEBPS/" + key, data)
    return buf.getvalue()
