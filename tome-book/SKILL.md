---
name: tome-book
description: Tome 成书。把指定的 Markdown、公众号原文或讲稿编成能连续阅读、随时回看完整原文的 EPUB 和离线网页，也能做学习版或合并稿。适用于「做成书」「导出 EPUB」「按问题重编」「加复习卡和迁移练习」「保留原文配图」「阅读优化」「为电子书设计封面」等请求。单篇采集由 tome-clip 处理。
metadata:
  version: "1.7.0"
---

# tome-book · 成书

普通成书默认**连续阅读＋完整原文**。正文从第一篇开始，段落自然接续，不插任务、确认页或下一篇按钮。让读者从目录进入所有原文，导读和练习只在需要时加入。只处理用户指定的材料，保留原稿，不用摘要替代全文。

## 运行前自动检查

默认安装目录为 `~/.claude/skills/`。若不同，把下方路径替换为本套技能的实际父目录。
调用工具前先执行 `python3 -B ~/.claude/skills/tome/scripts/skill_check.py tome-book`。
只看本次需要的分支。缺必需项就说明缺什么、还能做什么，暂停受影响的步骤。登录、联网和权限另验。
若无法运行命令或找不到检查器，标明环境未验证，只做可核实的文字工作。不要自动安装、上传或切换外部服务。

## 默认成书

读[连读编排、选图和验收](references/continuous.md)。用 Python 3.9+ 和指定封面可离线构建，不需要 Pandoc。按文件次序传入 --notes，也可改用 --project 或 --config。生成同名 EPUB 和离线 HTML。若生成同名 .media 文件夹，交付网页时一起带上。需要源文件包时加 --originals-out，额外核对隐私和授权范围。

```bash
python3 -B ~/.claude/skills/tome-book/scripts/build_book.py --notes "01.md" "02.md" \
  --title "书名" --out "书名.epub"
```

含讲稿和大量幻灯片的笔记，先核对原稿范围和连续读起来最自然的版本。长串配图择要放在对应段落旁，全部附件仍留在原文。总览可标 original_only。不要自行将未提供的现场录音、原版课件或外链计作已收录。

希望同时学习时加 --guide study.json，把导读与练习放在独立目录。明确要求只做问题学习版、仅合并稿或经典排版时选下面的专用方式。

## 选择成书方式

| 读者需要 | 构建器 | 交付 |
|---|---|---|
| 学习版 · 带着问题读，换个情境练 | `study_book.py` | 速读、深读、复习及原文互链。EPUB、离线 HTML、Markdown 按需生成 |
| 经典版 · 总纲与逐讲归档 | `build_book.py --mode reading` | 保留原序。MD 默认保留时间戳，EPUB 分段降噪 |
| 保留版 · 大会笔记、课件、图文原貌 | `build_preserve.py` | 按配置保留原始标题、结构与图片 |

## 封面设计

先用一句话说明书帮读者做什么决定，再选与书意相符的图形。已有指定图优先沿用。没有指定时，判断与选读用聚焦，关系与协作用轨道，步骤与结构用折页。书名优先，过长时把背景放到副标题，不自行删改正式书名。系列保留同一构图，用明确的卷名和卷号区分。

按[封面制作与检查](references/jackets.md)生成 1200 × 1800 书封。看原尺寸，也看宽 90 像素的书架缩略图。核对书名、作者、年份、卷次和换行。学习版 HTML 首页可放大封面和内图，EPUB 要检查书内封面及封面元数据。未提供作者或品牌时不要虚构署名。

## 学习版

先读 [学习版编辑与校稿](references/study.md)。按本次授权的原稿做判断，自己创建并填好学习方案，不让用户写 JSON。每章围绕一个决定，能比较时跨来源对读。把反例放到判断旁边，用新场景让读者先回答再核对。不要把推断、练习或摘要冒充原话。

