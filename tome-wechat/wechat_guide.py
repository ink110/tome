"""Offline thematic reading order and validated handoff to Tome Book."""
from collections import defaultdict
import json
import os
import re
from pathlib import Path
import sys
from urllib.parse import quote

import tome_common as tc
import wechat_store as store


def link(item, reports):
    path = Path(item["path"])
    url = quote(Path(os.path.relpath(path, reports)).as_posix())
    label = item["title"].replace("[", "［").replace("]", "］").replace("|", "｜")
    return f"[{label}]({url})"


def get_card(item):
    path = Path(item["path"])
    try:
        record = json.loads(store.card_path(path).read_text(encoding="utf8"))
        if record["revision"] != item["revision"] or store.file_digest(path) != item["revision"]:
            return {}, "笔记已改动，需重新核对卡片"
        data = record["data"]
        if not isinstance(data, dict) or not data.get("summary") or not data.get("topic_key"):
            raise ValueError
        return data, ""
    except FileNotFoundError:
        return {}, "待提炼或旧卡待更新"
    except (OSError, ValueError, TypeError, KeyError):
        return {}, "卡片记录无效，需重新提炼"


def ready(data):
    study = data.get("study") or {}
    practice = study.get("practice") or {}
    return (bool(data.get("evidence")) and all(data.get(k) for k in ("limit", "action", "recall"))
            and all(study.get(k) for k in ("question", "rule"))
            and all(practice.get(k) for k in ("scene", "answer", "change", "revised")))


def rank(item):
    data = item["card"]
    return (not ready(data), not data.get("evidence"), not data.get("why"),
            bool(re.search(r"转载|转发|摘编|复刻|副本", item["title"])),
            data.get("content_type") not in ("方法", "政策"), item["title"], item["path"])


def reading_order(group):
    first, *rest = sorted(group, key=rank)
    kind = first["card"]["content_type"]
    preferred = {"政策": "资讯", "资讯": "政策", "方法": "案例", "案例": "观点",
                 "观点": "案例", "工具": "方法"}[kind]

    def contrast(item):
        data = item["card"]
        return (not data["evidence"], data["content_type"] != preferred,
                data["content_type"] == kind, not data.get("limit"), rank(item))
    return [first] + sorted(rest, key=contrast)


def reading_reason(first, other):
    kinds = {first["content_type"], other["content_type"]}
    if kinds == {"政策", "资讯"}:
        return "核对当日通知的时间和地点，看看常规规则有没有例外。"
    if kinds == {"方法", "案例"}:
        return "把步骤放进这个案例，检查做法依赖的前提是否成立。"
    if "观点" in kinds:
        return "对照两篇的依据，找出什么条件会让你改变判断。"
    return "对照适用条件，核对两篇是否在回答同一个问题。"


def guide(note_dir, items):
    reports = Path(note_dir).parent / "_meta" / "reports"
    path = reports / "_reading-guide.md"
    topics, copies, gaps, originals = defaultdict(list), [], [], {}
    for item in items:
        data, reason = get_card(item) if not item.get("error") else ({}, item["error"])
        item["card"] = data
        body = item["body"]
        if item.get("error"):
            reason = item["error"]
        elif not body:
            reason = "没有可读正文"
        elif not data and "![" in body and not item.get("readable"):
            reason = "待识图"
        if reason:
            gaps.append((item, reason))
        if "> ⚠️" in body:
            gaps.append((item, "媒体未完整收集，请补齐原件"))
        if data.get("rejected"):
            gaps.append((item, "部分引文无法定位"))
        if data.get("media"):
            gaps.append((item, "图片或附件需回到原件核对"))
        if data and not data.get("evidence"):
            gaps.append((item, "缺少逐字定位的依据"))
    for item in sorted(items, key=lambda x: (not bool(x["card"]), rank(x))):
        body, data = item["body"], item["card"]
        if not body or not item.get("readable") or item.get("error"):
            continue
        # Keep punctuation, order, media and significant whitespace in comparisons.
        if body in originals:
            copies.append((item, originals[body]))
            continue
        originals[body] = item
        if data:
            topics[data["topic_key"]].append(item)
    groups = {key: reading_order(group) for key, group in topics.items()}
    lines = ["# 专题导读", "", f"共 {len(items)} 篇 · {len(groups)} 个问题 · {len(copies)} 篇正文相同", "",
             "选一个手头的问题，先看做法，再用另一篇的证据检验。推荐顺序来自已核对版本的卡片，编辑提示供判断时参考。", ""]
    for number, (topic, group) in enumerate(groups.items(), 1):
        first = group[0]["card"]
        lines += [f"## {number:02d}　{topic}", ""]
        if ready(first):
            lines += ["**先想一想**　" + first["study"]["question"], ""]
        for i, item in enumerate(group):
            data = item["card"]
            label = link(item, reports)
            if i >= 2:
                lines += [f"- 延伸读 {label}　{data.get('why') or data['summary']}"]
                continue
            if i == 0:
                lines += [f"**先读**　{label}", "", data.get("why") or data["summary"], ""]
            else:
                lines += [f"**对照读**　{label}", "", reading_reason(first, data), "", data["summary"], ""]
            if data.get("evidence"):
                hit = data["evidence"][0]
                lines += [f"> {hit['quote']}", ">", f"> {item['title']} · 正文第 {hit['line']} 行", ""]
            if data.get("limit"):
                lines += ["**留意条件**　" + data["limit"], ""]
        if len(group) == 1:
            gaps.append((group[0], "这个问题只有一篇材料，缺少其他来源的对照"))
        if first.get("recall"):
            lines += ["", "**合上文章想一想**　" + first["recall"], ""]
        if not ready(first):
            gaps.append((group[0], "学习版待补判断题、边界、练习或可核对的原话"))
    lines += ["", "## 可略读", ""]
    for item, kept in copies:
        lines.append(f"- {link(item, reports)} 与 {link(kept, reports)} 正文相同。仍保留各自出处。")
    if not copies:
        lines.append("没有发现正文相同的可读材料。相似标题和相同主题均保留。")
    lines += ["", "## 还缺什么", ""]
    lines.extend(f"- {link(item, reports)}　{why}" for item, why in gaps)
    if not gaps:
        lines.append("本次未发现版本或引用缺口。独立性、事实与时效仍需编辑核对。")
    store.atomic(path, "\n".join(lines) + "\n")
    return path, groups


