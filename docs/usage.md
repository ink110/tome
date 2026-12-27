# Tome 使用手册

[回到首页](../README.md)　·　[连读与完整原文](../tome-book/references/continuous.md)　·　[在线试读《当 AI 比我快》](https://ink110.github.io/ink110/try/tome/)

已有原稿可以直接成书。以下配置按用途选择。所有命令从仓库根目录执行。

## 从一个问题开始

已经知道想学什么，还不知道该关注谁，也可以直接告诉助手。

> 用 Tome 研究「用户说功能太多，我该合并页面还是让入口更好找？」。我有一份访谈笔记，再帮我找做法相反的团队，看看各自适合什么情况。写成一本有图、有原话、有出处的书。

助手先看指定材料，再根据缺口查找公开原文和反例。相同事件的转发合并，保留不同判断。输出包括按问题编排的知识地图、可追溯的图文笔记和学习版电子书。读者不需要填写配置文件。

搜索与截图使用当前助手具备的工具。无联网能力时只用提供的材料，标注还缺哪些证据。平台互动数据只能帮助发现候选。微信读书需要自行导入 EPUB，书和笔记默认留在本地。

[按问题成书的具体步骤](../tome/references/topic.md)　·　[看五章样书的取材、去重与编排](../examples/ai-collaboration/)

## 从一位作者开始

```mermaid
flowchart LR
    A[B站合集] --> C[tome-bili]
    B[公众号专辑 / 账号列表] --> D[tome-wechat]
    V[公众号单篇 / 小红书图文·视频<br/>视频号] --> W[tome-clip]
    C --> E[00-收集<br/>原文 + 清单]
    D --> E
    W --> E
    E --> F[tome-portrait<br/>画像 + 核验]
    F --> H
    F -. 可选 .-> G[tome-spread<br/>传播复盘]
    G --> H[tome-book<br/>EPUB + 离线网页]
```

每个环节都能单独用：

- 只要字幕和播放数据 → 用 `tome-bili`
- 只想把**一篇**内容存进知识库（公众号 / 小红书图文·视频 / 视频号） → 用 `tome-clip`
- 想批量抓公众号专辑 / 账号列表 / 做 AI 阅读卡片 → 用 `tome-wechat`
- 长讲座 / 大会 / 圆桌 / 本地音视频 → 用 `lecture-notes`（模型本地/在线可选）
- 已有语料，只缺一本电子书 → 用 `tome-book`

## 成书和单篇剪藏

- 已有原稿默认[连续阅读与完整原文](../tome-book/references/continuous.md)。还可选[学习版](../tome-book/references/study.md)、经典版或保留原文版。旧版参数和配置见 [构建指南](../tome-book/references/build-details.md)。
- 交付前使用 `epub_reader_check.py` 核对结构和图片。请准备 Java 与 EPUBCheck 完整发行包，用 `EPUBCHECK` 指定其中的 jar。缺少工具时报告待验，不自动下载。
- 单篇剪藏先按 [来源](../tome-clip/references/sources.md) 分流，再按 [图文组装指南](../tome-clip/references/assembly.md) 整理。路由日志会隐藏临时链接和代理参数。

## 快速开始

**1. 安装**

```bash
git clone https://github.com/ink110/tome.git ~/tome
cd ~/tome && ./install.sh
```

`install.sh` 会把 8 个技能软链到 `~/.claude/skills/`，之后 `cd ~/tome && git pull` 就能更新，
开新会话即生效。有同名目录时默认停止，只有明确加 `--force` 才会先备份再替换；想复制一份而不是软链，加 `--copy`。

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

配置时会询问项目放哪、用不用 Obsidian、用哪个模型。全部有默认值，一路回车也能跑。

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
用 tome 把已有项目重新导出 epub 和离线网页，保留完整原文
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
| `tome-book` | 成书 | 默认连读并附完整原文，支持独立导读、经典编排与保留版 |

## 默认成书示例

`examples/mini-demo/` 是一个可以离线跑通的虚构项目（3 篇口播稿 → 一本 EPUB），
不需要 cookie，不需要 API Key：

```bash
python3 ~/.claude/skills/tome-book/scripts/build_book.py \
  --config examples/mini-demo/book.json \
  --out ./mini-demo.epub
```

交付前再用 `python3 tome-book/scripts/epub_reader_check.py mini-demo.epub` 复核。细节见 [examples/mini-demo/README.md](../examples/mini-demo/README.md)。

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
| Claude Code | 自然语言调用技能 | 仅用 Python 出书时不需要 |
| pandoc 3.x | 经典版与保留版构建 | 默认连读不需要 |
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

[MIT](../LICENSE)
