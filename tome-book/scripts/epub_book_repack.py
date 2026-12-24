#!/usr/bin/env python3
"""
epub_book_repack.py — 把「根目录放内容」的 epub 重排成 Apple Books 认的结构

背景（2026-11-27 实测）：
- 微信读书对根目录放 text/ media/ 的 epub 能读，但 **Apple 图书（macOS 图书 App）会忽略
  ZIP 根目录下的内容**，只认 mimetype / META-INF/ 与 OPF 所在目录，于是正文/图片全空白。
- 重排成标准 OEBPS/ 布局即可两边都读：

    book.epub
    ├── mimetype                     ← 第一个、不压缩
    ├── META-INF/container.xml       ← full-path="OEBPS/content.opf"
    └── OEBPS/{content.opf,nav.xhtml,toc.ncx,text/,media/,styles/}

同时做的合规修补（epubcheck 能过）：
- 所有 XHTML 补 XML 声明；正文页去掉 `xmlns:epub`（Apple 严格校验会因此失败）
- `<img>` 一律写成 `<img … />`（不能在标签里留裸 `>`）
- nav 加 toc + 内联 `<title>`，媒体类型按扩展名规范（.jpg → image/jpeg）

用法：
  python3 epub_book_repack.py --src 书.epub --out 书-apple.epub
  python3 epub_book_repack.py --src 书.epub --out 目录/ --split-xhtml 12
"""
import argparse, os, re, shutil, zipfile

MIME = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
        "gif": "image/gif", "webp": "image/webp", "svg": "image/svg+xml"}

XML_DECL = '<?xml version="1.0" encoding="UTF-8"?>\n'
APPLE_COVER_CSS = ('body{margin:0;padding:0;text-align:center;display:flex;'
                   'align-items:center;justify-content:center;min-height:100vh}'
                   'img{max-width:100%;max-height:100vh;width:auto;height:auto}')


def read(z, name):
    return z.read(name).decode("utf-8")


def fix_xhtml(name, s):
    """返回合规的 XHTML 文本。"""
    is_nav = name.endswith("nav.xhtml")
    if not s.lstrip().startswith("<?xml"):
        s = XML_DECL + s.lstrip("\n")
    s = re.sub(r'</?[a-zA-Z]+[^>]*?>',
               lambda m: m.group(0).rstrip() if m.group(0).startswith("</") else
               _fix_tag(m.group(0)), s)
    if not is_nav:
        # 正文页不需要 epub: 前缀，Apple 严格解析会因此报错
        s = re.sub(r'\s+xmlns:epub="[^"]*"', '', s)
    return s


