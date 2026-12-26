#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
wechat_distill.py — 给微信公众号笔记生成「阅读卡片」

按内容类型组织阅读提示，核验引文，保留正文。

用法：
  python3 wechat_distill.py --topic <专题名>
  python3 wechat_distill.py --topic <专题名> --limit 1 --no-dedup   # 冒烟
  python3 wechat_distill.py --topic <专题名> --force                # 全部重做
  python3 wechat_distill.py --topic <专题名> --dedup-only           # 只重新去重
  python3 wechat_distill.py --topic <专题名> --plan                 # claude 档位：导出任务
  python3 wechat_distill.py --topic <专题名> --apply _distill-plan.json  # 回写结果

模型档位见 ~/.config/tome/config.json（claude / openai / ollama）。
退出码：0 全成功 / 1 没有笔记 / 2 模型不可用 / 3 部分失败 / 4 全失败 / 5 需要 Claude 处理 / 130 Ctrl-C
"""
import sys, os, re, json, time, glob, argparse, difflib
from datetime import datetime
from pathlib import Path

_HERE = Path(__file__).resolve()
for _parent in _HERE.parents:
    if (_parent / "tome" / "lib" / "tome_common.py").is_file():
        sys.path.insert(0, str(_parent / "tome" / "lib"))
        break

import tome_common as tc  # noqa: E402
sys.path.insert(0, str(_HERE.parent))
import wechat_store as store
import wechat_cards as cards
import wechat_guide as guide
import uuid

AI_START = "<!-- wechat-ai:start -->"
AI_END = "<!-- wechat-ai:end -->"
REPORT_START = "<!-- wechat-ai-report:start -->"
REPORT_END = "<!-- wechat-ai-report:end -->"

CONTENT_TYPES = set(cards.LAYOUT)
SYSTEM_PROMPT = cards.PROMPT


def q(s):
    return json.dumps(str(s), ensure_ascii=False)


def one_line(s, limit=0):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    s = s.replace("**", "").replace("【】", "")
    return s[:limit].strip() if limit else s


def unquote(v):
    v = (v or "").strip()
    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
        try:
            return json.loads(v)
        except Exception:
            return v[1:-1].replace('\\"', '"')
    if len(v) >= 2 and v[0] == "'" and v[-1] == "'":
        return v[1:-1].replace("''", "'")
    return v


def fm_scalar(fm, key):
    m = re.search(r"^%s:\s*(.*)$" % re.escape(key), fm, re.M)
    return unquote(m.group(1)) if m else ""


def fm_author(fm):
    m = re.search(r"^author:\s*\n((?:[ \t]+-.*\n?)+)", fm, re.M)
    if m:
        names = re.findall(r"\[\[(.*?)\]\]", m.group(1))
        if names:
            return "、".join(names)
        vals = re.findall(r"^\s*-\s*(.+)$", m.group(1), re.M)
        if vals:
            return "、".join(unquote(x) for x in vals)
    return fm_scalar(fm, "author")


def fm_ai_tags(fm):
    m = re.search(r"^ai_tags:\s*\n((?:[ \t]+-.*\n?)+)", fm, re.M)
    if not m:
        return []
    return [unquote(x) for x in re.findall(r"^\s*-\s*(.+)$", m.group(1), re.M)]


def split_note(text):
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?", text, re.S)
    if not m:
        return "", text
    return m.group(1), text[m.end():]


def split_existing(after):
    """把「已有 AI 区块 + 出处块 + 正文」拆开；兼容首次运行与 --force。"""
    after = after.strip("\n")
    if after.startswith(AI_START):
        _, end, after = after.partition(AI_END)
        if not end:
            raise ValueError("原卡片缺少结束标记，请先核对原稿")
        after = after.strip("\n")
    marker = re.search(r"(?m)^## 正文（原文）[ \t]*$", after)
    if marker:
        head = after[:marker.start()].strip("\n")
        if head.startswith("---\n"):
            head = head[4:].lstrip("\n")
        return head, after[marker.end():].lstrip("\n")
    lines = after.splitlines()
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    j = i
    while j < len(lines) and lines[j].startswith(">"):
        j += 1
    if j > i:
        return "\n".join(lines[i:j]).strip(), "\n".join(lines[j:]).lstrip("\n")
    return "", after


def clean_for_model(body, limit=None):
    text = re.sub(r"!\[\[.*?\]\]", "〔媒体待核〕", body)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "〔媒体待核〕", text)
    text = re.sub(r"\[Eagle\]\(eagle://[^)]*\)", "", text)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"^>\s*⚠️.*$", "", text, flags=re.M)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if limit is not None and len(text) > limit:
        marker = "\n\n……（中略）……\n\n"
        if limit <= len(marker) + 1:
            return text[:max(0, limit)]
        tail = (limit - len(marker)) // 2
        text = text[:limit - len(marker) - tail] + marker + text[-tail:]
    return text


# ---------------------------------------------------------------- 模型
def ollama_models():
    """返回当前档位可用的模型名列表（claude 档位返回占位说明）。"""
    return tc.list_models()


def call_ollama(model, system, user, timeout=900, temperature=0.2, num_predict=1800):
    return tc.chat(system, user, model=model, timeout=timeout,
                   temperature=temperature, json_mode=True, stream=True,
                   num_ctx=32768, num_predict=num_predict)


def parse_json(raw):
    raw = (raw or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    try:
        return json.loads(raw)
    except Exception:
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:
                pass
    raise ValueError("模型输出不是合法 JSON")


# ---------------------------------------------------------------- 结构化
def build_user(meta, body):
    return (f"标题：{meta['title']}\n作者：{meta['author'] or '未知'}\n"
            f"发布时间：{meta['published'] or '未知'}\n专辑：{meta['album'] or '无'}\n"
            f"正文：\n{body}\n")


def normalize_data(data, meta):
    if not isinstance(data, dict):
        data = {}
    out = {}
    out["summary"] = one_line(data.get("summary"), 200) or meta.get("description") or meta["title"]
    out["key_points"] = [one_line(x, 120) for x in (data.get("key_points") or [])
                         if one_line(x)][:5]
    cases = []
    for c in (data.get("cases") or [])[:5]:
        if not isinstance(c, dict):
            continue
        item = {
            "name": one_line(c.get("name"), 40),
            "story": one_line(c.get("story"), 160),
            "point": one_line(c.get("point"), 100),
            "reuse": one_line(c.get("reuse"), 100),
        }
        if item["name"] or item["story"]:
            cases.append(item)
    out["cases"] = cases

    learning = data.get("learning")
    out["learning"] = {"controversy": one_line(learning.get("controversy"), 120)} if isinstance(learning, dict) else {}

    tags, seen = [], set()
    for t in (data.get("tags") or []):
        t = re.sub(r"^#+", "", one_line(t)).strip()
        t = re.sub(r"[，,。；;、|]+$", "", t)
        if 1 < len(t) <= 12 and t not in seen:
            seen.add(t)
            tags.append(t)
    out["tags"] = tags[:10]

    tk = one_line(data.get("topic_key"), 30) or "".join(out["tags"][:2]) or meta["title"][:15]
    out["topic_key"] = tk
    ct = one_line(data.get("content_type"), 10)
    out["content_type"] = ct if ct in CONTENT_TYPES else "观点"
    return out


def render_block(meta, data):
    return "\n".join((AI_START, cards.render(meta, data), "", AI_END))


def update_fm(fm, data, model):
    fm = fm.rstrip() + "\n"
    fm = re.sub(r"^ai_(?:distilled|model|summary|topic_key|content_type):.*\n", "", fm, flags=re.M)
    fm = re.sub(r"^ai_tags:\n(?:[ \t]+-.*\n)*", "", fm, flags=re.M)
    add = [
        "ai_distilled: true",
        f"ai_model: {q(model)}",
        f"ai_summary: {q(data['summary'])}",
        f"ai_topic_key: {q(data['topic_key'])}",
        f"ai_content_type: {q(data['content_type'])}",
        "ai_tags:",
    ] + [f"  - {q(t)}" for t in data["tags"]]
    return fm.rstrip() + "\n" + "\n".join(add)


def compose(fm, block, head, body):
    parts = ["---", fm.strip(), "---", "", block]
    if head.strip():
        parts += ["", "---", "", head.strip()]
    parts += ["", "## 正文（原文）", "", body.strip("\n"), ""]
    return "\n".join(parts)


def is_distilled(path):
    try:
        with open(path, encoding="utf-8") as f:
            head = f.read(6000)
    except Exception:
        return False
    return bool(re.search(r"^ai_distilled:\s*true\s*$", split_note(head)[0], re.M))


def note_meta(path, text=None):
    if text is None:
        text = Path(path).read_text(encoding="utf-8")
    fm, after = split_note(text)
    meta = {
        "path": path,
        "stem": os.path.basename(path)[:-3],
        "title": fm_scalar(fm, "title") or os.path.basename(path)[:-3],
        "author": fm_author(fm),
        "published": fm_scalar(fm, "published"),
        "album": fm_scalar(fm, "album"),
        "description": fm_scalar(fm, "description"),
        "summary": fm_scalar(fm, "ai_summary"),
        "topic_key": fm_scalar(fm, "ai_topic_key"),
        "content_type": fm_scalar(fm, "ai_content_type"),
        "tags": fm_ai_tags(fm),
    }
    head, body = split_existing(after)
    meta["body"] = body
    return fm, after, meta


def prepare(path):
    """读取并清洗一篇笔记，返回可交给模型或 Claude 的任务包。"""
    if Path(path).is_symlink():
        raise ValueError("不写入符号链接")
    snapshot = Path(path).read_bytes()
    text = snapshot.decode("utf8").replace("\r\n", "\n")
    fm, after = split_note(text)
    if not fm:
        raise ValueError("没有 frontmatter，跳过")
    meta = note_meta(path, text)[2]
    head, body = split_existing(after)
    clean = clean_for_model(body)
    readable = re.sub(r"^(?:配图说明|图注)｜.*$", "", clean, flags=re.M).replace("〔媒体待核〕", "")
    if not re.search(r"\w", readable):
        raise ValueError("待识图，未提炼图中信息" if "![" in body or "图注｜" in body else "没有可读正文")
    return {
        "path": path, "fm": fm, "after": after, "meta": meta, "revision": store.digest(snapshot),
        "head": head, "body": body, "clean": clean, "sections": cards.sections(clean),
    }


def commit(task, data, model_label):
    """把模型返回的结构化数据写回笔记。"""
    if (not isinstance(data, dict) or not isinstance(data.get("summary"), str)
            or not data["summary"].strip() or not isinstance(data.get("key_points"), list)
            or not any(isinstance(p, str) and p.strip() for p in data["key_points"])):
        raise ValueError("缺少有效摘要或观点，保留原稿，待重新提炼")
    if any(token in json.dumps(data, ensure_ascii=False) for token in ("<!-- wechat-ai:", "## 正文（原文）")) or not all(
            isinstance(x, str) for x in data["key_points"]):
        raise ValueError("卡片含保留标记或观点格式不正确")
    extra = cards.extras(data, task["body"], task["clean"], len(task["sections"]), one_line)
    data = normalize_data(data, task["meta"])
    data.update(extra)
    block = render_block(task["meta"], data)
    new_text = compose(update_fm(task["fm"], data, model_label),
                       block, task["head"], task["body"])
    store.replace_note(task["path"], new_text, task["revision"])
    record = {"revision": store.digest(new_text.encode("utf8")), "data": data}
    store.atomic(store.card_path(task["path"]), json.dumps(record, ensure_ascii=False, indent=2))
    return data


def read_section(model, meta, text):
    user = build_user(meta, text)
    for attempt in range(2):
        raw = call_ollama(model, SYSTEM_PROMPT, user, temperature=0.0 if attempt else 0.2)
        try:
            data = parse_json(raw)
            if (isinstance(data.get("summary"), str) and data["summary"].strip()
                    and isinstance(data.get("key_points"), list)
                    and any(isinstance(p, str) and p.strip() for p in data["key_points"])):
                return data
        except (ValueError, AttributeError):
            pass
    raise ValueError("分节提炼未完成，请重试")


def distill_one(path, model):
    task = prepare(path)
    meta, sections = task["meta"], task["sections"]
    parts = [read_section(model, meta, part) for part in sections]
    # Summarise a bounded set of extracts at a time, including the middle.
    while len(parts) > 1:
        merged = []
        for start in range(0, len(parts), 5):
            group = parts[start:start + 5]
            if len(group) == 1:
                merged.append(group[0])
                continue
            notes = []
            for part in group:
                notes.append(json.dumps({"摘要": one_line(part["summary"], 240),
                    "要点": [one_line(x, 150) for x in part["key_points"][:4]],
                    "边界": one_line(part.get("limit"), 180),
                    "原话": [q for q in (part.get("quotes") or [])[:2]
                             if isinstance(q, str) and len(q) <= 200 and q in task["body"]]},
                    ensure_ascii=False))
            merged.append(read_section(model, meta, "综合以下分节笔记。只有原话字段可供引用。\n" + "\n".join(notes)))
        parts = merged
    data = parts[0]
    data["covered_sections"] = list(range(1, len(sections) + 1))
    return commit(task, data, model or "claude")


# ---------------------------------------------------------------- claude 档位：任务导出 / 回写
def plan_tasks(note_dir, paths, force=False):
    tasks, skipped = [], []
    for path in paths:
        if not force and is_distilled(path):
            skipped.append((path, "已提炼"))
            continue
        try:
            task = prepare(path)
        except Exception as exc:  # noqa: BLE001
            skipped.append((path, str(exc)))
            continue
        tasks.append({
            "path": str(Path(task["path"]).resolve()), "revision": task["revision"],
            "title": task["meta"].get("title", ""),
            "author": task["meta"].get("author", ""),
            "url": fm_scalar(task["fm"], "source"),
            "published": task["meta"]["published"],
            "section_count": len(task["sections"]),
            **({"body": task["clean"]} if len(task["sections"]) == 1 else
               {"sections": [{"id": i, "text": v} for i, v in enumerate(task["sections"], 1)]}),
        })
    return tasks, skipped


USER_TEMPLATE_HINT = (
    "按 SYSTEM_PROMPT 的 JSON 结构输出，字段名固定。"
    "只输出一个 JSON 对象，不要 Markdown 代码块。"
)


def write_plan(note_dir, tasks, out_path):
    batch = uuid.uuid4().hex
    payload = {
        "schema": "tome-distill-plan/v2", "batch": batch,
        "note_dir": os.path.abspath(note_dir),
        "prompt_system": SYSTEM_PROMPT,
        "prompt_user_template": USER_TEMPLATE_HINT,
        "tasks": tasks,
        "results_schema": {
            "path": "<与 tasks[].path 相同>",
            "data": "与 prompt_system 输出结构一致的对象",
        },
    }
    if Path(out_path).exists():
        out_path = str(Path(note_dir) / f"_distill-plan-{batch[:10]}.json")
    ledger = Path(note_dir).parent / "_meta" / "wechat" / "plans" / (batch + ".json")
    store.atomic(ledger, json.dumps({item["path"]: item["revision"] for item in tasks}))
    with open(out_path, "x", encoding="utf8") as out:
        json.dump(payload, out, ensure_ascii=False, indent=2)
    return out_path


def apply_results(results_path, model_label, note_dir):
    root = Path(note_dir).resolve()
    results_path = Path(results_path).expanduser()
    if results_path.parent == Path(".") and (root / results_path).is_file():
        results_path = root / results_path
    payload = json.loads(results_path.read_text(encoding="utf8"))
    if not isinstance(payload, dict) or not re.fullmatch("[a-f0-9]{32}", str(payload.get("batch", ""))):
        raise ValueError("请在本次 --plan 生成的 v2 任务内填写 results，旧计划需重新核对")
    ledger = root.parent / "_meta" / "wechat" / "plans" / (payload["batch"] + ".json")
    allowed = json.loads(ledger.read_text(encoding="utf8"))
    results = payload.get("results")
    if not isinstance(results, list) or not results:
        raise ValueError("没有可回写的 results")
    seen = set()
    for item in results:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            raise ValueError("每条结果需要原任务 path")
        file = Path(item["path"])
        if (file.is_symlink() or file.resolve().parent != root or file.suffix != ".md"
                or str(file.resolve()) not in allowed or str(file.resolve()) in seen):
            raise ValueError("路径不属于本批任务或重复，请核对原始清单")
        seen.add(str(file.resolve()))
    stats = {"ok": 0, "failed": 0}
    failures = []
    for item in results:
        path = item.get("path")
        data = item.get("data")
        if not path or not isinstance(data, dict):
            stats["failed"] += 1
            failures.append((str(path), "缺少 path 或 data"))
            continue
        try:
            task = prepare(path)
            if task["revision"] != allowed[str(Path(path).resolve())]:
                raise ValueError("原稿版本已变化，旧结果未写入")
            commit(task, data, model_label)
            stats["ok"] += 1
        except Exception as exc:  # noqa: BLE001
            stats["failed"] += 1
            failures.append((path, str(exc)))
    return stats, failures


# ---------------------------------------------------------------- 去重
def shingles(text, n=3, limit=6000):
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[\s\W_]+", "", text)[:limit]
    return {text[i:i + n] for i in range(max(0, len(text) - n + 1))}


def norm_title(t):
    return re.sub(r"[\s\W_]+", "", t or "").lower()


def load_for_dedup(note_dir):
    items = []
    for p in sorted(Path(note_dir).glob("*.md")):
        if p.name.startswith(("_", ".")):
            continue
        try:
            if p.is_symlink() or not p.is_file():
                raise ValueError("跳过非本地文件")
            raw = p.read_bytes()
            fm, _, meta = note_meta(str(p), raw.decode("utf8").replace("\r\n", "\n"))
            body = meta["body"]
            readable = re.sub(r"^(?:配图说明|图注)｜.*$", "", clean_for_model(body), flags=re.M)
            items.append({**meta, "revision": store.digest(raw), "url": fm_scalar(fm, "source"),
                          "readable": bool(re.search(r"\w", readable.replace("〔媒体待核〕", ""))),
                          "shingles": shingles(body)})
        except (OSError, ValueError) as exc:
            items.append(dict(path=str(p), title=p.stem, body="", topic_key="", revision="",
                              readable=False, shingles=set(), error=f"未读取 · {exc}"))
    return items


def candidate_pairs(items, threshold=0.35):
    pairs = []
    for i in range(len(items)):
        a = items[i]
        for j in range(i + 1, len(items)):
            b = items[j]
            ts = difflib.SequenceMatcher(None, norm_title(a["title"]), norm_title(b["title"])).ratio()
            sa, sb = a["shingles"], b["shingles"]
            cs = len(sa & sb) / max(1, len(sa | sb))
            same_key = bool(a["topic_key"] and a["topic_key"] == b["topic_key"])
            if ts >= 0.72 or cs >= threshold or (same_key and cs >= 0.18) or (a["body"] and a["body"] == b["body"]):
                pairs.append((max(ts, cs), ts, cs, i, j, same_key))
    pairs.sort(reverse=True)
    return pairs


def judge_pair(model, a, b):
    user = f"""文章A
