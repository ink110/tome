#!/usr/bin/env python3
"""
epub_compat.py — tome 族成书的「三件套」发布处理（2026-11-27 从实战踩坑沉淀）

两个构建器（build_book.py 经典版 / build_preserve.py 保留版）都必须走这里，
输出才能同时被 **微信读书** 和 **Apple 图书** 正常显示图片。

踩过的坑（每一类都真实发生过，导致用户肉眼看到「一张图都没有」）：

1. 图片落在 `<figure>` + `<figcaption>` 里
   微信读书的正文清洗只认块里的 <img>，figure 容器里的图整段丢弃。
   → 一律 `<div class="callout"><p><img/></p></div>` + `<div class="caption">`。

2. 图片和文字挤在同一个 `<p>` 里
   pandoc 把「句子前半 ![](x.jpg) 句子后半」渲染成行内图，清洗时只留文字。
   → 拆成独立块，图注保持独立段落。

3. Apple 图书忽略 ZIP 根目录
   `text/ media/ styles/` 直接放根目录、OPF 在根目录时，Apple 图书打开是**整本空白**
   （正文和图片一起没了）。→ 整棵树搬进 `OEBPS/`，`container.xml` 指向 `OEBPS/content.opf`。

4. 其他让解析器静默失败的小地方
   - 缺 XML 声明、正文页带 `xmlns:epub`（Apple 严格解析报错）
   - `mimetype` 被压缩 / 不在第一位
   - 缺封面页 / `properties="cover-image"` / `<meta name="cover">`
   - `toc.ncx` 的 `dtb:uid` 与 OPF 标识符不一致
   - 章节 id 用中文（部分阅读器导入降级）
   - 指向书里不存在文件的 Obsidian 内链（epubcheck RSC-007）

用法（构建器里调用）：

    from epub_compat import wx_normalize_dir, repack_oebps
    wx_normalize_dir(epub_root)   # 步骤 1、2、4 的文本部分
    ...写 OPF / ZIP...
    repack_oebps(out_epub, out_epub)                                  # 步骤 3，原地重排

也可以单独跑已出的 epub（等价于 repack_oebps 的便捷入口）：

    python3 epub_compat.py --src 旧书.epub --out 新书.epub

出完书一律验收（结构 + epubcheck 0/0）：

    python3 epub_reader_check.py 书.epub
"""
import argparse, os, re, zipfile

MIME = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
        "gif": "image/gif", "webp": "image/webp", "svg": "image/svg+xml"}
XML_DECL = '<?xml version="1.0" encoding="UTF-8"?>\n'
APPLE_COVER_CSS = ('body{margin:0;padding:0;text-align:center;display:flex;'
                   'align-items:center;justify-content:center;min-height:100vh}'
                   'img{max-width:100%;max-height:100vh;width:auto;height:auto}')

IMG_RE = re.compile(r'<img\b[^>]*?src="[^"]+"[^>]*?/?>', re.S)
CALLOUT_RE = re.compile(r'<div class="callout">(?:\s*<p>)*\s*<img\b.*?</div>', re.S)