def _fix_tag(tag):
    """把 <img src=x /> 里多余的空白清掉；保证 '/>' 前有一个空格。"""
    if tag.endswith("/>"):
        return tag[:-2].rstrip() + " />"
    return tag


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True, help=".epub 文件，或目录（配 --split-xhtml 切卷）")
    ap.add_argument("--split-xhtml", type=int, default=0)
    ap.add_argument("--title", default="")
    ap.add_argument("--name", default="", help="切卷时的档名前缀（默认用源文件名）")
    args = ap.parse_args()

    z = zipfile.ZipFile(args.src)
    opf_path = "content.opf"
    c = read(z, "META-INF/container.xml")
    m = re.search(r'full-path="([^"]+)"', c)
    if m:
        opf_path = m.group(1)
    opf_dir = os.path.dirname(opf_path)
    root_dir = os.path.dirname(opf_dir)          # OPF 的上一级，内容从这层开始搬
    BOOK = "OEBPS"                               # Apple 图书只认内容目录，根目录一律忽略
    opf = read(z, opf_path)
    names = z.namelist()
    title = args.title or (re.search(r'<dc:title>([^<]*)</dc:title>', opf) or [None, "书"])[1]

    items = re.findall(r'<item\b[^>]*\bid="([^"]+)"[^>]*\bhref="([^"]+)"[^>]*/?>', opf)
    href = dict(items)
    spine_ids = re.findall(r'<itemref\b[^>]*\bidref="([^"]+)"', opf)
    spine_hrefs = [href[i] for i in spine_ids if i in href]

    # 计算需要重写的 href → 新相对路径（统一放进 OEBPS/ 下同名位置）
    def new_path(h):
        """旧包内路径 → 新包内路径（整棵树平移到 OEBPS/ 下）。"""
        old = os.path.normpath(os.path.join(opf_dir, h)).replace(os.sep, "/")
        rel = os.path.relpath(old, root_dir).replace(os.sep, "/") if root_dir else old
        return f"{BOOK}/{rel}"

    def old_path(h):
        return os.path.normpath(os.path.join(opf_dir, h)).replace(os.sep, "/")

    files = {}                                   # 目标名 -> bytes
    targets = set(old_path(h) for _, h in items if old_path(h) in names)
    for iid, h in items:
        old_name = old_path(h)
        if old_name not in names:
            continue
        src_name = new_path(h)
        if src_name.endswith(".xhtml"):
            s = fix_xhtml(old_name, read(z, old_name))
            s = fix_refs(s, old_name, src_name, targets, new_path)
            files[src_name] = s.encode("utf-8")
        else:
            files[src_name] = z.read(old_name)

    # 封面页给 Apple 用全屏 CSS
    if f"{BOOK}/text/cover.xhtml" in files:
        s = files[f"{BOOK}/text/cover.xhtml"].decode("utf-8")
        if "<style" not in s:
            s = s.replace("</head>", f"<style>{APPLE_COVER_CSS}</style></head>", 1)
        files[f"{BOOK}/text/cover.xhtml"] = s.encode("utf-8")

    # OPF：href 改成相对 OEBPS/ 的路径 + 媒体类型规范
    new_opf = opf
    for iid, h in items:
        old = os.path.normpath(os.path.join(opf_dir, h)).replace(os.sep, "/")
        if old in names:                          # 只在原包里真有这个文件时才改
            rel = os.path.relpath(os.path.join(BOOK, os.path.relpath(old, root_dir)),
                                  BOOK + "/" + opf_dir).replace(os.sep, "/")
            rel = os.path.normpath(rel).replace(os.sep, "/")
            new_opf = new_opf.replace(f'href="{h}"', f'href="{rel}"')
    for iid, h in items:
        ext = h.rsplit(".", 1)[-1].lower()
        if h.startswith("media/") or h.split("/")[-1].lower().endswith(tuple(MIME)):
            mt = MIME.get(ext)
            if mt:
                new_opf = re.sub(rf'(<item\b[^>]*href="{re.escape(h)}"[^>]*media-type=")[^"]*"',
                                 rf'\g<1>{mt}"', new_opf)
    if not new_opf.lstrip().startswith("<?xml"):
        new_opf = XML_DECL + new_opf
    files[f"{BOOK}/{opf_path}"] = new_opf.encode("utf-8")

    # OPF 重排后标识符统一（NCX-001：toc.ncx 的 dtb:uid 必须等于 OPF 的 unique-identifier 值）
    # 注意：raw string 里不能写 \g<1>（r'\\g<1>' 会变成字面两反斜杠），直接用函数式替换
    m_uid = (re.search(r'<dc:identifier[^>]*id="book-id"[^>]*>([^<]+)</dc:identifier>', new_opf)
             or re.search(r'<dc:identifier[^>]*>([^<]+)</dc:identifier>', new_opf))
    book_uid = (m_uid.group(1) if m_uid else title).strip()
    ncx_name = "toc.ncx"
    _ncx_key = f"{BOOK}/{opf_dir}/{ncx_name}".replace("//", "/")
    if _ncx_key in files:
        ncx = files[_ncx_key].decode("utf-8")
        ncx = re.sub(r'(<meta name="dtb:uid" content=")[^"]*(")',
                     lambda m: m.group(1) + book_uid + m.group(2), ncx)
        files[_ncx_key] = ncx.encode("utf-8")

    # nav 里补内联标题
    if f"{BOOK}/nav.xhtml" in files:
        nav = files[f"{BOOK}/nav.xhtml"].decode("utf-8")
        nav = re.sub(r'<li><a href="([^"]+)">([^<]*)</a></li>',
                     r'<li><a href="\1"><span>\2</span></a></li>', nav)
        files[f"{BOOK}/nav.xhtml"] = nav.encode("utf-8")

    container = (XML_DECL +
                 '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                 f'<rootfiles><rootfile full-path="{BOOK}/{opf_path}" '
                 'media-type="application/oebps-package+xml"/></rootfiles></container>')

    def build(zip_path, keep):
        os.makedirs(os.path.dirname(zip_path) or ".", exist_ok=True)
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            zi = zipfile.ZipInfo("mimetype")
            zi.compress_type = zipfile.ZIP_STORED
            zf.writestr(zi, "application/epub+zip")
            zf.writestr("META-INF/container.xml", container)
            for n in keep:
                zf.writestr(n, files[n])

    if args.split_xhtml:
        # 按 spine 顺序切卷：每卷保留封面/扉页 + 若干正文页 + 全部媒体/样式
        is_content = lambda h: h.startswith(os.path.join(opf_dir, "text") + "/") and h.endswith(".xhtml")
        front = [h for h in spine_hrefs if not is_content(h)]
        body = [h for h in spine_hrefs if is_content(h)]
        groups = [body[i:i + args.split_xhtml] for i in range(0, len(body), args.split_xhtml)]
        out_dir = args.out
        os.makedirs(out_dir, exist_ok=True)
        order = {h: i for i, h in enumerate(spine_hrefs)}
        made = []
        for gi, g in enumerate(groups, 1):
            vol_title = f"{title}（第{gi}卷）" if len(groups) > 1 else title
            keep_old = set(front) | set(g)
            vol_opf = new_opf
            for h in body:
                if h in g:
                    continue
                iid = _id_of(items, h)
                vol_opf = re.sub(rf'<itemref\b[^>]*\bidref="{re.escape(iid)}"[^>]*/>\n?', '', vol_opf)
            vol_opf = re.sub(r'<dc:title>[^<]*</dc:title>', f'<dc:title>{vol_title}</dc:title>', vol_opf)
            vol_files = dict(files)
            vol_files[f"{BOOK}/{opf_path}"] = vol_opf.encode("utf-8")
            kept_rel = {os.path.relpath(f"{BOOK}/{x}", BOOK) for x in g + front}
            for toc_name in ("nav.xhtml", ncx_name):
                key = f"{BOOK}/{opf_dir}/{toc_name}" if toc_name != "nav.xhtml" else f"{BOOK}/nav.xhtml"
                if key not in vol_files:
                    continue
                toc = vol_files[key].decode("utf-8")
                if toc_name == "nav.xhtml":
                    toc = re.sub(r'<li><a href="([^"]+)">.*?</a></li>',
                                 lambda m: m.group(0) if m.group(1).split("#")[0] in kept_rel else '', toc, flags=re.S)
                else:
                    toc = re.sub(r'<navPoint\b.*?<content src="([^"]+)".*?</navPoint>',
                                 lambda m: m.group(0) if m.group(1) in kept_rel else '', toc, flags=re.S)
                    toc = re.sub(r'playOrder="\d+"', 'playOrder="1"', toc)
                vol_files[key] = toc.encode("utf-8")
            keep = [n for n in vol_files
                    if not (n.startswith(f"{BOOK}/{opf_dir}/text/") and n.endswith(".xhtml"))
                    or (f"{os.path.relpath(n, BOOK)}" in keep_old)]
            stem = args.name or os.path.splitext(os.path.basename(args.src))[0]
            out = os.path.join(out_dir, f"{stem}-第{gi}卷.epub")
            saved, files = files, vol_files
            build(out, sorted(keep))
            files = saved
            made.append(out)
        for p in made:
            print(f"✅ {p}  {os.path.getsize(p)/1024/1024:.1f} MB")
    else:
        build(args.out, sorted(files))
        print(f"✅ {args.out}  {os.path.getsize(args.out)/1024/1024:.1f} MB")


