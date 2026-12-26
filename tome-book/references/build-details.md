# 构建参数与旧书修复

普通成书见[默认连读和原文](continuous.md)。以下为经典编排、保留版与旧文件修复。经典编排请显式传 --mode reading。

## 出图兼容：两个构建器都已经内置（2026-11-27 定，别再踩）

**核心事实：图在包里 ≠ 读者看得到。** 微信读书和 Apple 图书各自有一套静默失败规则，
两边都报「不显示」，但原因完全不同。下面这张表是踩了两轮、用 epubcheck + 真机确认后的结论：

| 读者 | 失败表现 | 根因 | 解法（已内置） |
|---|---|---|---|
| 微信读书 | 正文一张图都没有 | 图在 `<figure>`+`<figcaption>` 里、或和文字挤在同一个 `<p>` | 一律块级 `<div class="callout"><p><img/></p></div>`，图注 `<div class="caption">` |
| Apple 图书 | **整本空白**（连正文都没有） | Apple 忽略 ZIP 根目录，只认 OPF 所在目录 | 整棵树搬进 `OEBPS/`，`container.xml` 指向 `OEBPS/content.opf` |
| 两者 | 不确定 | `mimetype` 被压缩 / 不在第一位；缺封面与 `cover-image`；缺 XML 声明；用了 `epub:` 却没声明命名空间；章节 id 用中文；`toc.ncx` 的 `dtb:uid` 与 OPF 标识符不一致；`<sectionid="x">`（pandoc 换行吞掉空格） | 全部由 `epub_compat.py` 处理 |

两个构建器在收尾阶段都会自动调用：

```
build_book.py     → postprocess() → epub_compat.wx_normalize_dir() → pack() → epub_compat.repack_oebps()
build_preserve.py → 同上（wx_normalize_dir 之后再打 zip，再 repack_oebps）
```

**改了构建器或 epub_compat 之后，必须跑验收，不看自家 validate.py：**

```bash
python3 ~/.claude/skills/tome-book/scripts/epub_reader_check.py 书.epub
# 结构（OEBPS/块级出图/manifest/锚点）+ epubcheck（要求 0 error / 0 warning）
```

旧书 / 别人的书可以事后修：

```bash
# 1) 出图结构 + 图片瘦身 + 可选切卷
python3 ~/.claude/skills/tome-book/scripts/epub_wxread_fix.py --src 旧.epub --out 新.epub \
  --title "书名" --author "作者" --cover-text $'第一行\n第二行' --split-xhtml 12
# 2) 搬进 OEBPS/（Apple 图书必需）
python3 ~/.claude/skills/tome-book/scripts/epub_book_repack.py --src 新.epub --out 新.epub
# 3) 验收
python3 ~/.claude/skills/tome-book/scripts/epub_reader_check.py 新.epub
```

配套经验：
- **图太大就别指望正文加载稳**：单本 >100MB / 图片上千张时按 12 章切卷（每卷 18–25MB）。
- 大图统一重编码成基线 JPEG、长边 1600px，去 EXIF；同一张图只留一份。
- 自测可用 WKWebView 加载章节（和 Apple 图书同引擎）看图片是否真画出来，比猜规则可靠。

## 保留版配置

示例 `book.json`。`order` 留空按文件名排序，也可按顺序列出要收录的文件名。

```json
{
  "title": "书名",
  "subtitle": "副标题",
  "author": "作者", "editor": "整理者",
  "mode": "preserve",
  "parts": [
    {
      "title": "第一篇 · 名称", "kicker": "PART ONE", "part_page": true,
      "intro": "篇章说明（可选）",
      "dir": "源目录名（相对于 book.json 所在目录或父目录）",
      "order": []
    }
  ]
}
```

参数说明：

| 参数 | 说明 |
|---|---|
| `--config` | book.json 路径 |
| `--out` | 输出 .epub 路径 |
| `--md-out` | 输出合并 Markdown（可选） |
| `--vault` | Obsidian 库根目录（解析 `05-assets/`） |
| `--work` | 中间文件目录 |
| `--no-validate` | 跳过校验 |


