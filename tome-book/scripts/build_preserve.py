#!/usr/bin/env python3
"""
tome-book v2.0 — 保留版构建器 (preserve mode)

与旧 build_book.py 的区别：
- 不修改文章 H1、不合并/拆分文章
- 保留 frontmatter 作为每章的元信息（frontmatter 在 epub 中转为引用块)
- Obsidian [[links]] 转换为内联引用
- ![[05-assets/...]] 图片自动拷贝进 epub 并转换为相对路径
- 目录按书内文章自动生成，保留原有目录层级

用法：
  python3 build_preserve.py --config book.json --out book.epub --md-out book.md
"""
import argparse, glob, html, json, os, re, shutil, subprocess, sys, zipfile
from datetime import date
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from epub_compat import wx_normalize_dir, repack_oebps, IMG_RE
except ImportError:
    wx_normalize_dir = repack_oebps = None
    IMG_RE = None


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()

def write(p, s):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)

def esc(s):
    return html.escape(s or "", quote=True)


def rewrite_obsidian_links(text, vault_root, media_dir):
    """Convert Obsidian ![[images]] to Markdown images, copy files to media_dir.
    Returns (rewritten_text, list_of_copied_filenames)."""
    all_imgs = []

    def img_repl(m):
        full_ref = m.group(1)
        parts = full_ref.split("|", 1)
        img_path = parts[0].strip()
        caption = parts[1].strip() if len(parts) > 1 else ""

        abs_img = os.path.join(vault_root, img_path)
        if not os.path.exists(abs_img):
            return f"<!-- [MISSING_IMG:{img_path}] -->"

        bn = os.path.basename(img_path)
        safe = re.sub(r'[^a-zA-Z0-9_.-]', '_', bn)
        dest = os.path.join(media_dir, safe)
        if os.path.exists(dest):
            base, ext = os.path.splitext(safe)
            counter = 1
            while os.path.exists(dest):
                dest = os.path.join(media_dir, f"{base}_{counter}{ext}")
                safe = os.path.basename(dest)
                counter += 1

        shutil.copy2(abs_img, dest)
        all_imgs.append(safe)
        alt = caption or bn
        # 微信读书不显示 <figure>/<figcaption> 里的图，统一用 div.callout 承载；
        # 图注用 FIGCAPBLOCK 占位，pandoc 之后由 wx_normalize 换成 div.caption
        return (f'\n\n<div class="callout"><p><img src="media/{safe}" alt="{alt}" '
                f'class="wximg" /></p></div>\nFIGCAPBLOCK:{safe}\n\n')

    text = re.sub(r'!\[\[([^\]]+)\]\]', img_repl, text)

    # Convert remaining [[wiki links]] to markdown
    def link_repl(m):
        ref = m.group(1)
        parts = ref.split("|", 1)
        target = parts[0].strip()
        label = parts[1].strip() if len(parts) > 1 else target.replace(".md", "").split("/")[-1]
        return f"[{label}]({target.replace(' ', '%20')})"

    text = re.sub(r'(?<!\!)\[\[([^\]]+)\]\]', link_repl, text)
    return text, all_imgs


def frontmatter_to_blockquote(text):
    """Convert YAML frontmatter block into a styled blockquote for epub preview."""
    m = re.match(r'^---\s*\n(.*?)\n---\s*\n?', text, re.S)
    if not m:
        return text, {}
    fm_raw = m.group(1)
    fm = {}
    for line in fm_raw.splitlines():
        if ":" in line and not line.lstrip().startswith("#"):
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip().strip('"').strip("'")
    # Replace with blockquote
    rest = text[m.end():]
    meta_lines = []
    for k, v in fm.items():
        meta_lines.append(f"**[{k}]** {v}")
    meta_str = "  \n".join(meta_lines)
    return f"> {meta_str}\n\n{rest}", fm


