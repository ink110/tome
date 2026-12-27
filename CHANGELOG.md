# Changelog

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循语义化版本。

## [1.7.0] - 2026-12-27

### 从一位博主或一个问题开始

- 可以从一个困惑开始，由有检索能力的助手补充公开材料，整理同源内容、反例和阅读地图。原有按作者和原稿成书的流程保留。
- 学习版支持 `--map-out` 导出 Markdown 阅读地图。每章列出问题、判断、适用边界和本地资料链接，同一来源在章内只出现一次。
- 学习版新增章首引入、章间衔接与多段案例。来源可标明原稿、摘录、整理稿或实测记录，校稿时阻止将整理稿直接引用为原话。

## [1.6.0] - 2026-12-26

### 连续阅读与完整原文

- 普通成书默认生成 EPUB 和离线 HTML。正文从第一篇开始，完整原文保留时间戳、表格、折叠内容及本地媒体。
- 网页按原稿行号切换读法，支持目录、续读、字号、夜间阅读和图片放大。大书使用同名媒体目录。
- 支持按顺序传入文稿、仅收录在原文的附录、指定插图位置、原始文件 ZIP 和独立的主题导读。读完一章直接进入下一章。
- 现有项目可以用 --mode reading 或 --mode archive 继续使用原有构建器。需要以前的学习版仍可使用 study_book.py。
- 更新首页与虚构样书《改版之前》，提供连读、原文、导读和离线试读包。

## [1.5.0] - 2026-12-26

### Tome Book

- 新增聚焦、轨道和折页三种本地图形封面，支持自动适配书名、手工指定图和导出独立 PNG。
- 学习版试读与 EPUB 使用同一封面。试读页支持放大封面和配图。经典版、图文保留版也可使用新书封。
- 图文保留版按文件内容识别 PNG 与 JPEG。修正 PNG 被写成 JPEG 的问题。
- 更新虚构书店示例《取书之前》的封面与下载版。

## [1.4.0] - 2026-12-26

### Tome WeChat

- 批量导入按账号和文章识别来源。相同媒体可复用，失败项可续传。默认关闭旧素材批量改写，整理前预览目标路径。
- 任务回写核对清单和原稿版本。旧计划需重新导出。每次替换笔记先备份，支持按版本恢复。
- 六类阅读卡区分作者依据和编辑建议。短文可读，纯图待核，长文分节，保留表格与图注，逐字引文回查正文。
- 新增本地专题导读、候选覆盖统计和 Tome Book 学习版方案。旧卡片需按需重新提炼后才参与导读。
- 新增可离线复现的虚构案例《取书之前》，含两章试读、练习和 EPUB。

## [1.3.0] - 2026-12-26

### 新增

- Tome Book 学习版按读者问题重组跨来源案例，支持速读、深读和复习。答案单独成页，保留出处与返回链接。
- `study_book.py` 从明确列出的本地来源建草稿、检查引文和配图，离线导出 EPUB、HTML 和 Markdown。学习版不依赖 Pandoc。
- 新增虚构样书《改版之前》及可复现的四章方案。经典版与图文保留版沿用原来的命令。

### 修复

- EPUB 初筛按实际包目录和资源路径识别章节、封面与扉页。验收支持通过 `JAVA_HOME` 指定 Java。

## [1.2.0] - 2026-11-22

### 新增

- `lecture-notes` 技能：长讲座 / 大会 / 会议 / 圆桌 / 本地音视频 → Obsidian 总览 + 每场图文笔记；图片统一 `eagle-cache/lectures/<专题>/`。
- ASR / 视觉模型可选：本地 `mlx-whisper` + Ollama，或在线 OpenAI 兼容接口；视觉也可交给 Claude Code 在会话中读图。
- `lecture-notes/scripts/doctor.py`：检查 Python、ffmpeg/ffprobe、ASR、视觉模型、Chrome、markdown，并给出安装建议。
- `lecture-notes/scripts/setup.py`：首次配置笔记保存目录和模型 provider；首次运行会主动确认保存地址。
- `lecture-notes/scripts/transcribe.py`：本地 / 在线转写统一入口，保留抑制重复的 whisper 参数。
- PDF 导出改为明确的可选项，不进入默认流程。
- `install.sh` / README 登记 `lecture-notes`，公开仓库不再忽略该目录。

