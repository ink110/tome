---
name: tome
description: 把一位博主的历年分享，或围绕一个问题找到的多方资料，编成有知识地图、能查原文的 EPUB 和离线网页。用户想系统读懂一个人、研究一个主题、从困惑出发跨平台搜集正反观点并成书，或将 B 站、公众号、收藏和本地笔记整理成书时使用。也响应「tome」。
metadata:
  version: "1.7.0"
---

# Tome · 从一位作者或一个问题开始

## 运行前自动检查

默认安装目录为 `~/.claude/skills/`。若不同，把下方路径替换为本套技能的实际父目录。
调用工具前先执行 `python3 -B ~/.claude/skills/tome/scripts/skill_check.py tome`。
只看本次需要的分支。缺必需项就说明缺什么、还能做什么，暂停受影响的步骤。登录、联网和权限另验。
若无法运行命令或找不到检查器，标明环境未验证，只做可核实的文字工作。不要自动安装、上传或切换外部服务。

Tome 负责选定成书方式、梳理问题和调度。主题研究由当前助手执行公开检索。平台采集、人物核验和成书交给对应子技能，每次只加载当前一步需要的内容。

## 从哪里开始

- **读懂一位博主**。以用户给的账号、专辑或合集为起点，按主题和时间补全，核实原话、案例、观点的变化和例外。走下方人物流程。
- **研究一个问题**。只有困惑也能开始。先读[按问题成书](references/topic.md)，根据已有材料找缺口，借助当前助手的检索工具找不同作者和反例，再编知识地图、图文笔记和学习版。已有专题要求补搜时也走这里。无需创建人物画像。
- **直接读已有原稿**。没有要求研究时，按给定顺序成书，不主动扩展来源。

## 链路

```text
公开资料
  ├─ B站              → tome-bili   ─┐
  ├─ 公众号专辑/批量  → tome-wechat ─┤
  └─ 单篇/小红书/视频号 → tome-clip  ─┘
                                      ↓
                     tome-portrait  人物解构 / 核验 / 画像
                           ↓
                     tome-spread    传播复盘（可选）
                           ↓
                     tome-book      EPUB + HTML 连读与原文
```

已有原稿直接成书时优先分派 tome-book，默认连续阅读并附完整原文。正文直接开篇，保留全部原稿和可用附件。需要时另加导读与练习，不让读者逐篇点击。公众号已有稿件且只需出书时无须重新采集或生成卡片。

## 首次使用

先分派，再对选中的子技能执行它的环境检查。缺配置时先说明输出目录和初始化影响。下方配置与诊断命令可能建目录、联网，需要明确授权后再运行。

```bash
python3 ~/.claude/skills/tome/scripts/setup.py    # 问 3 个问题：项目放哪、用不用 Obsidian、用哪个模型
python3 ~/.claude/skills/tome/scripts/doctor.py   # 检查 pandoc / Chrome / cookie / 模型
```

- 模型三档：`claude`（默认，Claude Code 直接做，无需 Key）、`openai`（兼容 DeepSeek/Kimi/GLM）、`ollama`（本地）。
- 信息源两档：`folder`（普通文件夹）或 `obsidian`（库根 + `topics/` + 双链）。
- 细节见 [references/setup.md](references/setup.md)。切换档位只改配置，不用改命令。

如果用户已经有整理好的专题目录，可以从 `tome-portrait` 或 `tome-book` 直接接上，不必重跑采集。

## 先判断阶段

| 用户意图 | 先加载 | 不要加载 |
| --- | --- | --- |
| 有问题或主题，想补搜跨平台材料并成书 | [按问题成书](references/topic.md)，再按来源逐步分派 | 人物画像、传播复盘 |
| 给 B站链接 / 要字幕 / 要播放数据 | `tome-bili` | 其余 |
| 给**单篇**公众号文章 / 小红书图文·视频 / 视频号 / 本地视频 | `tome-clip` | 其余 |
| 已有公众号笔记，要阅读卡片、专题导读或按问题选读 | `tome-wechat`，需要出书时再接 `tome-book` | 重新采集 |
| 给公众号**专辑 / 账号列表 / 批量** | `tome-wechat` | 其余 |
| 要解构一个人 / 做画像 / 做核验 | `tome-portrait` | 采集类（资料已在项目里） |
| 要传播复盘 / 找选题 / 拆爆款 | `tome-spread` | 采集类 |
| 已有原稿，要合并成书、出 EPUB、按问题编学习版或加复习练习 | `tome-book` | 采集、画像 |
| 从零做一本人物书 | `tome-portrait`（它会按步骤调用其他环） | 一次加载全部 |