def load_parts(config, project_dir):
    parts = []
    for p in config.get("parts", []):
        items = []
        dir_path = os.path.join(project_dir, p.get("dir", "")) if p.get("dir") else project_dir
        # If dir doesn't exist under project_dir, try the parent directory (for nested configs)
        if not os.path.isdir(dir_path):
            parent_dir = os.path.join(os.path.dirname(project_dir), p.get("dir", ""))
            if os.path.isdir(parent_dir):
                dir_path = parent_dir

        file_order = p.get("order", [])

        if file_order:
            for fname in file_order:
                fpath = os.path.join(dir_path, fname)
                if os.path.exists(fpath):
                    items.append(fpath)
        else:
            for fname in sorted(os.listdir(dir_path)):
                if fname.endswith(".md") and not fname.startswith("."):
                    items.append(os.path.join(dir_path, fname))

        parts.append({
            "title": p.get("title", ""),
            "kicker": p.get("kicker", ""),
            "part_page": p.get("part_page", False),
            "intro": p.get("intro", ""),
            "items": items,
        })
    return parts


def compose_byline(author, editor):
    bits = []
    if author: bits.append(author)
    if editor: bits.append(f"{editor} 整理")
    return " · ".join(bits)



def wx_normalize(html_path):
    """pandoc 出稿后，把图片容器改成微信读书认的结构（单文件版，保留版历史接口）。

    注意：整本的锚点/目录同步由 epub_compat.wx_normalize_dir 统一做，
    这里只处理图片容器与 FIGCAPBLOCK 占位：

    - <figure> → <div class="figure">，<figcaption> → <div class="caption">
    - 每个 <img> 包一层 <div class="callout"><p><img/></p></div>
    - 图片和文字挤在同一 <p> 里的，拆成独立块
    - FIGCAPBLOCK:xxx 占位段落 → <div class="caption">xxx</div>
    - 去掉 pandoc 内联 <style> 与 aria-*
    """
    raw = read(html_path)

    raw = re.sub(r'<figure\b', '<div class="figure"', raw, flags=re.I)
    raw = re.sub(r'</figure>', '</div>', raw, flags=re.I)
    raw = re.sub(r'<figcaption\b[^>]*>', '<div class="caption">', raw, flags=re.I)
    raw = re.sub(r'</figcaption>', '</div>', raw, flags=re.I)
    raw = re.sub(r'<p>\s*FIGCAPBLOCK:([^<\s]+)\s*</p>',
                 r'<div class="caption">\1</div>', raw)

    img_re = re.compile(r'<img\b[^>]*?src="([^"]+)"[^>]*?/?>', re.S)

    def one(m):
        src = m.group(1)
        alt = re.search(r'alt="([^"]*)"', m.group(0))
        alt = alt.group(1) if alt else ""
        return f'<div class="callout"><p><img src="{src}" alt="{alt}" class="wximg" /></p></div>'

    # 行内图：逐个 <p> 配对拆块（不能用「到下一个 </p>」的懒惰匹配）
    out, pos = [], 0
    for m in re.finditer(r'<p(?:\s[^>]*)?>', raw):
        if m.start() < pos:
            continue
        close = raw.find('</p>', m.end())
        if close < 0:
            break
        inner = raw[m.end():close]
        if '<div class="callout">' not in inner:
            continue
        out.append(raw[pos:m.start()])
        chunks, pos2 = [], 0
        while True:
            st = inner.find('<div class="callout">', pos2)
            if st < 0:
                break
            en = inner.find('</div>', st)
            if en < 0:
                break
            chunks.append(inner[pos2:st])
            chunks.append(inner[st:en + len('</div>')])
            pos2 = en + len('</div>')
        chunks.append(inner[pos2:])
        buf = []
        for c in chunks:
            if c.startswith('<div class="callout">'):
                txt = "".join(buf).strip()
                buf.clear()
                if txt:
                    out.append(f'<p>{txt}</p>')
                out.append(c)
            else:
                buf.append(c)
        txt = "".join(buf).strip()
        if txt:
            out.append(f'<p>{txt}</p>')
        pos = close + len('</p>')
    out.append(raw[pos:])
    raw = "".join(out)

    raw = re.sub(r'<style[^>]*>.*?</style>', '', raw, flags=re.S)
    raw = re.sub(r'\s+aria-[a-z]+="[^"]*"', '', raw)

    # 独立 img（母版 div 之外、不在 p 里的）才需要包 callout；已经是母版的不再套一层
    raw = img_re.sub(lambda m: m.group(0) if '<div class="callout">' in raw[max(0, m.start() - 40):m.start()]
                     else one(m), raw)
    write(html_path, raw)