### 变更

- `lecture-notes` 的 OCR 脚本支持 `ollama` / `openai` / `claude` 三种 provider；`sips` 缺失时退回 ffmpeg。
- `export_pdf.py` 自动探测 Chrome 和图片缩放工具，跨平台打开 PDF。

## [1.1.1] - 2026-11-22

### 变更

- 本地媒体统一根：Obsidian 模式默认存 `<vault>/eagle-cache/`，folder 模式存 `<专题>/assets/`；新增 `media.local_root` / `media.link_prefix` 配置。
- `wechat_article.py` 不再硬编码专题内 `assets/`，统一通过 `tome_common.media_dir()` / `media_link_prefix()` 取路径。
- `tome-clip` 的视频帧/图文原图改存 `eagle-cache/videos|articles/<slug>/`；讲座笔记改存 `eagle-cache/lectures/<专题>/`。
- 所有爬取内容（视频 / 图文 / 文章）的笔记统一落 `topics/<专题>/00-收集/`，按添加顺序编号，不再创建 `30-视频` / `30-图文`。
- 专题非内容文件统一收进 `_meta/`：`progress.md`、`_ai-report.md`、`_dedup.md`、`scripts/`、`CLAUDE.md`、`manifest.json`。
- `tome-portrait` 新项目写 `_meta/progress.md`，Obsidian 模式不再创建 `assets/`；`tome-wechat` 的 AI 报告写 `_meta/reports/`。
- 过程产物（`_distill-*`、`*.tmp`、`*.log`、`*.bak`）有结果后清理；已完成的 `_meta/progress.md` 归档到 `_meta/archive/`。

## [1.1.0] - 2026-11-17

### 新增

- 视频号自动采集四条路径：`sph_fetch.py`（同源原片搜索/下载 + 原片映射缓存）、`sph_yuanbao.py`（腾讯元宝官方登录态解析，一次扫码后无头续跑）、微信 PC 抓包、手动投送。
- `tome-clip` 可选 Eagle 上传：`eagle_upload.py` 把视频入选帧 / 图文原图上传到 Eagle，写 `eagle_uploads.json` 和 `eagle://` 链接，与 `tome-wechat` 共用 `media.eagle` 配置。
- `sph_fetch.py` 支持 `--youtube-url` 登记人工确认的原片映射，写入 `~/.cache/tome-clip/sph-sources.json`，后续复用。
- `sph_yuanbao.py` 在官方解析的 `--quality auto` 媒体 URL 裁剪失效时自动降级 `compatible`。
- `tome-clip` 技能：小红书视频 / 微信视频号 / 本地视频 → 口播转写 + 场景抽帧 + 本地视觉描述 + 时间对齐，输出可组装成 Obsidian 图文笔记的素材包。
- 小红书图文笔记：`xhs_note.py` 用移动端 SSR 解析元数据、按原顺序取图、qwen3-vl 逐字 OCR；视频笔记自动转交 `video_note.py`。
- 小红书笔记同时保留 canonical 链接和带 `xsec_token` 的分享链接，token 过期后仍可溯源。
- 视频号元数据抓取（`sph_meta.js`）：标题、作者、发布时间、点赞/收藏/转发/评论。
- 补齐 `tome-clip` 的 `references/xhs.md`、`references/pipeline.md`、`references/sph-capture.md`。
- 新增 `references/lessons.md`：沉淀 xsec_token、图文/视频判断、稳定帧、图注对齐、口播分段和单篇采集入口的踩坑与决策记录。
- `install.sh` 和 README 登记 `tome-clip`；`tome` 中枢增加小红书 / 视频号 / 本地视频的采集路由。
- `tome-wechat` 增加「文章内视频 → tome-clip」的交接说明，视频转写不再标记为未实现。