**出书硬标准**：交给用户的 epub 必须能被微信读书和 Apple 图书同时正常显示图片。
默认连读和学习版可直接编 EPUB，经典版与图文保留版使用 Pandoc。**每次交付前都要跑**
`python3 ~/.claude/skills/tome-book/scripts/epub_reader_check.py 书.epub`，
要求 epubcheck 0 error / 0 warning 才算完成。踩坑记录见
`tome-book/references/epub-reader-compat.md`。

完整人物书依次经过平台采集、`tome-portrait` 和 `tome-book`。需要传播复盘时再用 `tome-spread`。G1/G2/G3 三个人工闸门在 `tome-portrait` 里，中枢不重复问。

## 目录与交接物

```text
<信息源>/<专题>/
├── 00-收集/             一手语料 + _manifest.json
├── 00-收集-外部/        外部材料
├── 10-画像/             画像 + 核验表 + _调研/
├── 20-输出/             传播案例库 / 选题清单 / 内容结构模板 / 全书
└── _meta/progress.md    断点续跑

<信息源>/eagle-cache/    obsidian 模式：所有图片/GIF/音频/视频统一放这里
```

`<信息源>` 在 folder 模式是工作目录，在 obsidian 模式是库根下的 `topics/`。

两种信息源模式的专题结构相同，只有根目录、媒体位置和链接写法（`[[双链]]` vs 普通链接）不同：
- **obsidian 模式**：媒体统一 `eagle-cache/articles|videos|lectures/...`，链接 `eagle-cache/...`。
- **folder 模式**：媒体放 `<专题>/assets/`，链接 `assets/...`。

跨技能只认这些交接物：

- `_manifest.json`：排序用 `(published, id)`，链接用 `source_url`。
- `_meta/progress.md`：每完成一步勾选；中断后先读它，从第一个未勾选项继续。
- 画像：`10-画像/<人物>·思维操作系统2.0.md` + `<人物>·核验表.md`。
- 书稿：`20-输出/*传播案例库*.md`、`*选题清单*.md`、`*内容结构模板*.md`。

## 常用入口

```bash
# 新人物项目（--root 不填就用配置里的信息源根目录）
python3 ~/.claude/skills/tome-portrait/scripts/new_project.py --person "<人物>"

# B站采集（先 raw-only）
python3 ~/.claude/skills/tome-bili/crawl_collection.py "<BV>" --out "<项目>/00-收集" --raw-only

# 微信采集（先枚举）
python3 ~/.claude/skills/tome-wechat/wechat_article.py --album-url "<专辑链接>" --list-only --json

# 传播复盘（有互动数据才用 rank）
python3 ~/.claude/skills/tome-spread/scripts/rank.py --manifest "<项目>/00-收集/_manifest.json"

# 成书
python3 ~/.claude/skills/tome-book/scripts/build_book.py --project "<项目>" ...
```

具体参数不要从 hub 抄；加载对应技能，读它的 SKILL.md。

## 硬规矩

1. **先枚举再抓**：公众号专辑 / 账号列表先 `--list-only`，确认专题；发现专辑先问用户要抓哪些。
2. **模型按配置走**：默认 `claude` 档位由 Claude Code 直接处理，不调用外部模型；切到 `openai` / `ollama` 后脚本才批量跑。不要在命令里硬写模型名。
3. **不估算数据**：微信不公开阅读 / 在看 / 转发数；传播复盘用代理指标，不写「10 万+」。
4. **链接只取 manifest**：文章链接用 `source_url`；不要用「下一篇」或自己拼 `chksm`。
5. **原话不改**：引语逐字；概括标「转述」；起诉 ≠ 定罪。
6. **先读 progress**：已有项目先读 `_meta/progress.md`，从第一个未勾选项继续，不重爬、不重写。
7. **最小加载**：一次只加载当前阶段需要的子技能；单个项目内技能总数 ≤ 10。

## 什么时候读哪个子技能

| 场景 | 加载 |
| --- | --- |
| 第一次用、配模型 / 配信息源 / 拿 cookie | `tome/references/setup.md` |
| B站字幕 / 合集 / 播放数据 | `tome-bili` |
| 公众号单篇 / 小红书图文·视频 / 视频号 / 本地视频 → 图文笔记 | `tome-clip` |
| 公众号专辑 / 账号列表 / 批量 / 阅读卡片 / 专题导读 / 去重 | `tome-wechat` |
| 人物画像、核验表、G1/G2/G3、成书流程 | `tome-portrait` |
| 无互动数据时的传播筛选 | `tome-spread/references/selection.md` 第八节 |
| 微信语料成书 staging / 转义 / `--config` | `tome-book/references/wechat-book.md` |
| 书的结构、章节模板、验收 | `tome-portrait/references/book.md` + `tome-book` |
