# 来源处理与断点续跑

先核对授权和文件归属，再按需选一个命令。带临时参数的地址只作本次输入，避免写入日志或笔记。


**视频号获取优先级（先跑 `sph_fetch.py`，失败再人工）：**

1. **有权使用的同源原片**：用标题在 YouTube 搜索，核对标题 / 时长 / 发布日期后 `yt-dlp` 下载。
   `--youtube-url` 可登记人工确认的原片，写入 `~/.cache/tome-clip/sph-sources.json`，以后复用。
2. **腾讯元宝官方链路（一次扫码，之后全自动）**：`sph_yuanbao.py --url <sph链接>`。
   首次弹出 Chrome 扫码登录腾讯元宝；之后同一命令自动解析、下载、跑视频流水线。
   依赖 `download-wechat-channels`（默认在 `~/tools/download-wechat-channels`，
   可用 `WECHAT_CHANNELS_SKILL` 指定路径）。
3. **手动投送**：电脑微信保存 / 手机保存后传回 / 录屏，然后 `sph_fetch.py --file <mp4>`。

注意：匿名分享页只返回封面和元数据，Chrome 和 Eagle 插件都拿不到视频流；不要在浏览器抓包这条路上浪费时间。

```bash
# 视频号：自动找同源原片并跑完整视频流水线
python3 ~/.claude/skills/tome-clip/scripts/sph_fetch.py --url <sph链接> \
    [--proxy http://127.0.0.1:7890]

# 视频号：腾讯元宝官方链路（首次扫码，之后全自动）
python3 ~/.claude/skills/tome-clip/scripts/sph_yuanbao.py --url <sph链接>

# 登记人工确认的原片映射（以后同一链接自动复用）
python3 .../sph_fetch.py --url <sph链接> --youtube-url <YouTube链接>

# 用 Yuanbao / 微信 PC 下载到 ~/Downloads 的最新 mp4
python3 .../sph_fetch.py --url <sph链接> --from-downloads

# 手动投送
python3 .../sph_fetch.py --url <sph链接> --file <mp4>
```

## 流水线（一条命令全跑，也可分阶段续跑）

```bash
# 小红书：自动判断图文 / 视频
python3 ~/.claude/skills/tome-clip/scripts/xhs_note.py --url <链接> \
    [--no-ocr] [--meta-only] [--max-images 20]

# 视频（xhs_note.py 会自动转交；也可单独跑）
python3 ~/.claude/skills/tome-clip/scripts/video_note.py \
    --url <小红书链接>                # 或 --file <本地视频> [--sph-meta meta.json]
    [--title 标题] [--topic 不用管]    # topic 由 当前 AI 在组装阶段判断
```

**图文笔记**：`fetch → images → ocr`，产物在 `~/.cache/tome-clip/<slug>-<hash>/`：
`note.json`（元数据 + 图片路径 + OCR 结果）、`images/001.jpg…`、`ocr/001.txt…`。
OCR 用本地 `qwen3-vl:32b-instruct` 逐字转写，约 10–20s/张；`--no-ocr` 只取图。

**视频笔记**：`download → transcribe → frames → vision → align`，产物是 `work.json`。
断点续跑：`--from-stage vision --workdir <目录>`（同一 workdir，自动读已有状态）。

- **transcribe**：mlx_whisper + large-v3-turbo，中文，带时间戳。19 分钟视频约 30–60 秒。
- **frames**：1fps 采样 + dHash 稳定帧检测，等幻灯片淡入/动画结束、连续两帧稳定后才取帧；检测失败或不足 4 帧才退回均匀采样。上限 40 帧（`--max-frames` 可调）。
- **transcribe 额外产物**：`transcript.txt`（原始拼接）和 `transcript_paragraphs.txt`（按主题词/转折词切好的自然段）。后者只供核对，不粘贴全文。
- **vision**：本地 `qwen3-vl:32b-instruct` 逐帧描述，文字板/幻灯片**逐字提取**，约 10s/帧。
- **align**：每帧取 `[t-8s, t+4s]` 窗口的口播文本，供 当前 AI 写图注。

## 依赖

| 依赖 | 用途 | 必需 |
| --- | --- | --- |
| `mlx_whisper` + `whisper-large-v3-turbo` | 中文口播转写 | 是 |
| `ffmpeg` | 抽帧、探测时长 | 是 |
| `yt-dlp` | 下载小红书等站点视频 | 是（视频号投送可不用） |
| Ollama + `qwen3-vl:32b-instruct` | 逐帧画面描述 / 文字提取 | 是 |
| Node + `puppeteer-core` | 视频号元数据（`scripts/` 下 `npm install`） | 仅视频号 |

抽帧和转写先查 `~/.local/bin`，再查 PATH。下载器仍依赖指定的虚拟环境；完整清单见 [pipeline.md](pipeline.md)。

## 边界（诚实）

- **视频号视频流无法匿名下载**（2026-11 实测：`get_feed_info` 只回封面，页面桌面端只给「扫码观看」）。可核对授权的同源原片，无法确认就请用户提供视频。
- 小红书链接必须带 `xsec_token`（App 分享链接都带）；过期后页面 `noteDetailMap` 为空，表现为「没拿到笔记数据」，让 ink 重新分享。
- 小红书服务端只对**移动端 UA** 渲染笔记数据；桌面 UA 会落到登录墙。`xhs_note.py` 已固定用 iPhone UA。
- 图文笔记没有口播，信息全在图里；OCR 错字用 `[?]` 标出，不要脑补。重要数字交付时提醒 ink 对图核。
- Live Photo 只取静态图，不处理内嵌短视频。
- whisper 对背景音乐重的视频转写质量下降；纯 BGM 无人声的视频会在 transcribe 阶段退出。
- qwen3-vl 逐字提取偶有错字；视频图注以口播为准、画面文字为辅。
- yt-dlp 目前装在 `~/.whisper-venv`（py3.9，2025.10.14 是最后兼容版）；将来系统 python 升级后建议重装到新版环境。
