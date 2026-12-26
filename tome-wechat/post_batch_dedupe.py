#!/usr/bin/env python3
"""旧媒体只读预览。明确指定 --vault 项目目录 --apply 才更新已核对的链接，不移动源文件。"""
import re
import argparse
import collections
import glob
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
for _parent in _HERE.parents:
    if (_parent / "tome" / "lib" / "tome_common.py").is_file():
        sys.path.insert(0, str(_parent / "tome" / "lib"))
        break

import tome_common as tc  # noqa: E402
sys.path.insert(0, str(_HERE.parent))
import wechat_store as store

MEDIA_DIR_NAMES = {"assets", "eagle-cache"}
EAGLE_LIBRARY = tc.eagle_settings().get("library") or ""
MIN_SIZE = 1024  # 小于 1KB 的图标类文件不参与，避免误伤


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_cache_dirs(vault):
    out = []
    for dp, dn, _ in os.walk(vault):
        if os.path.basename(dp) in MEDIA_DIR_NAMES:
            out.append(dp)
            dn[:] = []
    return out


def group_duplicates(paths):
    by_size = collections.defaultdict(list)
    for p in paths:
        try:
            sz = os.path.getsize(p)
        except OSError:
            continue
        if sz >= MIN_SIZE:
            by_size[sz].append(p)
    groups = []
    for _, candidates in by_size.items():
        if len(candidates) < 2:
            continue
        by_hash = collections.defaultdict(list)
        for p in candidates:
            try:
                by_hash[(md5(p), os.path.splitext(p)[1].lower())].append(p)
            except OSError:
                continue
        groups.extend(v for v in by_hash.values() if len(v) > 1)
    return groups


def dedupe_obsidian(vault, apply=False):
    """Only change literal local embed lines resolving to a proven duplicate."""
    from urllib.parse import unquote, quote
    root = Path(vault).resolve()
    if not root.is_dir():
        raise ValueError("没有找到项目目录")
    mapping, plan, changes, total = {}, [], [], 0
    folders = find_cache_dirs(str(root))
    for folder in folders:
        media = [p for p in Path(folder).rglob("*") if p.is_file() and not p.is_symlink()
                 and p.resolve().is_relative_to(root) and p.suffix.lower() in
                 {".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp4", ".mp3", ".m4a"}]
        total += len(media)
        for group in group_duplicates(media):
            ordered = sorted(group, key=lambda f: (len(f.name), str(f)))
            for other in ordered[1:]:
                if store.file_digest(other) == store.file_digest(ordered[0]):
                    mapping[other] = ordered[0]
            plan.append([str(p.relative_to(root)) for p in ordered])
    for path in sorted(root.rglob("*.md")) if mapping else []:
        parts = path.relative_to(root).parts
        if (path.is_symlink() or not path.resolve().is_relative_to(root) or
                any(p in MEDIA_DIR_NAMES or p.startswith((".", "_")) for p in parts)):
            continue
        raw = path.read_bytes()
        try:
            lines = raw.decode("utf8").splitlines(keepends=True)
        except UnicodeError:
            continue
        # A generated media ledger must stay aligned with its exact references.
        if store.state_path(path.parent.parent, path).is_file():
            continue
        replacements = []
        fence = None
        for i, line in enumerate(lines):
            if line.lstrip().startswith(("\x60\x60\x60", "~~~")):
                marker = line.lstrip()[:3]
                fence = None if fence == marker else (fence or marker)
                continue
            if fence:
                continue
            match = re.fullmatch(r'!\[[^\]]*\]\(([^()]+)\)', line.rstrip("\r\n"))
            wiki = re.fullmatch(r'!\[\[([^]|#]+)(?:\|[^]]*)?\]\]', line.rstrip("\r\n"))
            if not (match or wiki):
                continue
            name = (match or wiki)[1]
            base = path.parent if match else root
            old = (base / (unquote(name) if match else name)).resolve()
            if old not in mapping or not old.is_file():
                continue
            new = mapping[old]
            if store.file_digest(old) != store.file_digest(new):
                raise ValueError("媒体已更改，请重新预览")
            ref = quote(Path(os.path.relpath(new, base)).as_posix()) if match else new.relative_to(root).as_posix()
            start, end = (match or wiki).span(1)
            lines[i] = line[:start] + ref + line[end:]
            replacements.append([name, ref])
        if replacements:
            changes.append({"note": str(path.relative_to(root)), "refs": replacements})
            if apply:
                store.replace_note(path, "".join(lines), store.digest(raw))
    return {"files_before": total, "groups": len(plan), "duplicates": len(mapping),
            "changed_reference_files": len(changes), "plan": plan, "changes": changes,
            "applied": apply, "moved": 0}



