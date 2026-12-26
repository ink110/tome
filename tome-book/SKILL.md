---
name: tome-book
description: tome 成书环。把一个 Obsidian 项目合并成一本可进微信读书的 epub，同时产出内容一致的合并 md。当用户说「做成书」「导出 epub」「打包成书」「合并成一本」「阅读优化」「生成阅读版」「转成电子书」「总纲+逐集合成书」时使用；也用于 tome-portrait 项目的最后一步成书。
---

# tome-book · 成书

只要合并稿或没有 pandoc 时，使用 `--md-only --md-out 新文件.md`，不传 `--out`。可加 `--md-mode reading` 预览阅读版，默认保留归档信息。

## 运行前自动检查

默认安装目录为 `~/.claude/skills/`。若不同，把下方路径替换为本套技能的实际父目录。
调用工具前先执行 `python3 -B ~/.claude/skills/tome/scripts/skill_check.py tome-book`。
只看本次需要的分支。缺必需项就说明缺什么、还能做什么，暂停受影响的步骤。登录、联网和权限另验。
若无法运行命令或找不到检查器，标明环境未验证，只做可核实的文字工作。不要自动安装、上传或切换外部服务。

一个内容源，两种格式：

- **Obsidian md**：全文合并，给检索、摘录、写作用。
- **EPUB**：阅读优化版，给微信读书通读。

两边内容一致，只是排版和口播稿处理不同：md 默认保留完整时间戳（检索原话），epub 默认分段降噪（通读）。正文、案例、结论、金句完全相同。

## 两种构建模式

tome-book 提供两种构建模式：

| 模式 | 脚本 | 适用场景 |
|---|---|---|
| **经典版** (v1.x) | `build_book.py` | 人物画像项目：口播稿分段、时间戳清洗、总纲+逐集+外部素材 |
| **保留版** (v2.0, preserve) | `build_preserve.py` | 大会笔记 / 资料汇编：**保留原始 Obsidian 结构与图片排版**，仅做格式封装 |

保留版 v2.0 的核心理念：
- 不修改 H1、不合并/normalize 文章标题
- 不删 frontmatter
- `![[05-assets/...]]` 图片自动拷贝进 epub 并转换为相对路径
- 按 `book.json` 声明的目录结构编排 `parts`
- 适用：大会笔记、学习资料合集、课件合集

## 构建前核对

- 明确要编入的章节、顺序、封面、书名和目的地。不要覆盖源笔记。
- 先查图片路径是否可读。缺图时列出原文位置，不能宣称完整。
- 设置 `VAULT_ROOT` 指向实际知识库。仅需一种构建模式，按上表选择。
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

人物画像项目已经有固定目录，直接用包装脚本：

```bash
python3 ~/.claude/skills/tome-portrait/scripts/make_book.py \
  --project "<项目目录>" \
  --subtitle "一个连续创业者的决策、叙事与自我证明" \
  --cover "/path/cover.png"
```

产出：

- `<输出目录>/<书名>（阅读版）.epub`
- `<项目>/20-输出/<书名>（全书）.md`

不给 `--cover` 时，先找 `<项目>/assets/cover.png`；再没有就自动生成一张 1200×1800 封面并保存到那里，下次直接复用。完全不要封面加 `--no-cover`。

## 验收

- 自动运行的 `validate.py` 仅做初筛，可能漏掉缺图或 Apple 图书空白。
- 预检提供本地 `EPUBCHECK` 路径时先将其设为环境变量，避免重复下载。
- 缺 Java 或本地校验包时停在待验，未经许可不下载。逐卷执行下面的检查。

```bash
python3 ~/.claude/skills/tome-book/scripts/epub_reader_check.py 书.epub
# 结构（OEBPS/块级出图/manifest/锚点）+ epubcheck（要求 0 error / 0 warning）
```

- 核实官方校验确实执行且零错误、零警告。脚本跳过或只有退出码 0 均不算通过。
- 抽看封面、目录跳转、首中尾内页和图片。未实机打开时写明未验证的阅读器。
- MD 和 EPUB 核对章节数与顺序、案例和关键结论，说明两者路径与待处理项。
- 大于 100 MB 或图片上千张，按每卷约 12 章切卷并逐卷核验。
- 图片不显示或整本空白先读 `references/epub-reader-compat.md`。
- 调整表格或口播读 `references/reading-rules.md`。公众号汇编读 `references/wechat-book.md`。
