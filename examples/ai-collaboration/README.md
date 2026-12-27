# 当 AI 比我快

**AI 一次给我十版，看不过来怎么办？到了不懂的领域，又怎么知道它做对了？**

[在线读五章](https://ink110.github.io/ink110/try/tome/)　·　[看成书过程](https://ink110.github.io/ink110/try/tome/#process)　·　[下载 EPUB](https://ink110.github.io/ink110/try/tome/book.epub)　·　[下载离线网页](https://github.com/ink110/tome/raw/refs/heads/main/examples/ai-collaboration/offline.html)

一本关于人机协作的短书。假设你和 AI 在周五前要交一本书，帮同事选出下周值得先试的工作。你会选标题、查漏项、比研究，最后亲手验收一本电子书。交稿故事是教学设定，复核数字和公开研究的出处在下面。

## 先看看材料怎样变成了章节

1. **留下会改变决定的版本。** [任务单](notes/brief.md)要求先选一个值得尝试的任务。“每个人都快 15%”和“哪些工作值得先交给 AI”会让读者抱有不同预期。第一章从这两句标题开始。
2. **给落选稿一次机会。** [67 个标题的复核汇总](notes/selection.md)给第二章提供了反例。只用关键词，找回原有 AI 主类 58 篇里的 37 篇。私人标题和正文没有收入，读者能复算比例，无法逐篇核对私人分类。
3. **沿着转述回到原文。** [客服研究](notes/qje.md)见 [QJE 论文](https://academic.oup.com/qje/article/140/2/889/7990658)。另一项开发者研究的 [作者说明](https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/)和[论文](https://arxiv.org/abs/2507.09089)讲的是同一批任务。[原句与翻译](notes/dev.md)、[同源核对](notes/paper.md)和[后续限定](notes/update.md)都放进第三章，保留 [2026 年跟进说明](https://metr.org/blog/2026-02-24-uplift-update/)中的不确定性。
4. **用成品做检查。** 第四章[错跳实测](notes/test.md)比较目录显示的章名和实际打开的章节。把第三章在内存里改指向第四章，两个文件都在，但读者进错了地方。
5. **带回自己的工作。** 第五章把前面的动作写成一张[可复制的交接单](notes/handoff.md)。

[阅读地图](map.md)按问题排列。[完整正文](read.md)附练习、答案与来源。[编排文件](study.json)记录每个案例引自哪份材料。公开研究只节选必要的原句，中文释义和编辑判断另列。

## 在本机复做

从仓库根目录运行。第一行验证本书及模拟故障，后两条用公开材料重新编书并复验。只读原文件，模拟错跳在内存里完成。新书使用不同的文件名。

```bash
python3 examples/ai-collaboration/verify.py
python3 -B tome-book/scripts/study_book.py \
  --config examples/ai-collaboration/study.json \
  --cover examples/ai-collaboration/cover.png \
  --out ai-reading.epub --html-out ai-reading.html
python3 examples/ai-collaboration/verify.py ai-reading.epub
```

这项检查能发现跳转落点、标题或出处缺失。阅读器兼容性、引文解读和数据适用范围还要另外核对。
