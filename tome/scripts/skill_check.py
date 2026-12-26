#!/usr/bin/env python3
"""Read-only, offline skill preflight. Uses only the standard library."""
import argparse
from functools import lru_cache
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
HOME = Path.home()
TOME = "tome/lib/tome_common.py"
BOOK = "pandoc3 zip " + TOME
CONTINUOUS = (TOME + " tome-book/scripts/build_book.py tome-book/scripts/continuous.py "
              "tome-book/scripts/continuous_render.py tome-book/scripts/study_book.py "
              "tome-book/scripts/study_render.py tome-book/assets/continuous.html "
              "tome-book/assets/continuous.css tome-book/assets/continuous-web.css "
              "tome-book/assets/continuous.js tome-book/assets/study-cover.png")
VIDEO = "~/.local/bin/ffmpeg|ffmpeg ~/.local/bin/ffprobe|ffprobe ~/.local/bin/mlx_whisper|mlx_whisper mlx-model tome-clip/scripts/video_note.py"
# A capability has conjunctive requirements. An absent optional capability
# never turns an independent one off. Relative paths start at the skills root.
PROFILES = {
    "tome": {"流程分派": TOME, "已有配置": "~/.config/tome/config.json"},
    "tome-bili": {"单视频": TOME+" tome-bili/bilibili_to_md.py tome-bili/bilibili_fetch.py",
                  "合集": TOME+" tome-bili/crawl_collection.py",
                  "无字幕转写": "ffmpeg py:faster_whisper py:opencc tome-bili/asr_episode.py"},
    "tome-wechat": {"文章与专辑": TOME+" tome-wechat/wechat_store.py tome-wechat/wechat_article.py",
                    "提炼": TOME+" tome-wechat/wechat_store.py tome-wechat/wechat_guide.py tome-wechat/wechat_cards.py tome-wechat/wechat_distill.py"},
    "tome-portrait": {"画像": TOME+" tome-portrait/scripts/new_project.py",
                      "核验": "tome-portrait/scripts/check.py",
                      "成书": CONTINUOUS+" tome-portrait/scripts/make_book.py"},
    "tome-spread": {"传播排序": TOME+" tome-spread/scripts/rank.py"},
    "tome-clip": {
        "识别来源": TOME+" tome-clip/scripts/clip.py",
        "公众号": TOME+" tome-wechat/wechat_store.py tome-wechat/wechat_article.py",
        "小红书图文": "tome-clip/scripts/xhs_note.py", "视觉识别": "ollama",
        "本地视频": VIDEO, "在线视频": VIDEO+" yt-dlp",
        "视频号元数据": "node puppeteer tome-clip/scripts/sph_meta.js tome-clip/scripts/sph_fetch.py",
        "Eagle导入": "eagle tome-clip/scripts/eagle_upload.py"},
    "tome-book": {"默认连读与完整原文": CONTINUOUS,
                  "学习版": "tome-book/scripts/study_book.py tome-book/scripts/study_render.py "
                              "tome-book/assets/study.css tome-book/assets/reader.html tome-book/assets/study-cover.png",
                  "仅合并 Markdown": TOME+" tome-book/scripts/build_book.py",
                  "经典成书": BOOK+" tome-book/scripts/build_book.py tome-book/scripts/epub_compat.py",
                  "保留原文成书": "pandoc3 tome-book/scripts/build_preserve.py tome-book/scripts/epub_compat.py",
                  "保留版文字封面": "py:PIL",
                  "图形封面": "chrome tome-book/scripts/make_cover.py tome-book/assets/jacket.html",
                  "EPUB验收": "java-runtime epubcheck tome-book/scripts/epub_reader_check.py"},
}
MANUAL = {
    "tome": "按阶段再查子技能。缺配置先确认输出位置，勿自动初始化。",
    "tome-clip": "另验来源权限、Ollama 服务及 qwen3-vl:32b-instruct、Eagle 运行状态。本地讲座也可使用 lecture-notes。",
    "tome-bili": "按当前 Python 和默认路径检查。另查专用解释器、字幕与会话权限。无字幕且无法转写时只提取元信息。",
    "tome-wechat": "另验文章可见性与提炼引擎。禁止自行切换到云端。",
    "tome-portrait": "缺成书工具可先交画像。导出时再查 tome-book。",
    "tome-spread": "核对数据来源和字段。缺互动数需标明代理指标。",
    "tome-book": "缺验收工具只能标为待验。缺封面工具可用现成封面。",
}
LABEL = {"~/.local/bin/ffmpeg|ffmpeg":"ffmpeg", "~/.local/bin/ffprobe|ffprobe":"ffprobe",
         "~/.local/bin/mlx_whisper|mlx_whisper":"mlx_whisper",
         "java-runtime":"Java 运行时",
         "epubcheck":"EPUBCheck jar 及 lib", "pandoc3":"Pandoc ≥3",
         "chrome":"Google Chrome", "yt-dlp":"~/.whisper-venv 中的 yt_dlp",
         "mlx-model":"本地 whisper-large-v3-turbo 模型", "puppeteer":"puppeteer-core"}