def make_cover(path, lines, w=1200, h=1800, byline=""):
    """极简封面：只有 PIL 才能画，没有就跳过（微信读书会自己生成灰底封面）。"""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return False
    im = Image.new("RGB", (w, h), (247, 243, 236))
    d = ImageDraw.Draw(im)
    d.rectangle([70, 90, w - 70, h - 90], outline=(200, 60, 50), width=3)

    def font(sz):
        for p in ("/System/Library/Fonts/Supplemental/Songti.ttc",
                  "/System/Library/Fonts/STHeiti Medium.ttc",
                  "/System/Library/Fonts/PingFang.ttc"):
            if os.path.exists(p):
                try:
                    return ImageFont.truetype(p, sz)
                except Exception:
                    pass
        return ImageFont.load_default()

    y = 520
    for i, ln in enumerate(lines):
        f = font(132 if i == 0 else 88)
        tw = d.textlength(ln, font=f)
        d.text(((w - tw) / 2, y), ln, font=f, fill=(28, 28, 30))
        y += 132 + (60 if i == 0 else 40)
    d.rectangle([w / 2 - 60, y - 40, w / 2 + 60, y - 32], fill=(200, 60, 50))
    f = font(40)
    tail = byline or ""
    d.text(((w - d.textlength(tail, font=f)) / 2, h - 300), tail, font=f, fill=(120, 120, 120))
    im.save(path, "JPEG", quality=92)
    return True


CSS = r'''
:root { color-scheme: light dark; }
@page { margin: 14px; }
html, body { margin: 0; padding: 0; }
body { padding: 0 0.5em; font-family: "Songti SC","Noto Serif CJK SC",Georgia,serif;
  line-height:1.75; font-size:1em; text-align:justify; }
p { margin:0 0 0.85em; text-indent:0; widows:2; orphans:2; }
h1,h2,h3,h4 { font-family:"PingFang SC","Heiti SC",sans-serif; font-weight:600;
  page-break-after:avoid; page-break-inside:avoid; }
h1 { font-size:1.85em; border-bottom:2px solid rgba(128,128,128,0.25); padding-bottom:0.4em;
  page-break-before:always; }
h2 { font-size:1.42em; margin:2.1em 0 0.7em; }
h3 { font-size:1.18em; margin:1.8em 0 0.55em; }
img { max-width:100%; height:auto; }
div.figure, p.figure { margin:1.2em 0; text-align:center; page-break-inside:avoid; }
div.callout, div.callout p { margin:0; padding:0; text-align:center; text-indent:0; }
div.callout img { display:block; max-width:100%; height:auto; margin:0.3em auto; }
div.caption { margin:0.4em 0 1.2em; font-size:0.82em; line-height:1.5;
  text-align:center; color:rgba(96,96,96,1); opacity:0.85; }
.cover { margin:0; padding:0; text-align:center; }
blockquote { margin:1.15em 0; padding:0.1em 0 0.1em 1em;
  border-left:3px solid rgba(128,128,128,0.35); opacity:0.82; font-size:0.92em; }
table { width:100%; border-collapse:collapse; margin:1.2em 0; font-size:0.88em; }
th,td { padding:0.45em 0.5em; border-bottom:1px solid rgba(128,128,128,0.22); }
th { font-weight:600; border-top:1px solid rgba(128,128,128,0.3); }
strong { font-weight:600; }
.titlepage { text-align:center; margin:16% 1.2em 0; }
.titlepage .book-title { font-size:2.35em; font-family:"Songti SC",serif; }
.part-page { margin-top:26%; }
.part-page .part-title { font-size:2.4em; font-family:"Songti SC",serif; }
'''