# ------------------------------------------------------------------ 文本层
def restructure(body):
    """把 figure / 行内 img 统一成块级 div.callout，图注变 div.caption。幂等。"""
    tokens = {}
    # 目录页（nav）里的 <a href="text/ch001.xhtml#…"> 不是「行内图/内链」，
    # 重排阶段目标文件都在包里，但也不能被去链接化渲染成文字：一律保留原样
    nav_links = []

    def keep_nav_link(m):
        k = f"\x00L{len(nav_links)}\x00"
        nav_links.append(m.group(0))
        return k

    body = re.sub(r'<a\b[^>]*>.*?</a>', keep_nav_link, body, flags=re.S)

    def to_token(m):
        """裸 img → 占位（块级 marker），最后统一还原成 div.callout。"""
        k = f"\x00I{len(tokens)}\x00"
        src = re.search(r'src="([^"]+)"', m.group(0))
        alt = re.search(r'alt="([^"]*)"', m.group(0))
        tokens[k] = (f'<div class="callout"><p><img src="{src.group(1) if src else ""}" '
                     f'alt="{alt.group(1) if alt else ""}" class="wximg" /></p></div>')
        return f"<xcallout>{k}</xcallout>"

    def block_to_token(m):
        k = f"\x00I{len(tokens)}\x00"
        tokens[k] = m.group(0)
        return f"<xcallout>{k}</xcallout>"

    body = CALLOUT_RE.sub(block_to_token, body)
    body = re.sub(r'<figure\b', '<div class="figure"', body, flags=re.I)
    body = re.sub(r'</figure>', '</div>', body, flags=re.I)
    body = re.sub(r'<figcaption\b[^>]*>', '<div class="caption">', body, flags=re.I)
    body = re.sub(r'</figcaption>', '</div>', body, flags=re.I)
    body = IMG_RE.sub(to_token, body)

    # 行内图：<p>…<xcallout>…</xcallout>…</p> 拆成独立块
    # 段内软换行 \n 是 pandoc 的折行，不是段落分隔：切开后要能并回去
    out, pos = [], 0
    for m in re.finditer(r'<p(?:\s[^>]*)?>', body):
        if m.start() < pos:
            continue
        close = body.find('</p>', m.end())
        if close < 0:
            break
        inner = body[m.end():close]
        if "<xcallout>" not in inner:
            continue
        open_tag = m.group(0)
        chunks, buf = [], []

        def flush():
            txt = "".join(buf).strip()
            buf.clear()
            if txt:
                chunks.append(f"{open_tag}{txt}</p>")

        for piece in re.split(r'(<xcallout>.*?</xcallout>)', inner, flags=re.S):
            if piece.startswith("<xcallout>"):
                flush()
                chunks.append(piece)
            else:
                buf.append(piece)
        flush()
        out.append(body[pos:m.start()])
        out.append("\n\x02\n".join(c.replace("\n", "\n\x01\n") for c in chunks))
        pos = close + len("</p>")
    out.append(body[pos:])
    body = "".join(out)

    body = re.sub(r'</p>\s*(?:\x01|\x02)\s*(?:\x01|\x02)?\s*<p>',
                  lambda m: "</p>" if "\x01" in m.group(0) else "</p>\n<p>", body)
    body = body.replace("\n\x01\n", "\n").replace("\n\x02\n", "\n")
    for k, v in tokens.items():
        body = body.replace(f"<xcallout>{k}</xcallout>", v)
    for k, v in enumerate(nav_links):
        body = body.replace(f"\x00L{k}\x00", v)
    return body


def _repair_dropped_space(s):
    """pandoc 对长 id 会换行，<section 与 id="…" 之间的空格可能被吃掉，
    变成 <sectionid="x">，epubcheck 直接 FATAL(RSC-016)。补回空格。"""
    return re.sub(r'<(section|div|span|p|h[1-6]|a|li|nav|body|html)(id|class|lang|epub:type)=',
                  r'<\g<1> \g<2>=', s)


def strip_aria(s):
    return re.sub(r'\s+aria-[a-z]+="[^"]*"', '', s)


def wx_normalize_html(s, anchors=None, name=""):
    """一个 XHTML 文件的完整文本层处理（不动资源路径）。"""
    s = _repair_dropped_space(s)
    m = re.search(r'(<body[^>]*>)(.*)(</body>)', s, re.S)
    if m:
        s = s[:m.start(2)] + restructure(m.group(2)) + s[m.end(2):]
    s = re.sub(r'<style[^>]*>.*?</style>', '', s, flags=re.S)
    s = strip_aria(s)
    # pandoc 的 [@人名] → @人名
    s = re.sub(r'<span\s+class="citation"[^>]*>(.*?)</span>',
               lambda mm: "@" + re.sub(r'<[^>]+>', '', mm.group(1)).strip().lstrip("@"),
               s, flags=re.S)
    # 章节 id / 书内锚点改纯 ASCII（中文 id 会让部分阅读器导入降级）
    # 只处理正文 section；nav/NCX 里的 href 指向 "text/ch001.xhtml#中文锚点"，
    # 统一改成按顺序编号的 sNNN，两边口径一致
    global ANCHORS
    anchor_map = anchors if anchors is not None else {}

    counter = [0]

    def sec_sub(m):
        old = m.group(1)
        counter[0] += 1                    # 按出现顺序编号，同名 id 也不会重复
        anchor_map[old] = f"s{counter[0]:03d}"
        return f'<section id="{anchor_map[old]}"'

    is_nav = ("nav.xhtml" in (name or "")) or ('<nav' in s and 'epub:type="toc"' in s)
    if is_nav:
        s = _rewrite_anchor_refs(s, anchor_map)
        s = _sanitize_toc_lists(s)
        return _add_landmark_types(s)

    s = re.sub(r'<section id="([^"]*)"', sec_sub, s)
    s = re.sub(r'\sid="([^"]*[^\x00-\x7f][^"]*)"',
               lambda mm: f'id="{anchor_map.get(mm.group(1)) or _ascii(mm.group(1))}"', s)
    # 书内锚点：本文件已经全用 sNNN 了，不需要再改（跨文件的锚点在 nav/NCX 里处理）
    return s