def executable(path):
    return path.is_file() and os.access(path, os.X_OK)

def module(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError, AttributeError):
        return False

def version(command, minimum):
    if not command:
        return False
    try:
        result = subprocess.run([command, "--version"], capture_output=True, text=True, timeout=12)
        m = re.search(r"\d+", result.stdout.split("\n")[0])
        return bool(result.returncode == 0 and m and int(m.group()) >= minimum)
    except (OSError, subprocess.TimeoutExpired):
        return False

def cached_jar():
    paths = [Path(os.environ.get("EPUBCHECK") or "~/.cache/epubcheck/epubcheck.jar").expanduser()]
    paths += sorted((HOME/".cache/epubcheck").glob("*/epubcheck.jar"), reverse=True)
    return next((p for p in paths if p.is_file() and (p.parent/"lib").is_dir()), None)

@lru_cache(maxsize=None)
def present(key):
    if "|" in key:
        return any(present(k) for k in key.split("|"))
    if key.startswith("py:"):
        return module(key[3:])
    if key.startswith("~/"):
        p = Path(key).expanduser()
        return executable(p) if "/bin/" in key or key.endswith(".sh") else p.is_file()
    if "/" in key:
        return (ROOT/key).exists() and os.access(ROOT/key, os.R_OK)
    if key == "chrome":
        return bool(shutil.which("google-chrome") or shutil.which("chromium") or executable(Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")))
    if key == "mlx-model":
        return any((HOME/f/"whisper-large-v3-turbo").is_dir() for f in (".models","models"))
    if key == "pandoc3":
        return version(shutil.which("pandoc") or "/opt/homebrew/bin/pandoc",3)
    if key == "epubcheck":
        return cached_jar() is not None
    if key == "java-runtime":
        if os.environ.get("JAVA_HOME") and executable(Path(os.environ["JAVA_HOME"])/"bin/java"):
            return True
        return any(executable(Path(p)) for p in ("/opt/homebrew/opt/openjdk@21/bin/java",
            "/opt/homebrew/opt/openjdk/bin/java")) or (sys.platform != "darwin" and bool(shutil.which("java"))) or (
            sys.platform == "darwin" and any(Path("/Library/Java/JavaVirtualMachines").glob("*/Contents/Home/bin/java")))
    if key == "yt-dlp":
        venv = HOME/".whisper-venv"
        return executable(venv/"bin/python3") and any((venv/"lib").glob("python*/site-packages/yt_dlp/__init__.py"))
    if key == "puppeteer":
        return any((p/"node_modules/puppeteer-core/package.json").is_file()
                   for p in [(ROOT/"tome-clip/scripts").resolve(), ROOT/"tome-clip",ROOT])
    if key == "eagle":
        return Path("/Applications/Eagle.app").exists()
    if key == "ollama":
        return bool(shutil.which(key)) or Path("/Applications",key.title()+".app").exists()
    return bool(shutil.which(key))

def check(name, task=None):
    features = PROFILES[name]
    if task and task not in features:
        raise ValueError("可选分支 " + "、".join(features))
    ready, missing = [], {}
    for title, specs in features.items():
        if task and title != task:
            continue
        needs = [LABEL.get(k,k) for k in [name+"/SKILL.md"] + specs.split() if not present(k)]
        if needs:
            missing[title] = needs
        else:
            ready.append(title)
    note = MANUAL[name]
    if name == "tome-book" and cached_jar():
        note += " 验收时设置 EPUBCHECK=" + str(cached_jar())
    return {"skill":name, "status":"blocked" if not ready else "partial" if missing else "ready",
            "ready":ready,"missing":missing,"verify":note}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name",nargs="?",choices=sorted(PROFILES))
    parser.add_argument("--all",action="store_true")
    parser.add_argument("--task",help="只检查给定分支")
    parser.add_argument("--json",action="store_true")
    args = parser.parse_args()
    if bool(args.name) == args.all or (args.task and args.all):
        parser.error("指定一个技能名或 --all。--task 只能配合单个技能。")
    try:
        rows = [check(n,args.task) for n in (sorted(PROFILES) if args.all else [args.name])]
    except ValueError as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(rows if args.all else rows[0],ensure_ascii=False,indent=2))
    else:
        for row in rows:
            print(row["skill"],"· 本机条件已具备", "、".join(row["ready"]) or "无")
            for task,needs in row["missing"].items():
                print("  暂停",task,"· 缺少","、".join(needs))
            print("  提醒",row["verify"])
    return int(any(r["status"] == "blocked" for r in rows))

if __name__ == "__main__":
    sys.exit(main())
