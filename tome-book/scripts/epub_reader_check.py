#!/usr/bin/env python3
"""
epub_reader_check.py — 出书后必跑：epubcheck + 双引擎结构自检

背景（2026-11-27）：发给用户的 epub「在微信读书不显示图、在 Apple 图书整本空白」，
连续踩了两轮。教训是**不能用自家 validate.py 当验收**——它对这两类问题都报「全部通过」。
验收只看三件事：

1. epubcheck 官方校验器：必须 0 error / 0 warning
2. 结构自检：OEBPS 布局、块级出图、manifest 完整、锚点有效
3. （可选）WKWebView 渲染一张图确认能真正画出来

用法：
  python3 epub_reader_check.py 书.epub [书2.epub ...]
  EPUBCHECK=/path/epubcheck.jar python3 epub_reader_check.py 书.epub

依赖：java（epubcheck 需要）。使用本地 EPUBCHECK 或 ~/.cache/epubcheck/ 下完整发行包。
"""
import io
import glob
import shutil
import os
import re
import subprocess
import sys
import zipfile

JAVA_CANDIDATES = [
    os.path.join(os.environ["JAVA_HOME"], "bin", "java") if os.environ.get("JAVA_HOME") else "",
    "/opt/homebrew/opt/openjdk@21/bin/java",
    "/opt/homebrew/opt/openjdk/bin/java",
    "/usr/bin/java",
]

def java_bin():
    for p in JAVA_CANDIDATES + [shutil.which("java") or ""]:
        if os.path.exists(p):
            try:
                subprocess.run([p, "-version"], capture_output=True, check=True)
                return p
            except Exception:
                continue
    return None


def epubcheck_jar():
    cache = os.path.expanduser("~/.cache/epubcheck")
    paths = [os.path.expanduser(os.environ.get("EPUBCHECK") or os.path.join(cache,"epubcheck.jar"))]
    paths.extend(sorted(glob.glob(os.path.join(cache,"*","epubcheck.jar")), reverse=True))
    return next((p for p in paths if os.path.isfile(p) and
                 os.path.isdir(os.path.join(os.path.dirname(p),"lib"))), None)


def structural(path):
    """返回问题列表（空 = 通过）。"""
    bad = []
    z = zipfile.ZipFile(path)
    names = [n for n in z.namelist() if not n.endswith("/")]
    if names[0] != "mimetype" or z.getinfo("mimetype").compress_type != zipfile.ZIP_STORED:
        bad.append("mimetype 不是第一个或不压缩（Apple 图书会当坏包）")
    c = z.read("META-INF/container.xml").decode("utf-8")
    opf = re.search(r'full-path="([^"]+)"', c).group(1)
    if not opf.startswith("OEBPS/"):
        bad.append(f"OPF 不在 OEBPS/ 下（{opf}）：Apple 图书会忽略根目录内容，整本空白")
    opf_dir = os.path.dirname(opf)
    text = z.read(opf).decode("utf-8")
    ids = dict(re.findall(r'<item\b[^>]*\bid="([^"]+)"[^>]*\bhref="([^"]+)"', text))
    for iid, href in ids.items():
        full = os.path.normpath(os.path.join(opf_dir, href)).replace(os.sep, "/")
        if full not in names:
            bad.append(f"manifest 里的文件不存在：{href}")
    if "cover-image" not in text:
        bad.append("缺少 properties=\"cover-image\"：书架无封面")

    # 每章：图片必须是块级 callout，不能有 figure/figcaption，引用都存在
    img_total = 0
    for n in names:
        if not (n.endswith(".xhtml") and "/text/" in n):
            continue
        s = z.read(n).decode("utf-8")
        img_total += s.count("<img")
        if "<figure" in s or "<figcaption" in s:
            bad.append(f"{n}: 还有 <figure>/<figcaption>（微信读书会整段丢图）")
        # 只看「一个 <p> 里既有文字又有 img」（<div class="callout"><p><img/></p></div> 是合格的）
        in_p = re.findall(r'<p[^>]*>(?![^<]*<img)(?:[^<]|<(?!img|/p|div|/div)[^>]*>)*?<img', s, re.S)
        if in_p and not n.endswith("cover.xhtml"):
            bad.append(f"{n}: {len(in_p)} 处图片还在 <p> 里（图文同段会丢图）")
        page_dir = os.path.dirname(n)

        def locate(ref, base):
            # 先按当前文件目录解析（EPUB 里两种写法都常见），再按 OPF 目录
            for b in (base, opf_dir):
                full = os.path.normpath(os.path.join(b, ref)).replace(os.sep, "/")
                if full in names:
                    return full
            return None

        for src in re.findall(r'<img\b[^>]*?src="([^"]+)"', s):
            if locate(src, page_dir) is None:
                bad.append(f"{n}: 图片不存在 {src}")
        for href in re.findall(r'href="([^"]+#[^"]+)"', s):
            fp, _, anchor = href.partition("#")
            full = locate(fp, page_dir)
            if full in names:
                tgt = z.read(full).decode("utf-8").replace("\n", "")
                if f'id="{anchor}"' not in tgt:
                    bad.append(f"{n}: 锚点失效 {href}")
        if 'epub:' in s and "xmlns:epub" not in s:
            bad.append(f"{n}: 用了 epub: 但没声明 xmlns:epub（epubcheck FATAL）")
    if img_total == 0:
        bad.append("全书没有图片（如果不是有意为之，说明图没进去）")
    return bad


def check(path):
    print(f"\n=== {os.path.basename(path)} （{os.path.getsize(path)/1024/1024:.1f} MB）")
    fails = structural(path)
    for f in fails:
        print("  ❌ 结构:", f)
    if not fails:
        print("  ✅ 结构：OEBPS 布局 / 块级出图 / manifest / 锚点 全部正常")

    jb, jar = java_bin(), epubcheck_jar()
    if not jb or not jar:
        print("  ⚠️ 没找到 java 或 epubcheck，跳过官方校验（务必手动确认）")
        return len(fails) + 1
    r = subprocess.run([jb, "-jar", jar, path], capture_output=True, text=True)
    out = (r.stdout or "") + (r.stderr or "")
    issues = [l for l in out.splitlines() if l.startswith(("ERROR", "FATAL", "WARNING"))]
    if r.returncode == 0 and not issues:
        print("  ✅ epubcheck：0 error / 0 warning")
        return len(fails)
    print(f"  ❌ epubcheck：{len(issues)} 条问题")
    for line in issues[:8]:
        print("     ", line[:160])
    if not issues and r.returncode != 0:
        print("  ⚠️ epubcheck 异常退出（多半是环境问题），")
    return len(fails) + 1


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not args:
        raise SystemExit("用法：python3 epub_reader_check.py 书.epub [...]")
    total = sum(check(p) for p in args)
    print("\n" + ("全部通过，可以发。" if total == 0 else f"共 {total} 个问题，先修再发。"))
    return 0 if total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
