## 组装笔记（当前 AI 做，不写脚本）

> 公众号文章由 `wechat_article.py` 直接写笔记，跳过本节。本节适用于小红书图文/视频、视频号和本地视频。

先判断素材包类型：有 `work.json` → 视频笔记；有 `note.json` 且 `type != video` → 图文笔记。

### 视频笔记

1. 确认所属主题。原始转写只供核对，主题目录沿用知识库现有结构。

2. **筛帧（重点）**：先看每帧的 `vl` 描述和口播 `speech`，**只有画面内容与该时间窗口口播能对上、且文字可读的帧才留**。空白帧、淡入/动画中间态、纯人脸过渡帧、与图注主题不一致的帧一律丢掉；同一张幻灯片只留一张。按信息密度筛选，长视频通常 10–25 张。入选帧放到现有素材主题目录。
   - 每张图注只写**这张图里实际出现的内容**，再用该帧 `speech` 补一句上下文；不要用方法的总体介绍代替画面。图注写完后反向检查：遮住图注，只看图，能认出它讲的是不是同一件事；遮住图，只读图注，能在图里找到对应元素。
   - 候选帧多时，按 `vl` 里的幻灯片标题分组，**同一标题只留最清晰的一张**；标题与口播主题不一致的帧不要用。
3. **写笔记**：

```markdown
---
title: "标题"
source: "去掉临时参数的来源"
author: "按原文填写"
published: null
created: null
platform: "平台"
stats: {}
tags: [clippings, video]
---
# 标题
> 平台 · 作者 · 发布日期 · [原始链接](url)
> 一句话总结（20–40 字）

## 核心要点
3–5 条，每条一句话。

## 图文全程
![[eagle-cache/<主题>/f0007.jpg]]
**图注用一句话连起画面文字和当时口播，写出可以验证的事实。**

…（按时间序）


## 我的笔记（可选）
若内容与已有专题笔记有关联，列 2–3 条 wikilink。
```

### 图文笔记

1. 核对原帖标题、发文顺序和现有专题。

2. **保留全部图片**：按 `note.json.images` 顺序，通常 5–18 张，不要筛掉信息卡；Live Photo 只用静态图。
3. **写图注**：先读该图 `ocr/00X.txt`，压成一句有信息增量的话；OCR 原文放在图注下，逐字保留层级，看不清的 `[?]` 不要改写。
4. **写笔记**：

```markdown
---
title: "标题"
source: "去掉临时参数的来源"
author: "按原文填写"
published: null
created: null
platform: "平台"
stats: {}
tags: [clippings, xhs, image]
---
# 标题
> 小红书 · 作者 · 发布日期 · [原始链接](url)
> 一句话总结（20–40 字，来自文案 + 图片内容）

## 核心要点
3–5 条，每条一句话。

## 图文全程
![[eagle-cache/<主题>/001.jpg]]
**图注：一句有信息增量的话。**

> OCR 原文（逐字，保留标题/列表/表格层级）

…（按原图顺序）

## 原文文案
`note.json.desc` 原文，保留换行和 emoji。

## 我的笔记（可选）
若内容与已有专题笔记有关联，列 2–3 条 wikilink。
```


### Eagle 可选导入

先核对权限和选中的图片，使用库内真实路径。

   - 更新 `topics/<topic>/index.md` 的 `<!-- tome-clip:start/end -->` 区块（没有就建，视频/图文分小节）。
6. **Eagle 上传（可选）**：若用户授权且 `media.eagle.enabled` 为 true，把入选帧/原图传到 Eagle：
   ```bash
   # 视频：只传入选帧
   python3 ~/.claude/skills/tome-clip/scripts/eagle_upload.py \
       --workdir <workdir> --files f0007.jpg,f0012.jpg
   # 图文：默认上传 note.json 的全部 local_images
   python3 ~/.claude/skills/tome-clip/scripts/eagle_upload.py --workdir <workdir>
   ```
   然后在每张图下加一行 `[在 Eagle 查看](eagle://item/<ID>)`；`eagle-cache/<主题>/` 里的副本仍作为本地预览。
   Eagle 配置与 `tome-wechat` 共用 `~/.config/tome/config.json` 的 `media.eagle`，Eagle 需运行在 41595。
7. **汇报**：笔记路径、图片/帧数、OCR 字数或口播字数、Eagle 上传数量、耗时。若视频号是手动投送，提醒 ink 原始 mp4 还在 Downloads，可自行清理。