def eagle_duplicates(library):
    meta_files = glob.glob(os.path.join(library, "images", "*.info", "metadata.json"))
    items = []
    for mf in meta_files:
        try:
            m = json.load(open(mf))
        except (OSError, ValueError):
            continue
        if m.get("isDeleted"):
            continue
        name, ext = m.get("name", ""), m.get("ext", "")
        original = os.path.join(os.path.dirname(mf), f"{name}.{ext}")
        if not os.path.exists(original):
            continue
        try:
            sz = os.path.getsize(original)
        except OSError:
            continue
        items.append((sz, ext.lower(), original, m.get("id", ""), m.get("folders", [])))

    by_size = collections.defaultdict(list)
    for it in items:
        by_size[(it[0], it[1])].append(it)

    dup_groups, suspect_groups = [], []
    for _, cand in by_size.items():
        if len(cand) < 2:
            continue
        by_hash = collections.defaultdict(list)
        hashes = {}
        for it in cand:
            try:
                h = md5(it[2])
            except OSError:
                continue
            hashes[it[2]] = h
            by_hash[h].append(it)
        exact = [v for v in by_hash.values() if len(v) > 1]
        dup_groups.extend(exact)
        # 同名同大小但哈希不同：并发下载写坏的副本，Eagle 感知扫描可识别。
        by_name = collections.defaultdict(list)
        for it in cand:
            if it[2] in hashes:
                by_name[os.path.basename(it[2])].append(it)
        for v in by_name.values():
            if len(v) > 1 and len({hashes[it[2]] for it in v}) > 1:
                suspect_groups.append(v)

    extras = sum(len(g) - 1 for g in dup_groups)
    reclaim = sum((len(g) - 1) * g[0][0] for g in dup_groups)
    suspect_extra = sum(len(g) - 1 for g in suspect_groups)
    samples = []
    for g in sorted(dup_groups, key=len, reverse=True)[:3]:
        samples.append({"kind": "exact", "name": os.path.basename(g[0][2]),
                        "copies": len(g), "size": g[0][0],
                        "folders": sorted({f for it in g for f in it[4]})})
    for g in sorted(suspect_groups, key=len, reverse=True)[:3]:
        samples.append({"kind": "suspect", "name": os.path.basename(g[0][2]),
                        "copies": len(g), "size": g[0][0],
                        "folders": sorted({f for it in g for f in it[4]})})
    return {
        "items": len(items),
        "duplicate_groups": len(dup_groups),
        "extra_items": extras,
        "reclaim_mb": round(reclaim / 1048576, 1),
        "suspect_groups": len(suspect_groups),
        "suspect_extra_items": suspect_extra,
        "samples": samples,
    }


def open_eagle_scan():
    script = (
        'tell application "Eagle" to activate\n'
        'delay 0.5\n'
        'tell application "System Events" to tell process "Eagle"\n'
        '  click menu item "扫描重复的文件" of menu 1 of menu bar item "查找" of menu bar 1\n'
        'end tell'
    )
    try:
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=15)
        return r.returncode == 0, (r.stderr or "").strip()
    except Exception as e:  # noqa: BLE001
        return False, str(e)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="更新指定项目内核对过的引用，不移除媒体")
    ap.add_argument("--dry-run", action="store_true", help="只统计，不改文件、不移文件")
    ap.add_argument("--no-eagle", action="store_true", help="跳过 Eagle 统计")
    ap.add_argument("--no-open-eagle", action="store_true", help="不自动打开 Eagle 扫描窗口")
    ap.add_argument("--vault", required=True, help="仅检查此目录下的媒体和笔记")
    ap.add_argument("--eagle-library", default=EAGLE_LIBRARY,
                    help="Eagle 素材库路径（配置 media.eagle.library）")
    args = ap.parse_args()

    if args.apply and args.dry_run:
        ap.error("--apply 不能与 --dry-run 同用")
    result = {"obsidian": dedupe_obsidian(args.vault, apply=args.apply)}
    eagle_on = tc.eagle_enabled()
    if not args.no_eagle and eagle_on and args.eagle_library and os.path.isdir(args.eagle_library):
        result["eagle"] = eagle_duplicates(args.eagle_library)
        e = result["eagle"]
        if args.apply and not args.no_open_eagle and (
                e["duplicate_groups"] or e["suspect_groups"]):
            ok, err = open_eagle_scan()
            result["eagle"]["scan_window_opened"] = ok
            if not ok:
                result["eagle"]["open_error"] = err

    print(json.dumps(result, ensure_ascii=False, indent=1))

    o, e = result["obsidian"], result.get("eagle")
    print(f"\n媒体目录：{o['files_before']} 个文件，{o['groups']} 组重复，"
          f"涉及 {o['changed_reference_files']} 篇笔记，未移动媒体"
          + ("（已更新引用）" if args.apply else "（仅预览）"))
    if e:
        print(f"Eagle：{e['items']} 个素材，{e['duplicate_groups']} 组完全重复"
              f"（多余 {e['extra_items']} 个，约 {e['reclaim_mb']}MB），"
              f"{e['suspect_groups']} 组疑似重复（同名同大小，多余 {e['suspect_extra_items']} 个）。")
        if e["duplicate_groups"] or e["suspect_groups"]:
            print("       请用 Eagle 自带的「查找 > 扫描重复的文件 > 扫描全部 > 合并」处理。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