标题：{a['title']}
摘要：{a['summary'] or '（无）'}
正文节选：{clean_for_model(a['body'], 3500)}

文章B
标题：{b['title']}
摘要：{b['summary'] or '（无）'}
正文节选：{clean_for_model(b['body'], 3500)}

判断两篇的关系，只输出 JSON：
{{"relation": "duplicate|series|related|different", "confidence": 0.0-1.0, "reason": "30字内理由"}}

判定标准（严格）：
- duplicate：核心内容基本相同（具体方法、数据、结论、案例高度重合），读一篇就不需要再读另一篇。
- series：同一系列/同一栏目的不同期、不同月份、不同版本（如月度热搜词、系列教程第1篇 vs 第3篇），主题延续但内容不同。
- related：主题相同，但方法、案例、数据或结论明显不同。
- different：主题或内容不同。
- 标题相似、开头套话相似都不算 duplicate；必须看正文核心信息。
- 同一作者也可能重复发文；判断只看正文核心内容是否重合，不看作者是否相同。"""
    raw = call_ollama(model,
                      "你是内容去重判断器。严格区分「内容重复」与「同主题系列」。只输出 JSON。",
                      user, timeout=300, temperature=0.0, num_predict=400)
    d = parse_json(raw)
    rel = one_line(d.get("relation")).lower()
    if rel not in ("duplicate", "series", "related", "different"):
        rel = "duplicate" if d.get("duplicate") else "related"
    return {
        "relation": rel,
        "duplicate": rel == "duplicate",
        "confidence": float(d.get("confidence") or 0),
        "reason": one_line(d.get("reason"), 80),
    }


def write_dedup(note_dir, items, pairs, model, cap=40):
    """Check exact matches across all candidates. Budget only semantic calls."""
    reports = Path(note_dir).parent / "_meta" / "reports"
    path = reports / "_dedup.md"
    exact, suggested, remaining, judged, failed = [], [], [], [], []
    attempts = 0
    for score, ts, cs, i, j, same in pairs:
        a, b = items[i], items[j]
        entry = f"- {guide.link(a, reports)} 与 {guide.link(b, reports)}"
        if a["body"] == b["body"] and a["readable"] and b["readable"]:
            exact.append(entry)
        elif not model or attempts >= cap or not (a["readable"] and b["readable"]):
            remaining.append(entry + f"　标题 {ts:.2f} · 正文节选 {cs:.2f}")
        else:
            attempts += 1
            try:
                result = judge_pair(model, a, b)
            except Exception as exc:
                failed.append(entry + f"　{one_line(exc, 120)}")
                continue
            rel = result["relation"]
            label = {"duplicate": "疑似重复", "series": "同系列", "related": "主题相关",
                     "different": "内容不同"}[rel]
            target = suggested if rel == "duplicate" and result["confidence"] >= 0.7 else judged
            target.append(entry + f"　{label} · {result['reason']}")
    pending = len(remaining) + len(failed)
    lines = ["# 去重核对", "", f"{len(items)} 篇 · 候选 {len(pairs)} 对 · 正文相同 {len(exact)} 对 · "
             f"模型已判断 {attempts-len(failed)} 对 · 待核 {pending} 对", "",
             (f"本次模型最多核对 {cap} 对。按节选判断的结果仅作线索。" if model else
              "本次只在本地核对正文和相似度，未做模型语义判断。"),
             "正文相同才列入导读的可略读区。候选之外仍可能存在同义改写。原文件均保留。", ""]
    for title, group in (("正文相同", exact), ("模型建议复核", suggested), ("其他判断", judged),
                         ("判断失败", failed), ("尚待核对", remaining)):
        if group:
            lines += [f"## {title}", ""] + group + [""]
    store.atomic(path, "\n".join(lines) + "\n")
    print(f"[去重] {lines[2]} → {path}")
    return path


def offline_guide(note_dir, dedup=False, output=None):
    items = load_for_dedup(note_dir)
    path, groups = guide.guide(note_dir, items)
    print(f"[专题导读] {len(groups)} 个问题 → {path}")
    if dedup:
        write_dedup(note_dir, items, candidate_pairs(items), None)
    update_index(Path(note_dir).parent, note_dir)
    if output:
        guide.export_study(note_dir, groups, output)


REPORTS = (("_reading-guide", "专题导读"), ("_ai-report", "卡片统计"), ("_dedup", "去重核对"))


def links(project, index=False, exclude=None):
    base = "_meta/reports/" if index else ""
    return [f"- [{label}]({base}{stem}.md)" for stem, label in REPORTS
            if stem != exclude and (Path(project) / "_meta" / "reports" / (stem + ".md")).is_file()]


# ---------------------------------------------------------------- 报告 / 索引
def write_report(note_dir, model, stats):
    items = []
    for p in sorted(glob.glob(os.path.join(note_dir, "*.md"))):
        if Path(p).is_symlink() or os.path.basename(p).startswith("_"):
            continue
        try:
            _, _, meta = note_meta(p)
        except Exception:
            continue
        items.append(meta)
    from collections import Counter
    types = Counter(m["content_type"] or "未分类" for m in items)
    tags = Counter(t for m in items for t in m["tags"])
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = ["# AI 提炼报告", "",
             f"> 模型：{model} · 生成：{now}",
             f"> 笔记 {len(items)} 篇；本次提炼成功 {stats['ok']}，跳过 {stats['skipped']}，失败 {stats['failed']}。",
             "> 阅读卡片在每篇正文之前；原文保持不变。", "",
             "## 内容类型分布", "", "| 类型 | 数量 |", "| --- | ---: |"]
    for k, v in types.most_common():
        lines.append(f"| {k} | {v} |")
    lines += ["", "## 高频标签 Top 20", "", "| 标签 | 篇数 |", "| --- | ---: |"]
    for k, v in tags.most_common(20):
        lines.append(f"| {k} | {v} |")
    lines += [""] + links(Path(note_dir).parent, exclude="_ai-report") + [""]
    reports_dir = os.path.join(os.path.dirname(note_dir), "_meta", "reports")
    os.makedirs(reports_dir, exist_ok=True)
    path = os.path.join(reports_dir, "_ai-report.md")
    store.atomic(path, "\n".join(lines))
    return path


def update_index(topic_dir, note_dir):
    idx = os.path.join(topic_dir, "index.md")
    block = "\n".join([REPORT_START, "## 阅读与核对", "",
                       *links(topic_dir, index=True), REPORT_END])
    text = Path(idx).read_text(encoding="utf-8") if os.path.exists(idx) else \
        f"# {os.path.basename(topic_dir)}\n"
    pat = re.compile(re.escape(REPORT_START) + r".*?" + re.escape(REPORT_END), re.S)
    if pat.search(text):
        text = pat.sub(block, text, count=1)
    else:
        text = text.rstrip() + "\n\n" + block + "\n"
    store.atomic(idx, re.sub(r"\n{3,}", "\n\n", text).rstrip() + "\n")


# ---------------------------------------------------------------- 主流程
def main():
    ap = argparse.ArgumentParser(description="给微信笔记生成阅读卡片 / 标签 / 去重")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--topic", help="专题名，处理 <专题>/00-收集")
    g.add_argument("--dir", help="直接指定笔记目录")
    ap.add_argument("--model", default=None, help="覆盖配置里的模型名")
    ap.add_argument("--limit", type=int, default=None, help="最多处理 N 篇（冒烟）")
    ap.add_argument("--force", action="store_true", help="重做已有 ai_distilled 的笔记")
    ap.add_argument("--no-dedup", action="store_true", help="只提炼，不去重")
    ap.add_argument("--dedup-only", action="store_true", help="只重新生成去重报告")
    ap.add_argument("--interval", type=float, default=0.3, help="篇间间隔秒（默认 0.3）")
    ap.add_argument("--plan", action="store_true",
                    help="claude 档位：导出待提炼任务到 _distill-plan.json")
    ap.add_argument("--apply", metavar="RESULTS",
                    help="把 Claude 写好的结果 JSON 回写到笔记")
    ap.add_argument("--restore", help="恢复一次笔记备份，指定备份目录")
    ap.add_argument("--guide", action="store_true", help="从当前阅读卡片生成本地专题导读")
    ap.add_argument("--study-out", help="校验并写入学习版方案，会先生成导读")
    args = ap.parse_args()
    if sum(bool(x) for x in (args.plan, args.apply, args.restore, args.guide or args.study_out,
                             args.dedup_only)) > 1:
        ap.error("请分开执行导出、回写、恢复、导读、去重")

    if args.dir:
        note_dir = args.dir
    else:
        note_dir = os.path.join(str(tc.project_dir(args.topic)), "00-收集")
    note_dir = str(Path(note_dir).resolve())
    topic_dir = os.path.dirname(note_dir)
    model = args.model or tc.model_name()

    if args.restore:
        try:
            store.restore(args.restore, note_dir)
            return 0
        except (KeyError, OSError, ValueError) as exc:
            print(f"[未恢复] {exc}", file=sys.stderr)
            return 3
    if args.apply:
        try:
            stats, failures = apply_results(args.apply, "claude", note_dir)
        except (KeyError, OSError, ValueError, TypeError) as exc:
            print(f"[未回写] {exc}", file=sys.stderr)
            return 3
        if stats["ok"]:
            offline_guide(note_dir, dedup=not args.no_dedup)
            write_report(note_dir, "claude", {**stats, "skipped": 0})
            update_index(topic_dir, note_dir)
        print(f"[回写] 成功 {stats['ok']}，失败 {stats['failed']}")
        for path, err in failures:
            print(f"       ✗ {path} — {err}", file=sys.stderr)
        return 0 if not stats["failed"] else 3

    paths = [p for p in sorted(glob.glob(os.path.join(note_dir, "*.md")))
             if not Path(p).is_symlink() and not os.path.basename(p).startswith("_")]
    if not paths:
        print(f"[错误] 没有笔记：{note_dir}", file=sys.stderr)
        return 1

    if args.guide or args.study_out or (args.dedup_only and tc.provider() == "claude"):
        try:
            offline_guide(note_dir, dedup=args.dedup_only, output=args.study_out)
            return 0
        except (OSError, ValueError, ImportError, KeyError, TypeError) as exc:
            print(f"[未完成] {exc}", file=sys.stderr)
            return 3

    if tc.provider() == "claude" or args.plan:
        if args.plan:
            tasks, skipped = plan_tasks(note_dir, paths, force=args.force)
            if args.limit is not None:
                tasks = tasks[:max(0, args.limit)]
            out = os.path.join(note_dir, "_distill-plan.json")
            out = write_plan(note_dir, tasks, out)
            print(f"[任务] {len(tasks)} 篇 → {out}")
            for path, reason in skipped:
                print(f"       跳过 {Path(path).name} · {reason}")
            print("       由 Claude 读取每个 task 的 prompt_system 和 body 或全部 sections，"
                  "把结果写进 results 数组后 --apply。")
            return 0
        print(tc.CLAUDE_HINT, file=sys.stderr)
        print("\n或导出任务：--plan", file=sys.stderr)
        return 5

    try:
        models = ollama_models()
    except Exception as exc:
        print(f"[错误] {exc}", file=sys.stderr)
        return 2
    if tc.provider() == "ollama" and model not in models:
        print(f"[错误] 模型 {model} 不在 Ollama 里。已有：{', '.join(models)}",
              file=sys.stderr)
        return 2

    stats = {"ok": 0, "skipped": 0, "failed": 0}
    failures = []

    if not args.dedup_only:
        todo = [p for p in paths if args.force or not is_distilled(p)]
        stats["skipped"] = len(paths) - len(todo)
        if args.limit is not None:
            todo = todo[:max(0, args.limit)]
        print(f"[提炼] 待处理 {len(todo)} 篇，跳过 {stats['skipped']} 篇，模型 {model}",
              flush=True)
        try:
            for n, p in enumerate(todo, 1):
                title = Path(p).stem
                t0 = time.time()
                try:
                    title = note_meta(p)[2]["title"]
                    data = distill_one(p, model)
                    stats["ok"] += 1
                    print(f"[{n}/{len(todo)}] ✓ {title} "
                          f"· {data['content_type']} · {len(data['tags'])} 标签 "
                          f"({time.time() - t0:.1f}s)", flush=True)
                except KeyboardInterrupt:
                    raise
                except Exception as exc:
                    stats["failed"] += 1
                    failures.append((p, str(exc)))
                    print(f"[{n}/{len(todo)}] ✗ {title} — {exc}", file=sys.stderr, flush=True)
                if n < len(todo):
                    time.sleep(args.interval)
        except KeyboardInterrupt:
            print("\n[中断] 已完成的笔记保留，重跑会跳过。", file=sys.stderr)
            write_report(note_dir, model, stats)
            return 130

    dedup_path = None
    items = load_for_dedup(note_dir)
    guide_path, _ = guide.guide(note_dir, items)
    print(f"[专题导读] {guide_path}")
    if not args.no_dedup:
        pairs = candidate_pairs(items)
        print(f"[去重] {len(items)} 篇，候选 {len(pairs)} 对，逐对确认…", flush=True)
        try:
            dedup_path = write_dedup(note_dir, items, pairs, model)
        except KeyboardInterrupt:
            print("\n[中断] 去重未完成。", file=sys.stderr)
            return 130
        except Exception as exc:
            print(f"[去重失败] {exc}", file=sys.stderr)
            stats["failed"] += 1

    report_path = write_report(note_dir, model, stats)
    update_index(topic_dir, note_dir)
    print(f"\n[总结] 提炼成功 {stats['ok']}，跳过 {stats['skipped']}，失败 {stats['failed']}")
    print(f"       报告：{report_path}")
    if dedup_path:
        print(f"       去重：{dedup_path}")
    for p, err in failures:
        print(f"       ✗ {os.path.basename(p)} — {err}", file=sys.stderr)

    if stats["failed"]:
        return 3 if (stats["ok"] or stats["skipped"]) else 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