def _rewrite_anchor_refs(s, anchors):
    """nav 里的 "text/ch001.xhtml#中文锚点" → "#sNNN"。"""
    def sub(m):
        path, anchor = m.group(1), m.group(2)
        new = anchors.get(anchor)
        return f'{path}#{new}"' if new else m.group(0)

    # nav 里 <a href="text/ch001.xhtml#中文锚点"> 的引号前后是普通字符
    s = re.sub(r'(?<=["\'\s])([A-Za-z0-9_./-]+\.xhtml)#([^"#<>]+)"',
               lambda m: f'{m.group(1)}#{anchors.get(m.group(2), m.group(2))}"', s)
    # NCX 的引号周围不能是别的字母数字（否则会吃掉 XML 结束引号）
    s = re.sub(r'(?<=["\'\s])([A-Za-z0-9_./-]+\.xhtml)#([^"#<>]+?)"', sub, s)
    # NCX 里是 <content src="text/ch001.xhtml#中文锚点"/>（单引号或双引号）
    pat2 = re.compile(r'([A-Za-z0-9_./-]+\.xhtml)#([^"\'\s/>]+)(["\'])')
    return pat2.sub(lambda m: f'{m.group(1)}#{anchors.get(m.group(2), m.group(2))}{m.group(3)}', s)


LANDMARK_TYPES = {"cover.xhtml": "cover", "title_page.xhtml": "titlepage",
                  "titlepage.xhtml": "titlepage"}


def _add_landmark_types(s):
    m = re.search(r'(<nav[^>]*epub:type="landmarks".*?</nav>)', s, re.S)
    if not m:
        return s
    block = m.group(1)

    def fix(mm):
        tag = mm.group(0)
        if "epub:type=" in tag:
            return tag
        href = mm.group(1)
        for key, typ in LANDMARK_TYPES.items():
            if key == os.path.basename(href.split("#")[0]):
                return tag.replace("<a ", f'<a epub:type="{typ}" ', 1)
        if href.startswith("#"):
            return tag.replace("<a ", '<a epub:type="toc" ', 1)
        return tag

    block2 = re.sub(r'<a [^>]*href="([^"]+)"[^>]*>', fix, block)
    return s[:m.start(1)] + block2 + s[m.end(1):]


def _ascii(text):
    return re.sub(r'[^A-Za-z0-9]+', '-', text or "").strip('-') or "id"


ANCHORS = {}


def _dead_anchor_to_file(s, cur, ids_by_file, new_ids_for_nav=None):
    """把指向不存在锚点的链接降级为整文件跳转（epubcheck RSC-012）。"""
    base = os.path.dirname(cur)

    def sub(m):
        path, anchor = m.group(1), m.group(2)
        rel = path if not base else os.path.normpath(os.path.join(base, path)).replace(os.sep, "/")
        ids = ids_by_file.get(rel)
        if ids is not None and anchor not in ids:
            return f'{path}{m.group(3)}'
        return m.group(0)

    return re.sub(r'([A-Za-z0-9_./-]+\.xhtml)#([^"\'\s/>]+)(["\'])', sub, s)