def export_study(note_dir, groups, output):
    """Accept only an unused local config next to the project or in its vault."""
    project = Path(note_dir).parent.resolve()
    dest = Path(output).expanduser().absolute()
    root = dest.parent.resolve()
    allowed = {project}
    if tc.is_obsidian():
        allowed.add(tc.source_root().resolve())
    if root not in allowed or not project.is_relative_to(root) or dest.suffix != ".json":
        raise ValueError("请把新的 .json 方案放在专题根目录，使用库根缓存时放在 Obsidian 库根")
    if dest.exists() or dest.is_symlink():
        raise ValueError("学习方案已存在，请另取文件名")
    plan = {"title": project.name, "author": "Tome WeChat · 阅读编辑",
            "opening": "从一个需要做决定的场景开始。看过案例后，换一个条件，再试一次。",
            "sources": [], "chapters": []}
    for topic, group in groups.items():
        primary = group[0]["card"]
        if not ready(primary):
            print(f"[未编入] {topic} · 请先补全学习卡和原话")
            continue
        chapter = {"label": topic, "cases": [], **primary["study"],
                   **{k: primary[k] for k in ("limit", "action", "recall")}}
        for item in group:
            card = item["card"]
            if not card.get("evidence"):
                print(f"[未编入] {item['title']} · 缺原文引句")
                continue
            path = Path(item["path"])
            if path.is_symlink() or store.file_digest(path) != item["revision"]:
                raise ValueError(f"{path.name} 在整理期间有改动，请重新核对")
            if "> ⚠️" in item["body"]:
                raise ValueError(f"{path.name} 媒体未收齐，请先补齐原件")
            sid = f"s{len(plan['sources']) + 1}"
            ref = {"id": sid, "title": item["title"], "path": path.relative_to(root).as_posix()}
            if item.get("url", "").startswith(("https://", "http://")):
                ref["url"] = item["url"]
            plan["sources"].append(ref)
            hit = card["evidence"][0]
            rows = path.read_text(encoding="utf8").splitlines()
            start = rows.index("## 正文（原文）") + 1
            while start < len(rows) and not rows[start].strip():
                start += 1
            chapter["cases"].append({"source": sid, "text": card["summary"],
                                     "quote": hit["quote"], "line": start + hit["line"]})
        plan["chapters"].append(chapter)
    if not plan["chapters"]:
        raise ValueError("尚无可编书的主题，请查看导读的缺口清单")
    scripts = Path(__file__).resolve().parents[1] / "tome-book" / "scripts"
    if not (scripts / "study_book.py").is_file():
        raise ValueError("需要同套 Tome Book 才能校验学习方案，专题导读已保留")
    sys.path.insert(0, str(scripts))
    try:
        from study_book import compose, index_links
        pages, _ = compose(plan, root)
        index_links(pages)
    finally:
        sys.path.pop(0)
    with dest.open("x", encoding="utf8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"[学习版方案] {len(plan['chapters'])} 章，{len(plan['sources'])} 份来源 → {dest}")