### 变更

- `tome-clip` 描述补充 Eagle 能力，以及「单篇 `tome-clip` / 批量 `tome-wechat`」的职责边界。
- `tome-video` 重命名为 `tome-clip`，作为单篇采集统一入口：公众号文章 / 小红书图文·视频 / 视频号 / 本地视频。`tome-wechat` 保留批量、专辑、账号列表、AI 阅读卡片和去重。

### 修复

- `tome-wechat` 批量模式在未传 `--eagle-folder` 时把 `None` 传给 Eagle，导致 HTTP 500；改为回退到 `media.eagle.folder`，与单篇模式一致。
- 抽帧改为 1fps + dHash 稳定帧检测：等幻灯片淡入/动画结束、画面连续两帧稳定后才取帧，避免抓到空白或过渡帧；检测失败才退回均匀采样。
- 口播型视频走均匀采样兜底时，帧文件从 `f0000` 开始编号，后续重命名互相覆盖，最终只剩 1 帧。改为从 `f0001` 开始并两阶段重命名。
- 口播全文新增 `transcript_paragraphs.txt`：按主题词/转折词切自然段（目标每段 <260 字），笔记按段粘贴，不再是一整块。
- 图注规则收紧：先写画面里实际出现的元素，再补该帧口播；空白/过渡/与主题不一致的帧必须丢弃。

### 已知边界

- 视频号匿名分享页只返回封面和元数据；获取 mp4 走同源原片 / 元宝登录态 / 微信 PC 抓包 / 手动投送。
- 小红书分享链接里的 `xsec_token` 有时效，过期后需要重新分享。
- Live Photo 只取静态图，不处理内嵌短视频。

## [1.0.2] - 2026-11-15

### 变更

- `install.sh` 默认改为逐技能软链（Claude Code 官方支持），`git pull` 后开新会话即生效；需要独立副本时加 `--copy`。
- 安装脚本增加「在技能目录内运行」的保护，避免把仓库复制到自己身上。

### 修复

- 安装脚本中变量紧邻中文标点时被解析成未定义变量的问题。

## [1.0.1] - 2026-11-15

### 修复

- `build_book.py` / `make_cover.py` 的输出路径改为绝对路径。之前传相对路径（如 `--out ./book.epub`）会因为构建过程切换工作目录而写错位置。
- 媒体去重适配项目内 `assets/`：只在同一个媒体目录内合并，引用改写保留原前缀，不再假设旧的 `eagle-cache/` 结构。

## [1.0.0] - 2026-11-15

首个公开版本。

### 新增

- 三个模型档位：`claude`（默认，Claude Code 直接处理）、`openai`（任意 OpenAI 兼容接口）、`ollama`（本地）。
- 两种信息源模式：普通文件夹、Obsidian 库。目录结构一致，只切换根目录与链接写法。
- `tome/scripts/setup.py` 首次配置向导、`tome/scripts/doctor.py` 环境预检。
- `examples/mini-demo/`：可离线跑通的三讲成书示例。
- 公众号提炼在 `claude` 档位下的任务导出 / 回写（`wechat_distill.py --plan` / `--apply`）。
- Eagle 改为可选；不启用时媒体存到项目 `assets/`。

### 变更

- 移除了所有硬编码的个人路径、模型名、真实 BV 号与示例人物。
- 备份目录从技能目录内改到 `~/.local/state/tome/backups/`（可用配置修改）。
- pandoc、Chrome 改为自动探测，仍可用 `--pandoc` / 配置覆盖。

### 移除

- 两个一次性脚本 `legacy_build.py`、`legacy_post.py`。
- 仓库内不包含任何抓取到的文章、字幕或媒体。

### 安全

- API Key 只从环境变量读取。
- 抓取内容、cookie 与本地备份全部在 `.gitignore` 里。