def _sanitize_toc_lists(s):
    """<li> 里必须是先 <a>/<span> 再 <ol>，否则 epubcheck RSC-005。

    （classic 版早期把目录项文字直接塞在 li 里，重排后会被 epubcheck 抓出来。
    这里给没有 <a> 的条目补一层 <span>。）
    """
    pat = re.compile(r'<li>((?:[^<]|<(?!/?(?:a|li)\b)[^>]*>)*?)(<ol\b)', re.S)

    def fix(m):
        label, ol = m.group(1), m.group(2)
        if "<a" in label or not label.strip() or "<span>" in label:
            return m.group(0)
        return f'<li><span>{label.strip()}</span>{ol}'

    s = pat.sub(fix, s)
    s = re.sub(r'<li>\s*<span>\s*(.*?)\s*</span>\s*</li>',
               lambda m: f'<li><span>{m.group(1)}</span></li>', s)
    s = re.sub(r'<li>\s*<li>|<li></li>', '', s)
    # landmarks 里的 <a> 必须带 epub:type，否则 epubcheck RSC-005
    def add_type(m):
        href = re.search(r'href="([^"]+)"', m.group(1))
        href = href.group(1) if href else ""
        base = os.path.basename(href.split("#")[0])
        typ = LANDMARK_TYPES.get(base) or ("toc" if href.startswith("#") else "")
        return f'<a{(" epub:type=" + chr(34) + typ + chr(34)) if typ else ""}{m.group(1)}>'

    # 只给 landmarks 里的 <a> 换正确的 epub:type（目录里的 <a> 不动）
    m = re.search(r'<nav[^>]*epub:type="landmarks".*?</nav>', s, re.S)
    if m:
        blk = m.group(0)

        def retype(mm):
            href = re.search(r'href="([^"]+)"', mm.group(0)).group(1)
            base = os.path.basename(href.split("#")[0])
            typ = LANDMARK_TYPES.get(base) or ("toc" if href.startswith("#") else "")
            tag = re.sub(r'\s+epub:type="[^"]*"', '', mm.group(0))
            return tag.replace("<a", f'<a epub:type="{typ}"', 1) if typ else tag

        blk = re.sub(r'<a\b[^>]*\bhref="[^"]+"[^>]*>', retype, blk)
        s = s[:m.start()] + blk + s[m.end():]
    # 只有文字、没有链接也没有子列表的条目（如「扉页」）补 span
    return re.sub(r'<li>([^<>]+)</li>',
                  lambda m: f'<li><span>{m.group(1).strip()}</span></li>', s)