### 想单独生成/换风格

```bash
python3 ~/.claude/skills/tome-book/scripts/make_cover.py \
  --title "<人物>·思维操作系统 2.0" \
  --subtitle "<一句话副标题>" \
  --author "<人物> 口述" \
  --out "<项目>/assets/cover.png"
```

1200×1800，米色底、宋体大标题、红色短线。要换风格就改 `assets/cover.html`，不要改生成器。

## 直接调用构建器

非人物画像项目，或要精细控制：

```bash
python3 ~/.claude/skills/tome-book/scripts/build_book.py --mode reading \
  --project "<项目根>" \
  --title "<书名>" \
  --subtitle "<一句话副标题>" \
  --author "<人物>" --editor "<整理者>" \
  --cover "<封面路径>" \
  --out "<输出目录>/书.epub" \
  --md-out "<项目>/20-输出/书（全书）.md"
```

| 参数 | 说明 |
| --- | --- |
| `--mode reading` | 经典阅读版。口播稿分段、弱化时间戳 |
| `--mode archive` | epub 归档。保留完整时间戳 |
| `--md-mode archive` | md 默认。保留完整时间戳，方便检索原话 |
| `--md-mode reading` | md 也用分段后的口播稿 |
| `--config book.json` | 手动指定篇章结构，不走自动识别 |
| `--no-cover` | 不生成封面（校验会报缺封面，除非你就不要） |
| `--work` / `--keep-work` | 指定中间文件父目录或保留本次生成的独立工作目录 |
| `--no-md` | 只出 epub |
| `--no-validate` | 跳过自动校验 |

## 自动识别的目录

```
<项目>/
├── 10-画像/<人物>·思维操作系统*.md   → 000 · 总纲
├── 00-收集/*NNN：*.md                → 第一篇 · 逐集案例
├── 00-收集-外部/*外部NNN：*.md       → 第二篇 · 外部素材
├── 20-输出/*传播案例库*.md           → 第三篇 · 传播案例（可选）
├── 20-输出/*选题清单*.md             → 附录 F · 选题清单（可选）
└── 20-输出/*内容结构模板*.md         → 附录 G · 内容结构模板（可选）
```

集号、外部编号用 `re.search`，文件名前面可以有任意前缀。缺哪一部分就跳过哪一部分，不会硬凑。所有以「附录」开头的章节都会提升为顶层目录项，按原顺序排列。

**微信文章不是这套命名**：文件名是文章标题，正文含 Eagle 图片和裸 `<`。直接 `--project` 会漏掉全部文章；先按 `references/wechat-book.md` staging 成编号稿，再用 `--config` 构建。

阅读版做了哪些排版处理、常见报错怎么排查，见 [references/reading-rules.md](reading-rules.md)。

## 校验

构建完会自动跑：

```bash
python3 ~/.claude/skills/tome-book/scripts/validate.py "/path/book.epub"
```

检查：mimetype、container、OPF、manifest 文件齐全、spine、XML 可解析、nav/NCX 链接、书内锚点、每章 title、残留表格、封面/扉页/篇章页。

> **`validate.py` 只是自家检查，不能当验收。** 它对「图全丢」和「Apple 整本空白」都会报通过。
> 交付前一律再跑 `epub_reader_check.py`（要求 epubcheck 0 error / 0 warning），见本文件的出图兼容说明。
> 另外 `validate.py` 固定按 `EPUB/text/...` 找封面/扉页，会误报两条，可忽略。

看到「全部通过」再交付。想单独复查也可以直接跑这条。

## 依赖

- pandoc 3.x：自动探测（配置 `tools.pandoc` → `~/tools/obsidian-epub/pandoc` → Homebrew → PATH），也可以用 `--pandoc` 指定
- `zip`（macOS 自带）
- Python 3.9+
- Google Chrome：只在自动生成封面时需要，也可以用 `--cover` 指定现成图片
- **Java（openjdk 21）+ epubcheck**：验收用；用 `EPUBCHECK` 指向本地完整发行包中的 `epubcheck.jar`，或把发行包放在 `~/.cache/epubcheck/`
