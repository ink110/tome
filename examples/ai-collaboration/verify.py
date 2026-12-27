"""按书外约定验收目录和出处，在内存里演示一次错跳。只用标准库。"""
import json
import posixpath
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / "study.json").read_text(encoding="utf-8"))


def check(book, targets):
    if len(targets) != 5:
        raise ValueError("应有五个章节入口")
    for i, (chapter, dst) in enumerate(zip(PLAN["chapters"], targets), 1):
        path = posixpath.normpath(posixpath.join("OEBPS", dst))
        page = ET.fromstring(book.read(path))
        title = page.findtext(".//{*}h1")
        if title != chapter["question"]:
            raise ValueError(f"第 {i} 章落点错误，实际标题为《{title}》")
        if i == 3 and not all(k in "".join(page.itertext()) for k in ("客服", "开发者", "246")):
            raise ValueError("第三章缺少约定的对照材料")
        links = [a.get("href", "") for a in page.findall(".//{*}a")]
        for case in chapter["cases"]:
            source = "src-" + case["source"] + ".xhtml"
            anchors = [s.partition("#")[2] for s in links if s.startswith(source + "#")]
            src = ET.fromstring(book.read(posixpath.join(posixpath.dirname(path), source)))
            ids = {e.get("id") for e in src.iter()}
            if not anchors or not all(a in ids for a in anchors):
                raise ValueError(f"第 {i} 章有失效出处 {source}")


with ZipFile(sys.argv[1] if len(sys.argv) > 1 else HERE / "book.epub") as archive:
    nav = ET.fromstring(archive.read("OEBPS/nav.xhtml"))
    items = nav.findall(".//{*}nav[@id='toc']/{*}ol/{*}li[1]/{*}ol/{*}li/{*}a")
    if [a.text for a in items] != [c["question"] for c in PLAN["chapters"]]:
        raise ValueError("目录与书外清单不一致")
    routes = [a.get("href") for a in items]
    check(archive, routes)
    print("通过 · 五章标题、第三章对照材料和出处链接")
    changed = routes.copy()
    changed[2] = routes[3]
    try:
        check(archive, changed)
    except ValueError as exc:
        if not str(exc).startswith("第 3 章落点错误"):
            raise
        print("识别出模拟故障 ·", exc)
    else:
        raise RuntimeError("没有识别出第三章错跳")