def wx_normalize_dir(epub_root, skip=()):
    """对已解压目录里所有 xhtml 做文本层规范化（含 nav/NCX 的锚点同步）。"""
    ANCHORS.clear()
    # 只处理一次：nav 放最后（它要引用正文已经编号好的锚点）
    all_files = []
    for root, _d, files in os.walk(epub_root):
        for fn in sorted(files):
            all_files.append((root, fn))
    # 正文先处理 → ANCHORS 齐了：先 nav，再 NCX（NCX 要查正文 id）
    def _order(rf):
        fn = rf[1]
        if fn.endswith("nav.xhtml"):
            return 1
        if fn.endswith(".ncx"):
            return 2
        return 0

    all_files.sort(key=_order)
    for root, fn in all_files:
        if not fn.endswith((".xhtml", ".html")) or fn in skip:
            continue
        path = os.path.join(root, fn)
        with open(path, encoding="utf-8") as f:
            s = f.read()
        s = wx_normalize_html(s, anchors=ANCHORS, name=fn)
        with open(path, "w", encoding="utf-8") as f:
            f.write(s)

    # 兜底：NCX 里指向的锚点若在目标章节里不存在，去掉 #anchor（改成整章跳转）
    ids_by_file = {}
    for root, _d, files in os.walk(epub_root):
        for fn in files:
            if fn.endswith(".xhtml") and fn != "nav.xhtml":
                p0 = os.path.join(root, fn)
                rel = os.path.relpath(p0, epub_root).replace(os.sep, "/")
                with open(p0, encoding="utf-8") as f:
                    ids_by_file[rel] = set(re.findall(r'\sid="([^"]+)"', f.read().replace("\n", "")))

    # nav 里同样兜底：锚点不存在就整章跳转（必须在 nav 重新编号之后跑）
    def _nav_dead(m):
        tgt = m.group(1)
        path, _, anchor = tgt.partition("#")
        rel = path
        ids = ids_by_file.get(rel)
        if ids is not None and anchor and anchor not in ids:
            return f'href="{path}"'
        return m.group(0)

    for root, _d, files in os.walk(epub_root):
        for fn in files:
            if fn != "nav.xhtml":
                continue
            p1 = os.path.join(root, fn)
            with open(p1, encoding="utf-8") as f:
                s = f.read()
            s = re.sub(r'href="([^"]+)"', lambda m: _nav_dead(m), s)
            with open(p1, "w", encoding="utf-8") as f:
                f.write(s)

    for root, _d, files in os.walk(epub_root):
        for fn in files:
            if fn != "nav.xhtml":
                continue
            p1 = os.path.join(root, fn)
            with open(p1, encoding="utf-8") as f:
                s = f.read()
            with open(p1, "w", encoding="utf-8") as f:
                f.write(_dead_anchor_to_file(s, os.path.relpath(p1, epub_root), ids_by_file))

    for root, _d, files in os.walk(epub_root):
        for fn in files:
            if not fn.endswith(".ncx"):
                continue
            ncx_path = os.path.join(root, fn)
            with open(ncx_path, encoding="utf-8") as f:
                s = f.read()

            def drop_dead(m, _base=os.path.dirname(ncx_path)):
                path, anchor = m.group(1), m.group(2)
                rel = os.path.relpath(os.path.join(_base, path), epub_root).replace(os.sep, "/")
                if rel in ids_by_file and anchor not in ids_by_file[rel]:
                    return f'{path}{m.group(3)}'
                return m.group(0)
            s = re.sub(r'([A-Za-z0-9_./-]+\.xhtml)#([^"\'\s/>]+)(["\'])', drop_dead, s)
            # playOrder 必须唯一；同一目标共用一个号（按出现顺序分配）
            order = {}
            def assign(m):
                block = m.group(0)
                src = re.search(r'<content src="([^"]+)"/>', block)
                tgt = src.group(1) if src else block
                if tgt not in order:
                    order[tgt] = len(order) + 1
                return re.sub(r'playOrder="\d+"', f'playOrder="{order[tgt]}"', block, count=1)

            s = re.sub(r'<navPoint\b.*?<content src="[^"]+"/>', assign, s, flags=re.S)
            with open(ncx_path, "w", encoding="utf-8") as f:
                f.write(s)

