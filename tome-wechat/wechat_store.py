"""Local storage primitives shared by the WeChat import and editing commands."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from urllib.parse import quote
import uuid

import tome_common as tc


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(text.encode("utf8"))
            f.close()
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def replace_note(path, text, expected):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("不是可更新的本地笔记")
    before = path.read_bytes()
    if digest(before) != expected:
        raise ValueError("原稿已修改，请重新生成任务")
    if before == text.encode("utf8"):
        return None
    folder = tc.backup_dir() / "wechat" / uuid.uuid4().hex
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "before.md").write_bytes(before)
    receipt = {"path": str(path.resolve()), "before": expected, "after": digest(text.encode("utf8"))}
    atomic(folder / "change.json", json.dumps(receipt, ensure_ascii=False))
    if file_digest(path) != expected:
        raise ValueError("备份期间原稿已变动，请重试")
    atomic(path, text)
    print(f"[备份] {folder}")
    return folder


def restore(folder, notes):
    folder = Path(folder).resolve()
    if folder.parent != (tc.backup_dir() / "wechat").resolve():
        raise ValueError("只能恢复当前备份目录中的笔记")
    receipt = json.loads((folder / "change.json").read_text(encoding="utf8"))
    file = Path(receipt["path"])
    if file.resolve().parent != Path(notes).resolve() or file.suffix != ".md":
        raise ValueError("备份不属于指定笔记目录")
    data = (folder / "before.md").read_bytes()
    if digest(data) != receipt["before"]:
        raise ValueError("备份内容已变更")
    replace_note(file, data.decode("utf8"), receipt["after"])


def save_media(root, item, download, reuse=True):
    """Download privately, then publish immutable, content-named media."""
    root.mkdir(exist_ok=True, parents=True)
    ext = item["ext"].lower()
    if not re.fullmatch(r"[a-z0-9]{1,10}", ext):
        raise ValueError("媒体格式无效")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        part = Path(tmp) / ("asset." + ext)
        download(item["url"], str(part))
        if not part.stat().st_size:
            raise ValueError("媒体为空")
        with part.open("rb") as f:
            if f.read(256).strip().lower().startswith((b"<!doctype html", b"<html")):
                raise ValueError("下载内容是 HTML 页面")
        key = file_digest(part)
        name = "wx-" + (key if reuse else uuid.uuid4().hex) + "." + ext
        dest = root / name
        if dest.exists():
            if dest.is_symlink() or file_digest(dest) != key:
                raise ValueError("缓存内容不匹配，保留现有文件")
        else:
            with dest.open("xb") as out, part.open("rb") as src:
                shutil.copyfileobj(src, out)
    item.update(file=name, checksum=key)
    return dest


def media_ref(project, file):
    if tc.is_obsidian():
        return tc.media_link_prefix(project) + "/" + file.name
    relative = Path(os.path.relpath(file, project / "00-收集")).as_posix()
    return quote(relative, safe="/-._~")


def state_path(project, note):
    return project / "_meta" / "wechat" / (digest(Path(note).name.encode("utf8")) + ".json")


def remember(project, note, url, items):
    info = {"source": url, "note": Path(note).name, "media": items}
    atomic(state_path(project, note), json.dumps(info, ensure_ascii=False, indent=2))


def media_job(item, project, download, upload, reuse=True):
    root = tc.media_dir(project)
    item.pop("error", None)
    item.pop("sync_error", None)
    item["downloaded"] = False
    try:
        if item["kind"] == "iframe":
            return
        if not item["url"].startswith(("http://", "https://")):
            raise ValueError("媒体地址未解析，请重新获取来源")
        filename = item.get("file")
        if filename and Path(filename).name != filename:
            raise ValueError("缓存记录无效")
        file = root / filename if filename else None
        if not file or not file.is_file() or file.is_symlink() or file_digest(file) != item.get("checksum"):
            file = save_media(root, item, download, reuse)
        item["downloaded"] = True
        item["ref"] = media_ref(project, file)
        if upload and not item.get("item_id"):
            try:
                item["item_id"] = upload(file)
            except Exception as exc:
                item["sync_error"] = str(exc)
    except Exception as exc:
        item["error"] = str(exc)


def media_stats(items):
    real = [it for it in items if it["kind"] != "iframe"]
    ok = sum(bool(i.get("downloaded")) for i in real)
    return {"media_total": len(real), "media_ok": ok, "media_failed": len(real) - ok,
            "iframe_count": len(items) - len(real),
            "eagle_ok": sum(bool(i.get("item_id")) for i in real),
            "eagle_failed": sum(bool(i.get("sync_error")) for i in real)}


def card_path(note):
    note = Path(note).resolve()
    return note.parent.parent / "_meta" / "wechat" / "cards" / (digest(str(note.relative_to(note.parent.parent)).encode("utf8")) + ".json")
