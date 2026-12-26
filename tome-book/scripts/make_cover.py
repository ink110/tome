#!/usr/bin/env python3
"""Render a 1200×1800 editorial jacket locally, using an isolated Chrome profile."""
import argparse
from datetime import date
import html
from pathlib import Path
import re
import struct
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve()
for parent in HERE.parents:
    if (parent / "tome" / "lib" / "tome_common.py").is_file():
        sys.path.insert(0, str(parent / "tome" / "lib"))
        break

try:
    import tome_common as tc
except ImportError:
    tc = None

ASSETS = HERE.parents[1] / "assets"
STYLES = {"focus": "#fc4c1b", "orbit": "#e1ff49", "fold": "#2228b2", "classic": "#B03A2E"}


def template(title, subtitle="", author="", kicker="FIELD NOTES", year=None, style="focus", accent=None):
    if style not in STYLES:
        raise ValueError("未知封面样式")
    if not title.strip():
        raise ValueError("封面需要书名")
    accent = accent or STYLES[style]
    if not re.fullmatch(r"#[a-fA-F0-9]{6}", accent):
        raise ValueError("强调色请使用六位十六进制色值，例如 #ff531f")
    values = dict(TITLE=title, SUBTITLE=subtitle, AUTHOR=author, KICKER=kicker,
                  YEAR=str(date.today().year if year is None else year), STYLE=style, ACCENT=accent)
    for key, limit in dict(TITLE=120, SUBTITLE=120, KICKER=48, AUTHOR=120, YEAR=12).items():
        if len(values[key]) > limit:
            raise ValueError(f"封面 {key} 过长，请精简到 {limit} 个字符以内")
    source = (ASSETS / ("cover.html" if style == "classic" else "jacket.html")).read_text(encoding="utf8")
    return re.sub(r"\{\{([A-Z]+)\}\}", lambda m: html.escape(values[m[1]]), source)


def render(out, chrome=None, **fields):
    out = Path(out).expanduser().absolute()
    if out.suffix.lower() != ".png" or out.exists() or out.is_symlink():
        raise ValueError(f"请指定空闲的 PNG 路径 {out}")
    source = template(**fields)
    chrome = (chrome or (tc.chrome_bin() if tc else None) or shutil.which("google-chrome")
              or shutil.which("chromium") or shutil.which("chromium-browser"))
    if not chrome or not Path(chrome).is_file():
        raise ValueError("找不到 Chrome 或 Chromium，请指定 --chrome 或配置 tools.chrome")
    with tempfile.TemporaryDirectory(prefix="tome-cover-") as directory:
        temp = Path(directory)
        page, shot = temp / "cover.html", temp / "cover.png"
        page.write_text(source, encoding="utf8")
        args = [str(chrome), "--headless=new", "--hide-scrollbars", "--disable-background-networking",
                "--no-first-run", "--no-default-browser-check", f"--user-data-dir={temp / 'profile'}",
                "--force-device-scale-factor=1", "--window-size=1200,1800", "--force-color-profile=srgb",
                f"--screenshot={shot}", page.as_uri()]
        try:
            subprocess.run(args, check=True, timeout=40, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except subprocess.SubprocessError as exc:
            raise ValueError("本机浏览器未完成封面渲染") from exc
        data = shot.read_bytes()
        if data[:8] != b"\x89PNG\r\n\x1a\n" or data[16:24] != struct.pack(">II", 1200, 1800):
            raise ValueError("封面尺寸或格式不符合要求")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("xb") as f:
        f.write(data)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--title", required=True)
    ap.add_argument("--subtitle", default="")
    ap.add_argument("--author", default="")
    ap.add_argument("--kicker", default="FIELD NOTES")
    ap.add_argument("--accent", help="点缀色，如 #fc4c1b")
    ap.add_argument("--year")
    ap.add_argument("--style", choices=STYLES, default="focus")
    ap.add_argument("--out", help="空闲 PNG 路径，默认 <output.dir>/cover.png")
    ap.add_argument("--chrome", help="Chrome / Chromium 路径")
    args = vars(ap.parse_args())
    args["out"] = args["out"] or (tc.output_dir() if tc else Path.cwd()) / "cover.png"
    try:
        print("封面已生成", render(**args))
    except (OSError, ValueError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
