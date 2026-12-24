#!/usr/bin/env python3
"""
epub_wxread_fix.py — 把 tome-book 产出的 epub 改成「微信读书能显示图片」的版本

微信读书导入 epub 时会静默丢图，实测踩到的点（按影响从大到小）：

1. 图片藏在 <figure> 里（pandoc 的 implicit_figures）：微信读书的正文清洗只认
   <p> / <div> 里的 <img>，figure 容器里的图整体被丢弃 —— 这是「一张都不显示」的主因。
2. <figcaption> 不认，会把整段图注一起丢掉（或长得像乱码）。
3. 图片和文字挤在同一个 <p> 里：只保留文本节点，图被丢。
4. 没有封面 + metadata 缺 `cover` 属性 + 章节 id/锚点用中文：部分版本导入直接降级。
5. 大文件（200MB+ / 2000 张图 / 大量重复图）上传后在正文里拉不到资源。

修复动作（全部无损排版，只改容器结构）：
- figure → div.figure，figcaption → div.caption，img 用 div.callout 包住并强制块级
- 段落内的行内图拆成独立块
- 图片去重 + 限制最大边 + 去 EXIF，体积通常砍到 1/4
- 补 cover.xhtml / cover-image、title_page.xhtml，metadata 加 cover / dcterms:modified
- 章节 id 与 nav 锚点改成纯 ASCII（zhihu 那篇的结论：中文字符属性会让部分阅读器丢图）
- 可选切卷（微信读书单本体积大的书加载图片不稳）

用法：
  python3 epub_wxread_fix.py \
      --src conference.epub \
      --out conference-wx.epub \
      --cover-text "大会笔记\\n设计与 AI 协作实录" \
      --split-xhtml 12
"""
import argparse, os, re, shutil, zipfile
from hashlib import md5
from datetime import datetime, timezone

from PIL import Image
import xml.etree.ElementTree as ET

MIME = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
        "gif": "image/gif", "webp": "image/webp", "svg": "image/svg+xml"}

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
blockquote { margin:1.15em 0; padding:0.1em 0 0.1em 1em;
  border-left:3px solid rgba(128,128,128,0.35); opacity:0.82; font-size:0.92em; }
table { width:100%; border-collapse:collapse; margin:1.2em 0; font-size:0.88em; }
th,td { padding:0.45em 0.5em; border-bottom:1px solid rgba(128,128,128,0.22); }
th { font-weight:600; border-top:1px solid rgba(128,128,128,0.3); }
strong { font-weight:600; }

/* ---- 微信读书图片兼容：只用 div/p 承载，不用 figure ---- */
div.figure, p.figure { margin:1.2em 0; text-align:center; page-break-inside:avoid; }
div.callout, div.callout p { margin:0; padding:0; text-align:center; text-indent:0; }
img, div.callout img, div.figure img { display:block; max-width:100%; height:auto;
  margin:0.3em auto; }
div.caption, p.caption, figure figcaption, figcaption {
  margin:0.4em 0 1.2em; font-size:0.82em; line-height:1.5; text-align:center;
  color:rgba(96,96,96,1); opacity:0.85; }