在方案所在目录执行下例，脚本路径替换为实际安装位置。只有 Python 3.9+ 就能编学习版，EPUB 验收另查。初次编写可用 `--init` 明确列出原稿生成草稿。只用方案里列出的来源。

```bash
python3 -B ~/.claude/skills/tome-book/scripts/study_book.py --config study.json --check
python3 -B ~/.claude/skills/tome-book/scripts/study_book.py --config study.json \
  --out "学习版.epub" --html-out "试读.html" --md-out "学习版.md"
```

按问题研究时，可加 `--map-out "阅读地图.md"` 按章列出判断、例外与来源。用户尚未指定原稿、需要跨站检索时先回到 `tome/references/topic.md`。

试走三条路径，核对关键来源与跳回位置。提供原文保留范围、核验状态和读者能直接打开的结果。要另存完整编辑笔记和全部时间戳时，同时使用经典归档或原文保留流程。

## 旧版兼容与仅合并

经典版只要合并稿或没有 Pandoc 时，使用 `--md-only --md-out 新文件.md`，不传 `--out`。可加 `--md-mode reading` 预览阅读版。

保留版 v2.0 的核心理念：
- 不修改 H1、不合并/normalize 文章标题
- 不删 frontmatter
- `![[05-assets/...]]` 图片自动拷贝进 epub 并转换为相对路径
- 按 `book.json` 声明的目录结构编排 `parts`
- 适用：大会笔记、学习资料合集、课件合集

## 构建前核对

- 明确要编入的章节、顺序、封面、书名和目的地。不要覆盖源笔记。
- 先查图片路径是否可读。缺图时列出原文位置，不能宣称完整。
- 设置 `VAULT_ROOT` 指向实际知识库。保留版需要此设置。
- `book.json` 示例、旧书修复、封面选项和底层命令见 `references/build-details.md`。

## 保留版 · 一条命令

```bash
python3 ~/.claude/skills/tome-book/scripts/build_preserve.py \
  --config book.json \
  --out "书.epub" \
  --md-out "书（全书）.md" \
  --vault "${VAULT_ROOT}"
```

## 经典版 · 一条命令

人物画像项目的包装脚本也默认连读。明确要经典版时指定 --mode reading。

```bash
python3 ~/.claude/skills/tome-portrait/scripts/make_book.py \
  --project "<项目目录>" --mode reading \
  --subtitle "一个连续创业者的决策、叙事与自我证明" \
  --cover "/path/cover.png"
```

产出：

- `<输出目录>/<书名>（阅读版）.epub`
- `<项目>/20-输出/<书名>（全书）.md`

未提供命令行或配置封面时，经典版会尝试在临时构建目录生成书名封面。想保留独立封面文件可先运行 `make_cover.py`。明确不需要封面时可加 `--no-cover`。

## 验收

- 旧构建器的 `validate.py` 仅做初筛，可能漏掉缺图或 Apple 图书空白。
- 预检提供本地 `EPUBCHECK` 路径时先将其设为环境变量，避免重复下载。
- 缺 Java 或本地校验包时停在待验，未经许可不下载。逐卷执行下面的检查。

```bash
python3 ~/.claude/skills/tome-book/scripts/epub_reader_check.py 书.epub
# 结构（OEBPS/块级出图/manifest/锚点）+ epubcheck（要求 0 error / 0 warning）
```

- 核实官方校验确实执行且零错误、零警告。脚本跳过或只有退出码 0 均不算通过。
- 抽看封面、目录跳转、首中尾内页和图片。未实机打开时写明未验证的阅读器。
- 同时交付 MD 和 EPUB 时核对章节数与顺序、案例和关键结论，说明两者路径与待处理项。
- 大书保留全本。需要便携分卷时另做并逐卷核验。
- 图片不显示或整本空白先读 `references/epub-reader-compat.md`。
- 调整表格或口播读 `references/reading-rules.md`。公众号汇编读 `references/wechat-book.md`。
