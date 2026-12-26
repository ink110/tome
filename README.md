<picture>
  <source media="(max-width: 640px)" srcset=".github/study-mobile.png">
  <img src=".github/study.png" width="100%" alt="Tome 学习版《改版之前》 · 什么时候合并，什么时候只给入口？">
</picture>

**[在线试读](examples/mini-demo/study/read.md)** · [公众号导读](examples/wechat-demo/) · [下载 EPUB](https://raw.githubusercontent.com/ink110/tome/main/examples/mini-demo/study/sample.epub) · [安装](#快速开始) · [作品](https://ink110.github.io/ink110/)

# Tome

把散落的演讲、访谈、公众号文章和笔记，编成一本能在微信读书里读、查、练的书。可以从现成文稿开始，保留案例和出处。

*Turn talks and notes into a book you can study. Compare cases, try a new scenario, and jump back to the source.*

## 先读一章

合并三份数据，用户少做了重复劳动。合并五个页面，活跃度却掉了三成。为什么两次改版的结果相反？

[从第二章开始](examples/mini-demo/study/read.md#ch2)，看看哪条线索改变了设计决策。再去[博物馆试一题](examples/mini-demo/study/read.md#try2)，条件一变，你的方案还成立吗？

《改版之前》把三讲虚构素材按四个问题重新编排。正文里的「原文」可以点回讲稿，再从证据旁边返回案例。练习与参考判断分开，阅读时可以直接跳到下一章。

| 想怎么读 | 打开这里 |
| --- | --- |
| 先抓重点和例外 | [快速阅读](examples/mini-demo/study/read.md#quick) |
| 跟着案例看选择 | [深度阅读](examples/mini-demo/study/read.md#ch1) |
| 合上书还能讲清吗 | [复习与实践](examples/mini-demo/study/read.md#review) |
| 想知道原话怎么说 | [三讲原稿](examples/mini-demo/study/read.md#sources) |

## 把你的材料编成书

安装后可以直接说「把这几份讲稿编成微信读书学习版。按我在工作中会碰到的问题分章，把结论相反的案例放在一起。每章留一道新场景练习，原话能跳回去查。再给我一份离线试读。」

助手负责阅读、选材和编辑。[学习版脚本](tome-book/references/study.md)核对引文并生成书内链接。现成方案只需要 Python 3.9+，可以离线编书，无需 Pandoc、账号或 API。

```bash
git clone https://github.com/ink110/tome.git
cd tome
python3 -B tome-book/scripts/study_book.py --config examples/mini-demo/study.json \
  --out 阅读.epub --html-out 试读.html --md-out 阅读.md
```

打开 `试读.html` 可在浏览器里切换阅读路径。输出参数可单独选用，已有同名文件会保留。EPUB 交付前请[检查阅读器兼容性](tome-book/SKILL.md#验收)。想保留原先的逐讲顺序和时间戳，见[经典版示例](examples/mini-demo/#先读合并稿)。

## 公众号收藏太多，先读哪篇？

<picture>
  <source media="(max-width: 640px)" srcset=".github/wechat-mobile.png">
  <img src=".github/wechat.png" width="100%" alt="Tome WeChat 专题导读。常规店规指向东门，当晚的检修公告让人改走北门。">
</picture>

一本店规、一条临时公告，单独读都没错。放在一起，才知道今晚该往哪走。

**[读两篇原文做个判断](examples/wechat-demo/read.md#ch1) · [换个条件试一题](examples/wechat-demo/read.md#try1) · [下载《取书之前》](https://raw.githubusercontent.com/ink110/tome/main/examples/wechat-demo/sample.epub)**

把一批公众号笔记交给 [Tome WeChat](tome-wechat/SKILL.md)，可以直接说「我只有十分钟。先挑一篇值得细读的，再找一篇能改变我判断的。重复的标出来，给我留一道明天还能试着回答的问题。」

卡片保留适用条件和原文位置。导读把相关材料放在一起，标明可略读的转载和缺失的证据。想看它怎么工作，可以[用一条命令跑完虚构书店示例](examples/wechat-demo/)。

## 给书选一张封面

![同一本虚构样书《取书之前》的聚焦、轨道、折页三种封面](.github/jackets.jpg)

整理案例时，把读者要判断的线索放在焦点上。写团队协作时，用交错的轨道。把工作方法拆成几步，可以试试折页。三种设计都能在本机生成，学习版 EPUB 和离线试读共用同一张书封。

[查看换封面的方法](tome-book/references/jackets.md) · [下载带新封面的《取书之前》](https://raw.githubusercontent.com/ink110/tome/main/examples/wechat-demo/sample.epub)

## 这是什么

你在 B 站、公众号上看到一个人的大量公开分享——演讲、访谈、文章。它们散落在几百个视频和链接里，看完就忘，也没法检索。

tome 把这条路径自动化：

1. **采集**：B 站合集 / 公众号专辑 → 带时间戳的原文 + 元信息清单
2. **解构**：把一个人的公开表达拆成「思维操作系统」——分类、条目、案例、金句
3. **核验**：每条结论标来源层级，起诉 ≠ 定罪，传闻 ≠ 事实
4. **传播复盘**：筛出真正传播广的内容，拆钩子、结构、故事模板
5. **成书**：合并成一本排好版的 EPUB，可以直接放进微信读书

它不是「一键生成一本书」。中间有三个人工闸门，采集和核验不能跳过。

## 效果

<table>
<tr>
<td width="50%"><img src="docs/images/cover.png" alt="生成的书籍封面"></td>
<td width="50%"><img src="docs/images/portrait-page.png" alt="书籍内页"></td>
</tr>
<tr>
<td align="center"><sub>自动生成的封面（1200×1800）</sub></td>
<td align="center"><sub>成书后的总纲页</sub></td>
</tr>
</table>

以上来自一个真实项目：把 137 集 B 站演讲采集、解构成 31 条思维方式、30 篇外部核验材料，
最后生成一本可进微信读书的 EPUB。

## 一条完整链路

```mermaid
flowchart LR
    A[B站合集] --> C[tome-bili]
    B[公众号专辑 / 账号列表] --> D[tome-wechat]
    V[公众号单篇 / 小红书图文·视频<br/>视频号] --> W[tome-clip]
    C --> E[00-收集<br/>原文 + 清单]
    D --> E
    W --> E
    E --> F[tome-portrait<br/>画像 + 核验]
    F --> G[tome-spread<br/>传播复盘]
    G --> H[tome-book<br/>md + EPUB]
```

每个环节都能单独用：

- 只要字幕和播放数据 → 用 `tome-bili`
- 只想把**一篇**内容存进知识库（公众号 / 小红书图文·视频 / 视频号） → 用 `tome-clip`
- 想批量抓公众号专辑 / 账号列表 / 做 AI 阅读卡片 → 用 `tome-wechat`
- 长讲座 / 大会 / 圆桌 / 本地音视频 → 用 `lecture-notes`（模型本地/在线可选）
- 已有语料，只缺一本电子书 → 用 `tome-book`

## 成书和单篇剪藏

- 从已有笔记生成 EPUB 时可选[学习版](tome-book/references/study.md)、经典版或保留原文版。旧版参数和配置见 [构建指南](tome-book/references/build-details.md)。
- 交付前使用 `epub_reader_check.py` 核对结构和图片。请准备 Java 与 EPUBCheck 完整发行包，用 `EPUBCHECK` 指定其中的 jar。缺少工具时报告待验，不自动下载。
- 单篇剪藏先按 [来源](tome-clip/references/sources.md) 分流，再按 [图文组装指南](tome-clip/references/assembly.md) 整理。路由日志会隐藏临时链接和代理参数。

## 快速开始

**1. 安装**

```bash
git clone https://github.com/ink110/tome.git ~/tome
cd ~/tome && ./install.sh
```

`install.sh` 会把 8 个技能软链到 `~/.claude/skills/`，之后 `cd ~/tome && git pull` 就能更新，
开新会话即生效。目标已存在时会先备份再替换；想复制一份而不是软链，加 `--copy`。

> 技能在会话启动时发现，安装完记得开一个新会话。

### 运行前检查

Tome 中枢和 6 个子技能共用随仓库安装的检查器。它会列出每项任务的可用步骤、缺项和需要另验的条件，不启动服务、不上传文件、不安装工具。长讲座技能 `lecture-notes` 保留独立流程。

```bash
python3 -B ~/.claude/skills/tome/scripts/skill_check.py --all
python3 -B ~/.claude/skills/tome/scripts/skill_check.py tome-book --json
```

安装在其他目录时，请把 `~/.claude/skills/` 替换为实际技能父目录。网络、登录状态及服务是否响应仍要另验。缺少可选组件时仅暂停对应步骤。

**2. 配置**

```bash
python3 ~/.claude/skills/tome/scripts/setup.py
```

只问三个问题：项目放哪、用不用 Obsidian、用哪个模型。全部有默认值，一路回车也能跑。

**3. 配置后诊断（可能联网，按需运行）**

```bash
python3 ~/.claude/skills/tome/scripts/doctor.py
```

检查 Python、pandoc、Chrome、B 站 cookie、模型连通性。缺什么会直接告诉你怎么补。

**4. 开始用**

在 Claude Code 里直接说：

```text
用 tome 把这个 B 站合集做成一本人物书
用 tome 把这个公众号专辑整理成书
用 tome 把已有项目重新导出 epub
```

## 两个选择

### 模型：三档，默认零配置

| 档位 | 怎么工作 | 需要准备 | 适合 |
| --- | --- | --- | --- |
| **`claude`（默认）** | 脚本只落原文，蒸馏和打标签由 Claude Code 直接完成 | 无 | 第一次用、几十篇以内 |
| **`openai`** | 调用任意 OpenAI 兼容接口（DeepSeek / Kimi / GLM / OpenAI） | 一个 API Key | 几百篇批量 |
| **`ollama`** | 调用本地模型 | 安装 Ollama + 拉模型 | 内容不出本机 |

切换只改配置，不用改命令：

```bash
python3 ~/.claude/skills/tome/scripts/setup.py --provider openai \
  --base-url https://api.deepseek.com/v1 --model deepseek-chat
export TOME_API_KEY=sk-...
```

API Key 只从环境变量读取，不会写进配置文件，更不会进仓库。

### 信息源：Obsidian 可选

| 模式 | 目录 | 链接 | 适合 |
| --- | --- | --- | --- |
| **普通文件夹（默认）** | `<工作目录>/<专题>/` | 普通 Markdown 链接 | 没有 Obsidian，或不想被库结构绑住 |
| **Obsidian** | `<库根>/topics/<专题>/` | `[[双链]]` + `index.md` | 已经在用 Obsidian 管知识库 |

两种模式的专题结构一样（`00-收集` / `10-画像` / `20-输出`），媒体位置不同：
Obsidian 模式把媒体统一放库根 `eagle-cache/`，folder 模式放 `<专题>/assets/`。
所以随时可以切，不会锁死在某一个工具里。

```bash
# 切换成 Obsidian 模式
python3 ~/.claude/skills/tome/scripts/setup.py --vault ~/Documents/我的库
```

### lecture-notes：长讲座 / 大会 / 圆桌

```bash
python3 ~/.claude/skills/lecture-notes/scripts/setup.py
python3 ~/.claude/skills/lecture-notes/scripts/doctor.py
```

首次会要求确认**笔记保存目录**；如果没有指定，技能会主动提醒，并把最终绝对路径复述一遍。
转写和图片 OCR 都支持本地或在线模型二选一；PDF 导出是可选项，不在默认流程。

### 媒体：Eagle 可选

**Obsidian 模式**默认把公众号图片 / GIF / 视频存到库根 `eagle-cache/articles/<专题>/`，
笔记里引用 `eagle-cache/...`；**folder 模式**存到项目 `assets/`，引用 `assets/...`。
所有本地素材统一在库根 `eagle-cache/`，不要在各专题下新建 `assets/` / `attachments/`。
如果你本来就用 Eagle 管理素材，可以在配置里打开，它会额外上传一份并保留溯源链接。

## 八个技能

| 技能 | 角色 | 做什么 |
| --- | --- | --- |
| `tome` | 中枢 | 判断你在哪一步，只加载对应的子技能；不直接采集或排版 |
| `tome-bili` | 采集 | 单视频 / 多分 P / 合集批量 → 字幕、口播稿、播放数据、清单 |
| `tome-wechat` | 采集 | 专辑 / 文章清单 → 阅读卡片、专题导读、去重核对与学习方案 |
| `tome-clip` | 采集 | 单篇链接（公众号文章 / 小红书图文·视频 / 视频号 / 本地视频）→ 图文笔记 |
| `lecture-notes` | 笔记 | 长讲座 / 大会 / 圆桌 / 本地音视频 → Obsidian 总览 + 每场笔记；ASR/视觉可选本地或在线 |
| `tome-portrait` | 解构 | 来源地图 → 分片调研 → 六类画像 → 核验表 → 三次人工闸门 |
| `tome-spread` | 传播 | 筛出真正传播广的内容，输出案例卡、选题清单、结构模板 |
| `tome-book` | 成书 | 按问题编学习版、按原序编经典版或保留图文。导出 Markdown、EPUB，学习版可离线试读 |

## 经典版示例

`examples/mini-demo/` 是一个可以离线跑通的虚构项目（3 篇口播稿 → 一本 EPUB），
不需要 cookie，不需要 API Key：

```bash
python3 ~/.claude/skills/tome-book/scripts/build_book.py \
  --config examples/mini-demo/book.json \
  --out ./mini-demo.epub
```

看到「全部通过」，说明你的环境已经能成书了。细节见 [examples/mini-demo/README.md](examples/mini-demo/README.md)。

## B 站 cookie（只影响 B 站采集）

公众号流程不需要 cookie。B 站字幕和播放数据需要登录态：

1. Chrome / Edge 安装 **Get cookies.txt LOCALLY**
   （[Chrome 应用商店](https://chromewebstore.google.com/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc)，开源、不联网）
2. 登录 bilibili.com
3. 点扩展 → Export → 选 **Netscape** 格式 → 保存为 `~/.bilibili-cookies.txt`

必须导出**完整** cookie（SESSDATA、DedeUserID、bili_ticket 等），只拷 SESSDATA 会返回 -101。
这个文件只在你本机，不要提交到任何仓库。

## 常见问题

**需要付费 API 吗？**
不需要。默认 `claude` 档位由你正在用的 Claude Code 完成蒸馏，不额外调用模型。

**没有 Obsidian 能用吗？**
能。默认就是普通文件夹模式。

**没有 Eagle 能用吗？**
能。Obsidian 模式存库根 `eagle-cache/articles/<专题>/`，folder 模式存项目 `assets/`。

**Windows / Linux 支持吗？**
目前只在 macOS 上完整测试。脚本是纯 Python，路径都已配置化，Linux 大概率可用但未充分测试。

**为什么公众号文章没有阅读量？**
微信不公开阅读、在看、转发数。tome 不估算，改用可核验的代理指标（站外转载、后续引用、独家材料）。

**采集速度慢吗？**
公众号 200+ 篇串行大约 1–2 小时，会产生数千张图。B 站合集按集分批，可以中断续跑。

## 目录

```text
tome/                中枢：阶段判断、调度、交接物约定
tome-bili/           B 站采集脚本 + 解析参考
tome-wechat/         公众号采集、阅读卡片、专题导读与学习方案
tome-clip/           单篇采集：公众号 / 小红书图文·视频 / 视频号 → 图文笔记
lecture-notes/       长讲座 / 大会 / 圆桌 / 本地音视频 → Obsidian 笔记
tome-portrait/       来源地图、画像规格、核验、项目初始化
tome-spread/         传播筛选、案例卡、选题模板
tome-book/           EPUB 构建器、校验器、封面生成、排版规则
examples/mini-demo/  可离线跑通的虚构示例
docs/images/         README 用图
```

## 依赖

| 依赖 | 用途 | 必需 |
| --- | --- | --- |
| Python 3.9+ | 全部脚本 | 是 |
| Claude Code | 运行技能 | 是 |
| pandoc 3.x | EPUB 构建（自动探测） | 成书时 |
| Google Chrome | 自动生成封面 | 可选 |
| Ollama | 本地模型档位；`tome-clip` / `lecture-notes` 的视觉任务可用本地视觉模型 | 可选 |
| ffmpeg + mlx_whisper | 视频抽帧与口播转写（Apple Silicon） | 视频转笔记时 |
| ffmpeg + ffprobe | `lecture-notes` 音视频处理 | `lecture-notes` |
| mlx-whisper 或 OpenAI 兼容转写 | `lecture-notes` 转写，二选一 | `lecture-notes` |
| Ollama 视觉模型 或 在线视觉 API | `lecture-notes` 图片 OCR，二选一 | `lecture-notes` |
| Python markdown + Chrome | `lecture-notes` 可选 PDF 导出 | 可选 |
| yt-dlp | 下载小红书等站点视频 | 视频转笔记时 |
| Node + puppeteer-core | 抓视频号元数据 | 仅视频号 |
| Eagle | 素材管理 | 可选 |

`doctor.py` 会逐项告诉你缺什么。

## 设计原则

- **原话不改**：引语逐字，概括标「转述」。
- **起诉 ≠ 定罪**：未经司法认定的定性不写进画像正文。
- **不估算数据**：平台不公开的数就不写，用代理指标代替。
- **断点续跑**：先读 `progress.md`，从第一个未勾选项继续，不重爬、不重写。
- **最小加载**：一个项目内技能总数 ≤ 10，按阶段只加载需要的。

## 边界与合规

这个仓库只包含工具，**不包含任何抓取到的文章、字幕或媒体**。

- 仅用于个人学习、研究、评论等合理使用场景，不要二次分发抓取内容。
- 不绕过付费墙、登录墙或平台访问限制，抓取频率请自行控制。
- 抓取内容的著作权归原作者与平台所有；生成的书仅供自己阅读。
- 涉及真实人物时，只基于其公开言论，并区分事实、指控与传闻。
- 使用前请确认符合目标平台的服务条款与当地法律。

## License

[MIT](LICENSE)