.titlepage { text-align:center; margin:16% 1.2em 0; }
.titlepage .book-title { font-size:2.35em; font-family:"Songti SC",serif; }
.part-page { margin-top:26%; }
.part-page .part-title { font-size:2.4em; font-family:"Songti SC",serif; }
.cover { margin:0; padding:0; text-align:center; }
.cover img, img.cover { max-width:100%; height:auto; }
'''


# ---------------------------------------------------------------- helpers
def ascii_id(text, fallback):
    s = re.sub(r'[^A-Za-z0-9]+', '-', text or "").strip('-')
    return s or fallback


# ---------------------------------------------------------------- images
class ImageStore:
    """按需处理图片：只处理本卷真正引用到的图，且每张只处理一次。"""

    def __init__(self, src_zip, max_side, quality):
        self.z = src_zip
        self.max_side = max_side
        self.quality = quality
        self.by_hash = {}       # content-hash -> arcname
        self.by_src = {}        # original arcname -> arcname
        self.out = {}           # arcname -> bytes (本卷用得到的)
        self.stats = {"copied": 0, "dedup": 0, "shrunk": 0,
                      "bytes_in": 0, "bytes_out": 0}

    def get(self, src_name):
        if src_name in self.by_src:
            return self.by_src[src_name]
        src_name = src_name.lstrip("./")               # ./media/x → media/x
        raster = src_name.rsplit('.', 1)[-1].lower() != "svg"
        if not raster:
            self.by_src[src_name] = src_name
            self.out[src_name] = self.z.read(src_name)
            return src_name
        raw = self.z.read(src_name)
        self.stats["bytes_in"] += len(raw)
        h = md5(raw).hexdigest()
        if h in self.by_hash:                       # 重复图只留一份
            self.stats["dedup"] += 1
            self.by_src[src_name] = self.by_hash[h]
            return self.by_hash[h]
        import io
        im = Image.open(io.BytesIO(raw))
        im.load()
        changed = False
        if max(im.size) > self.max_side:
            im.thumbnail((self.max_side, self.max_side), Image.LANCZOS)
            changed = True
        # 一律重编码成最普通的基线 JPEG（去掉 EXIF / 渐进式 / CMYK）：
        # 微信读书对这类图常常只认到文件名、不渲染图片，统一形式最稳
        if im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=self.quality, optimize=True)
        data = buf.getvalue()
        dest = os.path.splitext(src_name)[0] + ".jpg"
        self.stats["shrunk" if changed or len(data) < len(raw) else "copied"] += 1
        self.out[dest] = data
        self.stats["bytes_out"] += len(data)
        self.by_hash[h] = dest
        self.by_src[src_name] = dest
        return dest


# ---------------------------------------------------------------- xhtml
IMG_RE = re.compile(r'<img\b[^>]*?src="([^"]+)"[^>]*?/?>', re.S)


def img_attrs(tag):
    src = re.search(r'src="([^"]+)"', tag).group(1)
    alt = re.search(r'alt="([^"]*)"', tag)
    return src, (alt.group(1) if alt else "")


def restructure(body):
    """第一步：只改结构，不动图片路径。

    所有图片统一成 <div class="callout"><p><img/></p></div> 块级结构（微信读书只认块里的图），
    figure / figcaption 一律换成 div。
    """
    # 0) 先把已有图片块（含 pandoc 版和 tome-book 新版出书母版）换成占位符
    tokens = {}

    def to_token(m):
        k = f"\x00I{len(tokens)}\x00"
        tokens[k] = m.group(0)
        return f'<xcallout>{k}</xcallout>'

    def raw_to_token(m):
        k = f"\x00I{len(tokens)}\x00"
        src, alt = img_attrs(m.group(0))
        tokens[k] = f'<div class="callout"><p><img src="{src}" alt="{alt}" class="wximg" /></p></div>'
        return f'<xcallout>{k}</xcallout>'

    body = re.sub(r'<div class="callout">(?:\s*<p>)*\s*<img\b.*?</div>', to_token, body, flags=re.S)

    # 1) figure -> div.figure，figcaption -> div.caption
    body = re.sub(r'<figure\b', '<div class="figure"', body, flags=re.I)
    body = re.sub(r'</figure>', '</div>', body, flags=re.I)
    body = re.sub(r'<figcaption\b[^>]*>', '<div class="caption">', body, flags=re.I)
    body = re.sub(r'</figcaption>', '</div>', body, flags=re.I)

    # 2) 剩下的裸 img 直接换占位（块级），保证第 3 步能认出来
    body = re.sub(r'<img\b[^>]*?src="[^"]+"[^>]*?/?>', raw_to_token, body, flags=re.S)

    # 3) 行内图：把 <p>…<xcallout>…</xcallout>…</p> 拆成独立块。
    #    自定义标签避免和 div 混淆；只在「本段真有图块」时才处理（不整篇扫，避免回溯正则跨段错位）
    def _split_one(open_tag, inner):
        chunks, buf = [], []
        for piece in re.split(r'(<xcallout>.*?</xcallout>)', inner, flags=re.S):
            if piece.startswith('<xcallout>'):
                txt = "".join(buf).strip()
                buf.clear()
                if txt:
                    chunks.append(f'<p>{txt}</p>')
                chunks.append(piece)
            else:
                buf.append(piece)
        txt = "".join(buf).strip()
        if txt:
            chunks.append(f'<p>{txt}</p>')
        # 段内软换行在切开后打标记：段落之间用 \x02，段内软换行用 \x01，最后统一还原
        return "\n\x02\n".join(c.replace("\n", "\n\x01\n") for c in chunks)

    out, pos = [], 0
    for m in re.finditer(r'<p(?:\s[^>]*)?>', body):
        if m.start() < pos:
            continue
        close = body.find('</p>', m.end())
        if close < 0:
            break
        inner = body[m.end():close]
        if '<xcallout>' not in inner:
            continue
        out.append(body[pos:m.start()])
        out.append(_split_one(m.group(0), inner))
        pos = close + len('</p>')
    out.append(body[pos:])
    body = "".join(out)

    # 切开后相邻的纯文字 <p>：中间只有软换行标记（\x01）的并回同一段，\x02 才是真段落
    body = re.sub(r'</p>\s*(?:\x01|\x02)\s*<p>',
                  lambda m: '</p>' if "\x01" in m.group(0) else '</p>\n<p>', body)
    body = body.replace("\n\x01\n", "\n").replace("\n\x02\n", "\n")

    # 4) 还原图片块
    for k, v in tokens.items():
        body = body.replace(f'<xcallout>{k}</xcallout>', v)

    return body


def fix_images(body, store):
    """第二步：把 src 指向的图片压缩/去重，并换成新路径。"""
    def one(m):
        src = img_attrs(m.group(0))[0]
        dst = store.get(src)
        return m.group(0).replace(f'src="{src}"', f'src="{dst}"', 1)
    # 用 re.sub 自己（带 re.S）而不是预编译常量：占位符里的控制字符会让 . 停止匹配
    return re.sub(r'<img\b[^>]*?src="([^"]+)"[^>]*?/?>', one, body, flags=re.S)


# ---------------------------------------------------------------- cover
def strip_aria(s):
    """微信读书不吃 aria-*，figcaption 转换后残留的 aria-hidden 只会干扰导入。"""
    return re.sub(r'\s+aria-[a-z]+="[^"]*"', '', s)


def wrap(tag, attrs, inner):
    """XML 自检：包一层根节点解析，失败返回 False。"""
    try:
        ET.fromstring(f'<{tag} {attrs}>{inner}</{tag}>')
        return True
    except ET.ParseError:
        return False


def make_cover(path, lines, w=1200, h=1800, byline=""):
    from PIL import ImageDraw, ImageFont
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


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="")
    ap.add_argument("--author", default="")
    ap.add_argument("--cover-text", default="")     # 用换行分隔
    ap.add_argument("--max-side", type=int, default=1600)
    ap.add_argument("--quality", type=int, default=82)
    ap.add_argument("--split-xhtml", type=int, default=0,
                    help="每个 epub 最多多少章（0 = 不切卷）")
    ap.add_argument("--work", default="")
    args = ap.parse_args()

    import tempfile
    parent = os.path.expanduser(args.work) if args.work else None
    if parent:
        os.makedirs(parent, exist_ok=True)
    work = tempfile.mkdtemp(prefix="wxread-", dir=parent)
    print("工作目录", work)
    os.makedirs(os.path.join(work, "epub", "text"), exist_ok=True)
    os.makedirs(os.path.join(work, "epub", "media"), exist_ok=True)
    os.makedirs(os.path.join(work, "epub", "styles"), exist_ok=True)

    src = zipfile.ZipFile(args.src)
    opf = src.read("content.opf").decode("utf-8")
    m = re.search(r'<dc:title>([^<]*)</dc:title>', opf)
    title = args.title or (m.group(1) if m else "Untitled")
    m = re.search(r'<dc:creator>([^<]*)</dc:creator>', opf)
    author = args.author or (m.group(1) if m else "")

    store = ImageStore(src, args.max_side, args.quality)

    # spine 顺序
    spine = re.findall(r'<itemref idref="([^"]+)"', opf)
    href_of = dict(re.findall(r'<item id="([^"]+)"[^>]*href="([^"]+)"', opf))
    # 只取正文页；封面/扉页/目录由下面的流程统一重新生成
    skip = {"text/cover.xhtml", "text/title_page.xhtml", "text/titlepage.xhtml", "nav.xhtml"}
    seen = set()
    chapters = []
    for i in spine:
        href = href_of.get(i)
        if not href or href in skip or href in seen:
            continue
        seen.add(href)
        chapters.append(href)

    # ---- 重写每个 xhtml
    body_re = re.compile(r'(<body[^>]*>)(.*)(</body>)', re.S)
    new_chapters = []
    for ch in chapters:
        if ch.endswith("titlepage.xhtml"):
            continue                                  # 重新生成
        raw = src.read(ch).decode("utf-8")
        if re.search(r'<body[^>]*>.*?<img', raw, re.S) and "<html" in raw:
            raw = re.sub(r'xmlns:epub="http://www.idpf.org/2007/ops"', '', raw)
        mm = body_re.search(raw)
        if not mm:
            continue
        raw = raw[:mm.start(2)] + restructure(mm.group(2)) + raw[mm.end(2):]
        # 章节锚点改 ASCII（中文字符属性是已知的丢图雷区）
        seq = [0]

        def uniq(m):
            seq[0] += 1
            return f'<section id="s{seq[0]:03d}"'      # 顺序编号，天然不重复

        raw = re.sub(r'<section id="([^"]*)"', uniq, raw)
        # 其余中文 id 也换 ASCII（书内锚点指向这些 id 的同步替换）
        raw = re.sub(r'\bid="([^"]*[^\x00-\x7f][^"]*)"',
                     lambda m: f'id="{ascii_id(m.group(1), "id")}"', raw)
        raw = re.sub(r'href="#([^"]*)"',
                     lambda m: m.group(0) if re.fullmatch(r"s\d{3}", m.group(1))
                     else f'href="#{ascii_id(m.group(1), "id")}"', raw)
        # 去掉 pandoc 自带的海量内联 <style>（微信读书本来就忽略，还会干扰导入）
        raw = re.sub(r'<style[^>]*>.*?</style>', '', raw, flags=re.S)
        raw = strip_aria(raw)
        # pandoc 的 [@人名] 引用样式（<span class="citation" data-cites="…">）在微信读书里很难看，
        # 还原成纯文本 @人名
        raw = re.sub(r'<span\s+class="citation"[^>]*>(.*?)</span>',
                     lambda m: "@" + re.sub(r'<[^>]+>', '', m.group(1)).strip().lstrip("@"),
                     raw, flags=re.S)
        new_chapters.append((ch, raw))

    # 封面
    cover_lines = [l for l in args.cover_text.split("\n") if l.strip()] or [title]
    cover_rel = os.path.join(work, "cover.jpg")
    make_cover(cover_rel, cover_lines, byline=author)
    with open(cover_rel, "rb") as f:
        cover_bytes = f.read()

    cover_xhtml = ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE html>\n'
                   '<html xmlns="http://www.w3.org/1999/xhtml" lang="zh-CN">\n'
                   '<head><meta charset="utf-8"/><title>封面</title></head>\n'
                   '<body>\n<div class="cover"><p><img src="../media/cover.jpg" '
                   'alt="封面" class="cover"/></p></div>\n</body></html>')
    title_xhtml = ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE html>\n'
                   '<html xmlns="http://www.w3.org/1999/xhtml" lang="zh-CN">\n'
                   f'<head><meta charset="utf-8"/><title>{title}</title>'
                   '<link rel="stylesheet" type="text/css" href="../styles/stylesheet1.css"/></head>\n'
                   '<body><div class="titlepage">\n'
                   f'<h1 class="book-title">{title}</h1>\n<p class="book-author">{author}</p>\n'
                   '</div></body></html>')

    # 组装 epub 目录
    epub_root = os.path.join(work, "epub")
    with open(os.path.join(epub_root, "styles", "stylesheet1.css"), "w", encoding="utf-8") as f:
        f.write(CSS)
    with open(os.path.join(epub_root, "text", "cover.xhtml"), "w", encoding="utf-8") as f:
        f.write(cover_xhtml)
    with open(os.path.join(epub_root, "text", "title_page.xhtml"), "w", encoding="utf-8") as f:
        f.write(title_xhtml)
    for ch, raw in new_chapters:
        dest = os.path.join(epub_root, ch)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "w", encoding="utf-8") as f:
            f.write(raw)

    # ---- 切卷
    if args.split_xhtml:
        n = args.split_xhtml
        groups = [new_chapters[i:i + n] for i in range(0, len(new_chapters), n)]
    else:
        groups = [new_chapters]

    shared = {}
    media_dir = os.path.join(epub_root, "media")
    os.makedirs(media_dir, exist_ok=True)
    outputs = []
    total_imgs = 0
    total_stats = {"dedup": 0, "shrunk": 0, "copied": 0}
    for gi, group in enumerate(groups, 1):
        outsuf = "" if len(groups) == 1 else f"-第{gi}卷"
        out_path = os.path.splitext(args.out)[0] + outsuf + ".epub"
        vol_title = title if len(groups) == 1 else f"{title}（第{gi}卷）"
        vdir = os.path.join(work, f"vol{gi:02d}")

        nav_items, ncx_items, manifest, spine_xml = [], [], [], []
        manifest.append('<item id="css" href="styles/stylesheet1.css" media-type="text/css"/>')
        manifest.append('<item id="cover_img" href="media/cover.jpg" media-type="image/jpeg" properties="cover-image"/>')
        manifest.append('<item id="cover_xhtml" href="text/cover.xhtml" media-type="application/xhtml+xml"/>')
        manifest.append('<item id="title_page_xhtml" href="text/title_page.xhtml" media-type="application/xhtml+xml"/>')
        manifest.append('<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>')
        manifest.append('<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>')
        spine_xml += ['<itemref idref="cover_xhtml" linear="yes"/>',
                      '<itemref idref="title_page_xhtml" linear="yes"/>']
        mi = 0
        img_ids = {}
        vol_fix = {ch: fix_images(restructure(raw), store) for ch, raw in group}
        # 本卷图片一次落盘到共享 media/，后面所有卷直接复用（不再重复压缩）
        for arc, data in store.out.items():
            shared.setdefault(arc, None)
            full = os.path.join(media_dir, os.path.basename(arc))
            if not os.path.exists(full):
                with open(full, "wb") as f:
                    f.write(data)
        vol_stats = dict(store.stats)
        for idx, (ch, _raw) in enumerate(group):
            raw = vol_fix[ch]
            cid = f"ch{idx+1:03d}"
            # 图片 manifest 先去重登记，再把 src 映射成 item 引用（微信读书两种写法都认，
            # 这里保留标准 src 写法，只保证 manifest 完整）
            for s in IMG_RE.findall(raw):
                if s in img_ids:
                    continue
                ext = s.rsplit('.', 1)[-1].lower()
                item_id = f"img{len(img_ids)+1:04d}"
                img_ids[s] = item_id
                manifest.append(f'<item id="{item_id}" href="{s}" media-type="{MIME.get(ext, "application/octet-stream")}"/>')
            manifest.append(f'<item id="{cid}" href="{ch}" media-type="application/xhtml+xml"/>')
            spine_xml.append(f'<itemref idref="{cid}" linear="yes"/>')
            # 目录标题
            t = re.search(r'<h1[^>]*>(.*?)</h1>', raw, re.S)
            ttext = re.sub(r'<[^>]+>', '', t.group(1)).strip() if t else os.path.basename(ch)
            import html as _h
            nav_items.append(f'<li><a href="{ch}">{_h.escape(_h.unescape(ttext))}</a></li>')
            ncx_items.append(f'<navPoint id="np{idx+1:03d}" playOrder="{idx+1}">'
                             f'<navLabel><text>{_h.escape(_h.unescape(ttext))}</text></navLabel>'
                             f'<content src="{ch}"/></navPoint>')

        nav = ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE html>\n'
               '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="zh-CN">\n'
               '<head><meta charset="utf-8"/><title>目录</title></head>\n'
               '<body><nav epub:type="toc" id="toc"><h1>目录</h1><ol>'
               + "".join(nav_items) + '</ol></nav></body></html>')
        ncx = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">\n'
               f'<head><meta name="dtb:uid" content="{vol_title}"/></head>\n'
               f'<docTitle><text>{vol_title}</text></docTitle>\n<navMap>'
               + "".join(ncx_items) + '</navMap></ncx>')
        opf_new = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<package xmlns="http://www.idpf.org/2007/opf" unique-identifier="book-id" version="3.0">\n'
            '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/" '
            'xmlns:opf="http://www.idpf.org/2007/opf">\n'
            f'<dc:identifier id="book-id">{vol_title}-wx</dc:identifier>\n'
            f'<dc:title>{vol_title}</dc:title>\n'
            f'<dc:creator>{author}</dc:creator>\n'
            '<dc:language>zh-CN</dc:language>\n'
            f'<dc:date>{datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}</dc:date>\n'
            f'<meta property="dcterms:modified">{datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}</meta>\n'
            '<meta name="cover" content="cover_img"/>\n</metadata>\n<manifest>\n'
            + "\n".join(manifest) + '\n</manifest>\n<spine toc="ncx">\n'
            + "\n".join(spine_xml) + '\n</spine>\n</package>')
        with open(os.path.join(epub_root, "content.opf"), "w", encoding="utf-8") as f:
            f.write(opf_new)
        with open(os.path.join(epub_root, "nav.xhtml"), "w", encoding="utf-8") as f:
            f.write(nav)
        with open(os.path.join(epub_root, "toc.ncx"), "w", encoding="utf-8") as f:
            f.write(ncx)
        os.makedirs(os.path.join(epub_root, "META-INF"), exist_ok=True)
        with open(os.path.join(epub_root, "META-INF", "container.xml"), "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n<container version="1.0" '
                    'xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n<rootfiles>'
                    '<rootfile full-path="content.opf" media-type="application/oebps-package+xml"/>'
                    '</rootfiles>\n</container>')
        with open(os.path.join(epub_root, "mimetype"), "w") as f:
            f.write("application/epub+zip")

        # 出书前逐张核对：本卷引用的图和源包里的原图都必须存在，缺一张都不出书
        missing, badxml = [], []
        for ch, raw in group:
            raw = vol_fix[ch]
            for s in IMG_RE.findall(raw):
                if not os.path.exists(os.path.join(media_dir, os.path.basename(s))):
                    missing.append(s)
            body = re.search(r'<body[^>]*>(.*)</body>', raw, re.S)
            head = re.search(r'<html([^>]*)>', raw)
            ns = head.group(1).strip() if head else 'xmlns="http://www.w3.org/1999/xhtml"'
            if body and not wrap("body", ns, body.group(1)):
                badxml.append(ch)
        if missing:
            raise SystemExit(f"缺图 {len(missing)} 张：{missing[:5]}")
        if badxml:
            raise SystemExit(f"XHTML 不合法（多半是行内图拆分造成）：{badxml[:5]}")
        vol_media = sorted({os.path.basename(x) for r in vol_fix.values() for x in IMG_RE.findall(r)})
        media_dir_map = {f"media/{k}": v for k, v in store.out.items()}
        vol_fix_map = {ch: vol_fix[ch] for ch, _ in group}

        # 只把本卷的文件写进本卷目录（共享 media/ 按需拷一份），卷与卷之间不串内容
        group_files = ["content.opf", "nav.xhtml", "toc.ncx", "styles/stylesheet1.css",
                       "text/cover.xhtml", "text/title_page.xhtml"] + \
                      [ch for ch, _ in group] + ["media/cover.jpg"] + \
                      [f"media/{m}" for m in vol_media]
        for arc in group_files:
            dst = os.path.abspath(os.path.join(vdir, arc))
            if os.path.commonpath([os.path.abspath(vdir), dst]) != os.path.abspath(vdir):
                raise ValueError("无效的章节路径")
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if arc in media_dir_map:                  # 重编码后的图（文件名可能从 .jpeg 变 .jpg）
                with open(dst, "wb") as f:
                    f.write(media_dir_map[arc])
            elif arc == "media/cover.jpg":
                with open(dst, "wb") as f:
                    f.write(cover_bytes)
            elif arc in vol_fix_map:                  # 章节：写处理过图片路径的版本，不拷原始文件
                with open(dst, "w", encoding="utf-8") as f:
                    f.write(vol_fix_map[arc])
            else:
                shutil.copy2(os.path.join(epub_root, arc), dst)

        with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
            # mimetype 必须第一个且不压缩
            zi = zipfile.ZipInfo("mimetype")
            zi.compress_type = zipfile.ZIP_STORED
            zf.writestr(zi, "application/epub+zip")
            zf.write(os.path.join(epub_root, "META-INF", "container.xml"),
                     "META-INF/container.xml")
            for arc in group_files:
                zf.write(os.path.join(vdir, arc), arc)
        outputs.append(out_path)
        total_imgs += sum(len(IMG_RE.findall(r)) for r in vol_fix.values())
        for k in total_stats:
            total_stats[k] += vol_stats.get(k, 0)

    for p in outputs:
        print(f"✅ {p}  {os.path.getsize(p)/1024/1024:.1f} MB")
    print(f"   图片：{total_imgs} 处引用 · 去重 {total_stats['dedup']} · "
          f"缩图 {total_stats['shrunk']} · 原样 {total_stats['copied']}")
    print(f"   章数：{len(new_chapters)} · 卷数：{len(outputs)}")


if __name__ == "__main__":
    main()