def cover_asset(config, project, folder, byline):
    """Keep the image bytes, filename and package media type consistent."""
    folder = Path(folder)
    if config.get("cover"):
        file = Path(config["cover"]).expanduser()
        if not file.is_absolute() and (Path(project) / file).is_file():
            file = Path(project) / file
        with file.open("rb") as f:
            magic = f.read(8)
        if magic == b"\x89PNG\r\n\x1a\n":
            name, kind = "cover.png", "image/png"
        elif magic.startswith(b"\xff\xd8\xff"):
            name, kind = "cover.jpg", "image/jpeg"
        else:
            raise ValueError("封面需要本地 PNG 或 JPEG")
        shutil.copy2(file, folder / name)
        return name, kind
    title, subtitle = config.get("title", "Untitled"), config.get("subtitle", "")
    try:
        from make_cover import render
        render(folder / "cover.png", title=title, subtitle=subtitle, author=byline)
        return "cover.png", "image/png"
    except (OSError, ValueError, ImportError) as exc:
        print(f"尝试本地文字封面。{exc}")
        if make_cover(str(folder / "cover.jpg"), [title] + ([subtitle] if subtitle else []), byline=byline):
            return "cover.jpg", "image/jpeg"
        return "", ""


def build_epub(config_path, out_epub, vault_root, work_dir=None, do_md_out=None, do_validate=True):
    config = json.loads(read(config_path))
    project_dir = os.path.dirname(os.path.abspath(config_path))

    title = config.get("title", "Untitled")
    subtitle = config.get("subtitle", "")
    author = config.get("author", "")
    editor = config.get("editor", "")

    import tempfile
    if work_dir:
        os.makedirs(work_dir, exist_ok=True)
    work_dir = tempfile.mkdtemp(prefix=".book-preserve-work-", dir=work_dir or project_dir)
    print("工作目录", work_dir)

    parts = load_parts(config, project_dir)

    epub_dir = os.path.join(work_dir, "epub")
    media_dir = os.path.join(epub_dir, "media")
    text_dir = os.path.join(epub_dir, "text")
    styles_dir = os.path.join(epub_dir, "styles")
    for d in [media_dir, text_dir, styles_dir]:
        os.makedirs(d, exist_ok=True)

    write(os.path.join(styles_dir, "stylesheet1.css"), CSS)

    chapter_files = []
    toc_items = []
    all_images = []

    def make_chapter(fpath, ch_num, title_override=None):
        nonlocal all_images
        text = read(fpath)

        if title_override is None:
            m = re.search(r"^# (.+)$", text, re.M)
            title_override = m.group(1) if m else os.path.basename(fpath).replace(".md", "")

        # Rewrite images, convert frontmatter
        text, imgs = rewrite_obsidian_links(text, vault_root, media_dir)
        all_images.extend(imgs)
        text, _fm = frontmatter_to_blockquote(text)

        ch_md = os.path.join(work_dir, f"ch{ch_num:03d}.md")
        write(ch_md, text)

        ch_html = os.path.join(text_dir, f"ch{ch_num:03d}.xhtml")
        chapter_files.append({"file": f"ch{ch_num:03d}.xhtml", "title": title_override, "md": ch_md, "html": ch_html})
        toc_items.append({"file": f"text/ch{ch_num:03d}.xhtml", "title": title_override})
        return ch_num + 1

    ch_num = 1

    for pi, part in enumerate(parts):
        if part["part_page"]:
            pid = f"part-{pi+1:02d}"
            ph = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" lang="zh-CN">