def _id_of(items, h):
    for iid, href in items:
        if href == h:
            return iid
    return h


def _resolve(ref, targets):
    """把正文里的引用解析成包内旧路径；解析不到（Obsidian 内链等）返回 None。"""
    fp = ref.split("#")[0]
    if not fp:
        return None
    p = os.path.normpath(fp).replace(os.sep, "/")
    return p if p in targets else None


def fix_refs(s, cur, new_cur, targets, new_path):
    """把包内引用从旧位置换算到新位置；解析不到目标的一律去链接化（epubcheck 会报 RSC-007）。"""
    def href_sub(m):
        ref = m.group(1)
        if re.match(r'^(https?:|data:|mailto:|epub:|#)', ref):
            return m.group(0)
        t = _resolve(ref, targets)
        if t is None:
            return m.group(2)                     # 只留文字
        frag = "#" + ref.split("#", 1)[1] if "#" in ref else ""
        rel = os.path.relpath(new_path(t), os.path.dirname(new_cur)).replace(os.sep, "/")
        return f'<a href="{rel}{frag}">{m.group(2)}</a>'

    def src_sub(m):
        ref = m.group(1)
        t = _resolve(ref, targets)
        if t is None:
            return m.group(0)
        rel = os.path.relpath(new_path(t), os.path.dirname(new_cur)).replace(os.sep, "/")
        return f'src="{rel}"'

    s = re.sub(r'<a\b[^>]*?\bhref="([^"]+)"[^>]*>(.*?)</a>', href_sub, s, flags=re.S)
    s = re.sub(r'\bsrc="([^"]+)"', src_sub, s)
    return s


if __name__ == "__main__":
    main()
