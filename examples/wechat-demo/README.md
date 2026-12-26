# 取书之前

<picture>
  <source media="(max-width: 640px)" srcset="../../.github/wechat-mobile.png">
  <img src="../../.github/wechat.png" width="100%" alt="两篇材料，一次需要做出的决定。夜间取书，今晚要走哪扇门？">
</picture>

[读第一章](read.md#ch1) · [直接做练习](read.md#try1) · [下载 EPUB](https://raw.githubusercontent.com/ink110/tome/main/examples/wechat-demo/sample.epub)

**如果你只有十分钟**，先读夜间取书规则。它告诉你通常走东门。再读当日公告。检修刚好覆盖你到店的时段，今晚要改走北门。

第二章换了个问题。顾客停在路口，是不是该把指示牌挪过来？[先听听三个人怎么说](read.md#ch2)，再去医院的电梯口[做个判断](read.md#try2)。

## 自己跑一遍

在仓库根目录执行下面的命令。使用 Python 3.9 或更高版本。目标目录需要是新目录，以免覆盖已有笔记。

```bash
python3 -B examples/wechat-demo/build_demo.py 取书之前
```

打开 `取书之前/试读.html` 或导入 `取书之前/取书之前.epub`。想看每一步，打开 `取书之前/index.md`。

| 打开 | 能看到什么 |
| --- | --- |
| `00-收集` | 6 篇不同文体的卡片、1 篇同文转载和 1 份待识图占位 |
| `_meta/reports/_reading-guide.md` | 先读、对照、略读和待补证据 |
| `_meta/reports/_dedup.md` | 匹配依据和未核对数量 |
| `study.json` | 两个问题、六份来源、两道变式练习 |

青禾书店、店规和顾客故事均为虚构。[样例](samples.py)提供了原文与预写编辑结果。脚本实际执行任务导出、回写、导读、引用校验和成书。无需账号、联网、模型或 Pandoc。待识图占位用于模拟缺口，不会放进书里。

用自己的资料时，按 [Tome WeChat 说明](../../tome-wechat/SKILL.md)开始。已收藏的文章可以直接在本地做卡片和导读。