<head><meta charset="utf-8"/><title>{esc(part['title'])}</title>
<link rel="stylesheet" type="text/css" href="../styles/stylesheet1.css"/></head>
<body>
<section id="{pid}" class="level1 part-page">
<p class="part-kicker">{esc(part.get('kicker',''))}</p>
<h1 class="part-title">{esc(part['title'])}</h1>
<p class="part-sub">{esc(part.get('intro',''))}</p>
</section></body></html>'''
            ch_html = os.path.join(text_dir, f"ch{ch_num:03d}.xhtml")
            write(ch_html, ph)
            chapter_files.append({"file": f"ch{ch_num:03d}.xhtml", "title": part["title"], "html": ch_html})
            toc_items.append({"file": f"text/ch{ch_num:03d}.xhtml", "title": part["title"]})
            ch_num += 1

        for fpath in part["items"]:
            ch_num = make_chapter(fpath, ch_num)

    # Pandoc convert
    pandoc = shutil.which("pandoc") or "/opt/homebrew/bin/pandoc"
    for cf in chapter_files:
        if "md" in cf and os.path.exists(cf["md"]):
            cmd = [
                pandoc, cf["md"],
                "-f", "markdown+smart",
                "-t", "html5", "--section-divs", "--standalone",
                f"--css=../styles/stylesheet1.css",
                "-o", cf["html"],
                "--metadata", "title="
            ]
            subprocess.run(cmd, check=True, capture_output=False)
            wx_normalize(cf["html"])

    # TOC
    ncx_items = ""
    for i, t in enumerate(toc_items):
        nid = f"toc-{i+1:03d}"
        ncx_items += f'<navPoint id="{nid}" playOrder="{i+1}">\n<navLabel><text>{esc(t["title"])}</text></navLabel>\n<content src="{t["file"]}"/>\n</navPoint>\n'
    ncx = f'<?xml version="1.0" encoding="UTF-8"?>\n<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">\n<head><meta name="dtb:uid" content="{esc(title)}"/></head>\n<docTitle><text>{esc(title)}</text></docTitle>\n<navMap>{ncx_items}</navMap>\n</ncx>'
    write(os.path.join(epub_dir, "toc.ncx"), ncx)

    nav_items = "".join(f'<li><a href="{t["file"]}">{esc(t["title"])}</a></li>\n' for t in toc_items)
    nav = f'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE html>\n<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="zh-CN">\n<head><meta charset="utf-8"/><title>目录</title></head>\n<body epub:type="frontmatter">\n<nav epub:type="toc" id="toc"><h1>目录</h1><ol>{nav_items}</ol></nav>\n</body></html>'
    write(os.path.join(epub_dir, "nav.xhtml"), nav)

    # Title page
    sub = f'<p class="book-sub">{esc(subtitle)}</p>' if subtitle else ""
    byline = compose_byline(author, editor)
    start = toc_items[0]["file"] if toc_items else ""
    tp = f'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE html>\n<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="zh-CN">\n<head><meta charset="utf-8"/><title>{esc(title)}</title>\n<link rel="stylesheet" type="text/css" href="../styles/stylesheet1.css"/></head>\n<body epub:type="frontmatter">\n<section epub:type="titlepage" class="titlepage">\n<p class="book-kicker">CASE BOOK · {date.today().year}</p>\n<h1 class="book-title">{esc(title)}</h1>\n{sub}\n<p class="book-author">{esc(byline)}</p>\n<p class="book-start"><a href="{esc(start)}">开始阅读 →</a></p>\n</section></body></html>'
    write(os.path.join(text_dir, "title_page.xhtml"), tp)

    # Cover：微信读书靠 cover-image + <meta name="cover"> 认封面，缺了会静默吞图
    cover_name, cover_type = cover_asset(config, project_dir, media_dir, byline)
    has_cover = bool(cover_name)
    if has_cover:
        cover_xhtml = f'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE html>\n<html xmlns="http://www.w3.org/1999/xhtml" lang="zh-CN">\n<head><meta charset="utf-8"/><title>封面</title></head>\n<body>\n<div class="cover"><p><img src="../media/{cover_name}" alt="封面" class="cover" /></p></div>\n</body></html>'
        write(os.path.join(text_dir, "cover.xhtml"), cover_xhtml)

    # OPF
    manifest, spine = "", ""
    manifest += '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>\n'
    manifest += '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>\n'
    manifest += '<item id="css" href="styles/stylesheet1.css" media-type="text/css"/>\n'
    if has_cover:
        manifest += f'<item id="cover_img" href="media/{cover_name}" media-type="{cover_type}" properties="cover-image"/>\n'
        manifest += '<item id="cover_xhtml" href="text/cover.xhtml" media-type="application/xhtml+xml"/>\n'
        spine += '<itemref idref="cover_xhtml" linear="yes"/>\n'
    manifest += '<item id="title_page_xhtml" href="text/title_page.xhtml" media-type="application/xhtml+xml"/>\n'
    spine += '<itemref idref="title_page_xhtml" linear="yes"/>\n'

    for i, cf in enumerate(chapter_files):
        mid = f"ch{i+1:03d}"
        manifest += f'<item id="{mid}" href="text/{cf["file"]}" media-type="application/xhtml+xml"/>\n'
        spine += f'<itemref idref="{mid}" linear="yes"/>\n'

    mime_map = {"jpg":"image/jpeg","jpeg":"image/jpeg","png":"image/png","gif":"image/gif","webp":"image/webp","svg":"image/svg+xml"}
    for img in sorted(set(all_images)):
        ext = img.rsplit(".",1)[-1].lower()
        mtype = mime_map.get(ext, "application/octet-stream")
        manifest += f'<item id="img_{img.replace(".","_")}" href="media/{img}" media-type="{mtype}"/>\n'

    cover_meta = '<meta name="cover" content="cover_img"/>\n' if has_cover else ""
    opf = f'<?xml version="1.0" encoding="UTF-8"?>\n<package xmlns="http://www.idpf.org/2007/opf" unique-identifier="book-id" version="3.0">\n<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n<dc:identifier id="book-id">{esc(title)}</dc:identifier>\n<dc:title>{esc(title)}</dc:title>\n<dc:creator>{esc(author)}</dc:creator>\n<dc:language>zh-CN</dc:language>\n<dc:date>{date.today().isoformat()}</dc:date>\n<meta property="dcterms:modified">{date.today().isoformat()}T00:00:00Z</meta>\n{cover_meta}</metadata>\n<manifest>\n{manifest}</manifest>\n<spine toc="ncx">\n{spine}</spine>\n</package>'
    write(os.path.join(epub_dir, "content.opf"), opf)

    # META-INF
    mi = os.path.join(epub_dir, "META-INF")
    os.makedirs(mi, exist_ok=True)
    write(os.path.join(mi, "container.xml"),
          '<?xml version="1.0" encoding="UTF-8"?>\n<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n<rootfiles><rootfile full-path="content.opf" media-type="application/oebps-package+xml"/></rootfiles>\n</container>')
    write(os.path.join(epub_dir, "mimetype"), "application/epub+zip")

    # —— 微信读书 + Apple 图书兼容（2026-11-27 起必须）——
    # epub_compat：figure/行内图 → 块级 div.callout、aria/中文锚点清理、nav/NCX 锚点同步
    if wx_normalize_dir:
        wx_normalize_dir(epub_dir)
    else:
        print("⚠️ 缺少 epub_compat.py，图片可能在新版微信读书/Apple 图书里不显示")

    # ZIP：mimetype 必须第一个且不压缩，否则部分阅读器（含微信读书）直接判坏
    os.makedirs(os.path.dirname(out_epub) or ".", exist_ok=True)
    with zipfile.ZipFile(out_epub, "w", zipfile.ZIP_DEFLATED) as zf:
        zi = zipfile.ZipInfo("mimetype")
        zi.compress_type = zipfile.ZIP_STORED
        zf.writestr(zi, "application/epub+zip")
        zf.write(os.path.join(epub_dir, "META-INF", "container.xml"),
                 "META-INF/container.xml")
        for root, dirs, files in os.walk(epub_dir):
            for f in files:
                if f == "mimetype":
                    continue
                full = os.path.join(root, f)
                arc = os.path.relpath(full, epub_dir)
                if arc == "META-INF/container.xml":
                    continue
                zf.write(full, arc)

    # Apple 图书只认 OEBPS/ 布局：根目录放内容会整本空白
    if repack_oebps:
        repack_oebps(out_epub, out_epub)

    size_mb = os.path.getsize(out_epub) / (1024*1024)
    print(f"\n✅ EPUB built: {out_epub} ({size_mb:.1f} MB)")
    print(f"   Chapters: {len(chapter_files)}")
    print(f"   Images: {len(set(all_images))}")

    # Merge md
    if do_md_out:
        md_parts = []
        for pi, part in enumerate(parts):
            md_parts.append(f"# {part['title']}\n")
            if part.get("intro"):
                md_parts.append(f"\n{part['intro']}\n")
            for fpath in part["items"]:
                text = read(fpath)
                text, _ = rewrite_obsidian_links(text, vault_root, media_dir)
                text, _ = frontmatter_to_blockquote(text)
                md_parts.append(text)
                md_parts.append("\n---\n")
        write(do_md_out, "\n".join(md_parts))
        print(f"   Merged MD: {do_md_out}")

    # Validate
    if do_validate:
        print("\n🔍 Validating ...")
        errors = validate_epub(out_epub, len(chapter_files))
        if errors:
            print("   ⚠️ Validation issues:")
            for e in errors:
                print(f"      - {e}")
        else:
            print("   ✅ All checks passed")

    return out_epub


def validate_epub(path, expected_chapters):
    errors = []
    try:
        with zipfile.ZipFile(path, "r") as zf:
            names = zf.namelist()
            if "mimetype" not in names:
                errors.append("mimetype missing")
            if "META-INF/container.xml" not in names:
                errors.append("META-INF/container.xml missing")
            if not any(n.endswith(".opf") for n in names):
                errors.append("OPF missing")
            html_count = sum(1 for n in names if n.endswith(".xhtml") or n.endswith(".html"))
            if html_count < expected_chapters:
                errors.append(f"Only {html_count} HTML files (expected >= {expected_chapters})")
            imgs = [n for n in names if re.search(r"/(media|OEBPS/media)/", n) and not n.endswith("/")]
            if not imgs:
                errors.append("No images found (media/ directory empty)")
    except Exception as e:
        errors.append(f"ZIP error: {e}")
    return errors


def main():
    ap = argparse.ArgumentParser(description="tome-book v2.0 · preserve original structure")
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--vault", help="Obsidian vault root (auto-detected from config)")
    ap.add_argument("--md-out", help="Output merged Markdown (optional)")
    ap.add_argument("--work")
    ap.add_argument("--no-validate", action="store_true")
    args = ap.parse_args()

    if not os.path.exists(args.config):
        raise SystemExit(f"Config not found: {args.config}")

    config_dir = os.path.dirname(os.path.abspath(args.config))
    vault_root = args.vault or os.path.normpath(os.path.join(config_dir, "../.."))

    build_epub(
        args.config, args.out, vault_root,
        work_dir=args.work,
        do_md_out=args.md_out,
        do_validate=not args.no_validate
    )


if __name__ == "__main__":
    main()
