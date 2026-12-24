---
name: tome-clip
description: 单篇公开内容剪藏。用在「存这一篇」「剪藏」「小红书存进 Obsidian」「公众号单篇存进知识库」或明确要把本地短视频做成剪藏笔记时。公众号批量用 tome-wechat。长讲座、圆桌和录音用 lecture-notes。
---

# 单篇剪藏

## 运行前自动检查

默认安装目录为 `~/.claude/skills/`。若不同，把下方路径替换为本套技能的实际父目录。
调用工具前先执行 `python3 -B ~/.claude/skills/tome/scripts/skill_check.py tome-clip`。
只看本次需要的分支。缺必需项就说明缺什么、还能做什么，暂停受影响的步骤。登录、联网和权限另验。
若无法运行命令或找不到检查器，标明环境未验证，只做可核实的文字工作。不要自动安装、上传或切换外部服务。

一次只接收一篇公开内容或一个本地短视频，交付一篇可核对来源的图文笔记。
公众号专辑、博主列表走 `tome-wechat`。普通本地讲座、圆桌和录音走 `lecture-notes`。

## 先判来源

1. 获取用户指定的原始链接或文件。分享参数只用于本次请求，勿粘入笔记、日志或汇报。
2. 先查本地配置与目标库规范。确认笔记落点、媒体根目录、双链前缀。
3. 一次只预览一条命令。预览只看路由，回显已隐藏链接及代理参数。
4. 采集脚本可能直接写入。确认有写入授权、路径和工具都就绪后才移除 `--dry-run`。

```bash
S="$HOME/.claude/skills/tome-clip/scripts"
python3 "$S/clip.py" --url "$URL" --dry-run | sed -n '1p'
python3 "$S/clip.py" --file "$VIDEO" --title "$TITLE" --dry-run
```

| 输入 | 执行分支 |
|---|---|
| 公众号单篇 | `tome-wechat/wechat_article.py` 直接写入，核对标题、正文、媒体后验收 |
| 公众号图片消息 | 正文为空时读 `tome-wechat/references/image-post.md` |
| 小红书图文 | `xhs_note.py` 取元信息和原图，逐张 OCR 得到 `note.json` |
| 小红书视频 | 图文脚本识别后转交 `video_note.py` |
| 微信视频号 | `sph_fetch.py` 核对标题、时长、日期。无法确认同源时请用户提供文件 |
| 本地 MP4 或 MOV | `video_note.py` 跳过下载，直接处理用户指定的视频 |

## 缺项时保留可用步骤

- 小红书分享链接过期就请用户重新分享。缺视觉模型时可用 `--no-ocr` 只取原图，标明未识别。
- 视频下载不可用时只处理已有文件。不得凭「最新下载」猜测文件归属。
- 视频转写工具缺失时检查 `lecture-notes` 的本地转写与抽帧，可用时沿用本节笔记标准。
- 无声视频按画面整理，注明缺口。不虚构口播，也不声称做过视觉核验。
- 第三方投送、账号登录、外部处理、Eagle 导入均需相应授权，缺项不阻断其他分支。

## 处理素材

图文按 `fetch → images → ocr` 走，视频按 `download → transcribe → frames → vision → align` 走。
详细参数和续跑示例见 `references/sources.md`，只读取当前来源的小节。
发现已有 `work.json` 时核对来源，沿用原工作目录，从失败步骤续跑。

1. `note.json` 图文保持原图顺序，数字、清单和对比项要对图检查，模糊处写 `[?]`。
2. `work.json` 视频按画面与口播共同筛帧，优先标题清楚、信息完整的稳定帧。
3. 过滤黑屏、转场和重复帧。同一画面只留最清楚的一张，数量由信息量决定。
4. 图注先给画面中能核实的要点，再补同一时段的解释。不能用整篇摘要代替图注。
5. 转写稿只用于校对。知识库成文不附口播全文，保留必要时间点和引用。

## 组装与落盘

- 读 `references/assembly.md` 中对应图文或视频的示例。先看已有主题及同源笔记，避免重复。
- 记录标题、作者、出处、日期、可验证的互动指标。来源用去掉令牌及签名的稳定链接。
- 先写一句判断和 3–5 个要点，再按原顺序组织图文，标注不确定项。
- 通用模式依 `~/.config/tome/config.json` 的 `obsidian.folder`、`media.local_root` 与 `media.link_prefix`。
- 优先复用目标库现有主题目录和素材根目录，遵守项目的写入规则。配置不符时先暂停写入。
- 更新主题总览和对应索引。仅将入选图复制到目标目录，用真实路径逐条验证嵌入。
- 已授权并启用 Eagle 时才导入，保留本地预览。未启用时跳过。

## 验收与汇报

- 逐图核对图注、顺序、图片可读性和来源链接，核实没有临时凭证或无关素材。
- 说明笔记路径、图片数、转写或识别范围、耗时、Eagle 导入数以及未完成项。
- 不清理用户的下载文件。若使用手动提供的视频，提示原件仍在原位置。

## 参考（需要时加载）

- [references/lessons.md](references/lessons.md) — 踩坑与决策记录：xsec_token、图文/视频判断、稳定帧、图注对齐、口播分段、为什么单篇采集只留一个入口
- [references/xhs.md](references/xhs.md) — 小红书 xsec_token、移动端 SSR 字段、note.json 结构、图文 OCR 与排错
- [references/pipeline.md](references/pipeline.md) — 视频脚本参数全集、work.json 结构、各阶段耗时实测、常见报错
- [references/sph-capture.md](references/sph-capture.md) — 视频号为什么下不了、sph_meta.js 原理、手动投送的两种方式