# ------------------------------------------------------------------ 结构层
def repack_oebps(src_epub, out_epub, book_dir="OEBPS"):
    """把「内容放 ZIP 根目录」的 epub 原地重排成 Apple 图书认的 OEBPS/ 布局。

    同时补 XML 声明、去正文页 xmlns:epub、对齐 ncx uid、内链去链接化、封面全屏 CSS。
    """
    z = zipfile.ZipFile(src_epub)
    names = [n for n in z.namelist() if not n.endswith("/")]
    c = z.read("META-INF/container.xml").decode("utf-8")
    opf_path = (re.search(r'full-path="([^"]+)"', c) or [None, "content.opf"])[1]
    if opf_path.startswith(book_dir + "/"):
        z.close()
        if os.path.abspath(src_epub) != os.path.abspath(out_epub):
            with open(out_epub, "wb") as f, open(src_epub, "rb") as g:
                f.write(g.read())
        print("   已是 OEBPS 布局，跳过重排")
        return out_epub

    opf_dir = os.path.dirname(opf_path)
    root_dir = os.path.dirname(opf_dir)
    opf = z.read(opf_path).decode("utf-8")
    items = re.findall(r'<item\b[^>]*\bid="([^"]+)"[^>]*\bhref="([^"]+)"[^>]*/?>', opf)

    def old_of(h):
        return os.path.normpath(os.path.join(opf_dir, h)).replace(os.sep, "/")

    def new_of(p):
        rel = os.path.relpath(p, root_dir).replace(os.sep, "/") if root_dir else p
        return f"{book_dir}/{rel}".replace("//", "/")

    targets = {old_of(h) for _, h in items if old_of(h) in names}
    uids = (re.search(r'<dc:identifier[^>]*id="book-id"[^>]*>([^<]+)</dc:identifier>', opf)
            or re.search(r'<dc:identifier[^>]*>([^<]+)</dc:identifier>', opf))
    book_uid = (uids.group(1) if uids else "").strip()

    files = {}
    for iid, h in items:
        old = old_of(h)
        if old not in names:
            continue
        new = new_of(old)
        if old.endswith(".xhtml"):
            s = z.read(old).decode("utf-8")
            if not s.lstrip().startswith("<?xml"):
                s = XML_DECL + s.lstrip("\n")
            s = _repair_dropped_space(s)             # <sectionid="x"> → <section id="x">
            # 自闭合标签规范化只针对空元素自身；<a>/<li> 之类不能被误改
            s = re.sub(r'<(img|br|hr|meta|link|input|col)\b([^<>]*?)\s*/?>',
                       lambda m: f'<{m.group(1)}{m.group(2).rstrip()} />'
                       if m.group(2).strip() else m.group(0), s, flags=re.I)
            # 正文页去掉 xmlns:epub（Apple 严格解析会因此报错），但页面上还在用
            # epub:type 时保住了命名空间声明，否则 epubcheck 直接 FATAL(RSC-016)
            if not old.endswith("nav.xhtml") and "epub:" not in s.split("<body")[1].split(">", 1)[1][:0] \
                    and not re.search(r'<(section|body|nav|aside)\b[^>]*\sepub:', s):
                s = re.sub(r'\s+xmlns:epub="[^"]*"', '', s)
            s = _fix_refs(s, old, new, targets, new_of)
            files[new] = s.encode("utf-8")
        else:
            files[new] = z.read(old)

    # 封面页全屏
    cov = f"{book_dir}/{opf_dir}/text/cover.xhtml".replace("//", "/")
    if cov in files:
        s = files[cov].decode("utf-8")
        if "<style" not in s:
            s = s.replace("</head>", f"<style>{APPLE_COVER_CSS}</style></head>", 1)
        files[cov] = s.encode("utf-8")

    # OPF
    new_opf = opf
    for iid, h in items:
        old = old_of(h)
        if old in names:
            rel = os.path.relpath(new_of(old), f"{book_dir}/{opf_dir}".replace("//", "/")).replace(os.sep, "/")
            new_opf = new_opf.replace(f'href="{h}"', f'href="{os.path.normpath(rel).replace(os.sep, "/")}"')
    for iid, h in items:
        mt = MIME.get(h.rsplit(".", 1)[-1].lower())
        if mt:
            new_opf = re.sub(rf'(<item\b[^>]*href="{re.escape(h)}"[^>]*media-type=")[^"]*"',
                             lambda m: f'{m.group(1)}{mt}"', new_opf)
    if not new_opf.lstrip().startswith("<?xml"):
        new_opf = XML_DECL + new_opf
    files[f"{book_dir}/{opf_path}".replace("//", "/")] = new_opf.encode("utf-8")

    # nav 死锚点兜底（锚点已在文本层 ASCII 化，这里按新包内路径核对一次）
    nav_key = [k for k in files if k.endswith("nav.xhtml")]
    if nav_key:
        k = nav_key[0]
        ids_abs = {}
        for name, data in files.items():
            if name.endswith(".xhtml") and not name.endswith("nav.xhtml"):
                ids_abs[name] = set(
                    re.findall(r'\sid="([^"]+)"', data.decode("utf-8").replace("\n", "")))
        base_abs = f"{book_dir}/{opf_dir}".replace("//", "/")


        def nav_fix(mm):
            tgt = mm.group(1)

            path, _, anchor = tgt.partition("#")
            abs_t = os.path.normpath(os.path.join(base_abs, path)).replace(os.sep, "/")
            ids = ids_abs.get(abs_t)
            if ids is not None and anchor and anchor not in ids:
                return path
            return tgt

        t = files[k].decode("utf-8")
        t = re.sub(r'href="([^"]+)"', lambda m: f'href="{nav_fix(m)}"', t)
        files[k] = t.encode("utf-8")

    # NCX uid 对齐（epubcheck NCX-001）
    ncx_key = f"{book_dir}/{opf_dir}/toc.ncx".replace("//", "/")
    if ncx_key in files and book_uid:
        ncx = files[ncx_key].decode("utf-8")
        ncx = re.sub(r'(<meta name="dtb:uid" content=")[^"]*(")',
                     lambda m: m.group(1) + book_uid + m.group(2), ncx)
        files[ncx_key] = ncx.encode("utf-8")

    container = (XML_DECL +
                 '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                 f'<rootfiles><rootfile full-path="{book_dir}/{opf_path}" '
                 'media-type="application/oebps-package+xml"/></rootfiles></container>')

    tmp = out_epub + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
        zi = zipfile.ZipInfo("mimetype")
        zi.compress_type = zipfile.ZIP_STORED
        zf.writestr(zi, "application/epub+zip")
        zf.writestr("META-INF/container.xml", container)
        for n in sorted(files):
            zf.writestr(n, files[n])
    z.close()
    os.replace(tmp, out_epub)

    print(f"   OEBPS 重排完成（{len(files)} 个文件）")
    return out_epub


def _resolve(ref, targets, base):
    """EPUB 约定：正文内相对路径是相对 OPF 所在目录（不是当前 xhtml）。"""
    fp = ref.split("#")[0]
    if not fp:
        return None
    p = os.path.normpath(os.path.join(base, fp)).replace(os.sep, "/")
    if p in targets:
        return p
    p2 = os.path.normpath(fp).replace(os.sep, "/")
    return p2 if p2 in targets else None


def _fix_refs(s, cur, new_cur, targets, new_of):
    # nav 的锚点已在前一步（文本层规范化）统一成 ASCII，这里只换文件路径
    base = os.path.dirname(cur)

    def href_sub2(m):
        ref = m.group(2)
        if re.match(r'^(https?:|data:|mailto:|epub:|#)', ref):
            return m.group(0)
        t = _resolve(ref, targets, base)
        if t is None:
            return m.group(3)                     # 书里没有的目标：去链接化，只留文字
        frag = "#" + ref.split("#", 1)[1] if "#" in ref else ""
        rel = os.path.relpath(new_of(t), os.path.dirname(new_cur)).replace(os.sep, "/")
        return f'{m.group(1)}{rel}{frag}">{m.group(3)}</a>'

    def src_sub(m):
        t = _resolve(m.group(1), targets, base)
        if t is None:
            return m.group(0)
        rel = os.path.relpath(new_of(t), os.path.dirname(new_cur)).replace(os.sep, "/")
        return f'src="{rel}"'

    s = re.sub(r'(<a\b[^>]*?\bhref=")([^"]+)"[^>]*>(.*?)</a>',
               lambda m: href_sub2(m), s, flags=re.S)
    return re.sub(r'\bsrc="([^"]+)"', src_sub, s)


# ------------------------------------------------------------------ CLI
def main():
    ap = argparse.ArgumentParser(description="把 epub 修成微信读书 + Apple 图书都能显示图片")
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    import shutil, tempfile
    tmp = tempfile.mkdtemp()
    try:
        with zipfile.ZipFile(args.src) as z:
            z.extractall(tmp)
        wx_normalize_dir(tmp)
        stage = os.path.join(tmp, "_stage.epub")
        with zipfile.ZipFile(stage, "w", zipfile.ZIP_DEFLATED) as zf:
            zi = zipfile.ZipInfo("mimetype")
            zi.compress_type = zipfile.ZIP_STORED
            zf.writestr(zi, "application/epub+zip")
            cpath = None
            for root, _d, files in os.walk(tmp):
                for fn in files:
                    full = os.path.join(root, fn)
                    arc = os.path.relpath(full, tmp)
                    if arc in ("mimetype", "_stage.epub"):
                        continue
                    zf.write(full, arc)
        repack_oebps(stage, args.out)
        print(f"✅ {args.out}  {os.path.getsize(args.out)/1024/1024:.1f} MB")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
