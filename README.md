<a href="https://ink110.github.io/ink110/try/tome/"><picture>
  <source media="(max-width: 640px)" srcset=".github/topic-mobile.png">
  <img src=".github/topic.png" width="100%" alt="Tome · 把零散的资料编成一本书。给一位博主的主页，或问一个问题。试读《当 AI 比我快》。">
</picture></a>

<p align="center">
  <strong><a href="https://ink110.github.io/ink110/try/tome/">在线读《当 AI 比我快》</a></strong>　·　
  <a href="https://ink110.github.io/ink110/try/tome/#process">看成书过程</a>　·　
  <a href="https://ink110.github.io/ink110/try/tome/book.epub">下载 EPUB</a>　·　
  <a href="#快速开始">用我的问题做书</a>
</p>

# Tome

**收藏了一堆文章和视频，真想学点什么，却不知道从哪篇读起？** 给 Tome 一个问题，或一位你想读懂的博主。它会把相关材料排成一条阅读路线，让你先看懂问题，再对照不同做法，最后拿自己的事试一遍。

Tome 是一组给 AI 助手用的技能。成品是一本可以导入微信读书的 EPUB 和一份离线网页，关键原话、配图和出处跟着章节走。上面的样书可以直接读，无需安装。

## 一个真实的困惑，怎样变成五章书？

> AI 一次给我十个方案，我根本看不过来。到了不熟悉的领域，又怎么知道它做对了？

这是我做《当 AI 比我快》的起点。我把一次收藏复盘交给 Tome，再补找公开研究。整理时发现了一个特别容易忽略的错误。

<a href="https://ink110.github.io/ink110/try/tome/#ch2"><img width="100%" src="examples/ai-collaboration/screen.png" alt="按标题筛 67 篇收藏，37 篇全都符合之前的分类，可落选的 30 篇里还有 21 篇属于同一主题。"></a>

把选中的 37 篇再审一遍，也看不见漏掉的 21 篇。**下次，我会让助手同时交出落选清单。** 这次复核用的是标题关键词和已有分类，数字只能解释这批收藏。[翻看复核记录](examples/ai-collaboration/notes/selection.md)

这个发现成了第二章。剩下的材料，按做完一件事时需要下的五个判断重新编排。

1. [十版先看哪版？](https://ink110.github.io/ink110/try/tome/#ch1) 合并只差措辞的八版，留下会让你作出不同决定的两版。
2. [入选的都对，还要查什么？](https://ink110.github.io/ink110/try/tome/#ch2) 回到那 30 篇落选材料，看筛选规则漏掉了什么。
3. [有人做得更多，有人反而更慢，该信谁？](https://ink110.github.io/ink110/try/tome/#ch3) 把客服和开发者的任务、计时单位摆在一起。同一实验的论文和博客合并计一次，两个出处都保留。
4. [我不懂代码，怎么验收电子书？](https://ink110.github.io/ink110/try/tome/#ch4) 故意让目录跳错一章，看哪种检查能发现它。
5. [下次怎么交代任务？](https://ink110.github.io/ink110/try/tome/#ch5) 把判断、证据、反例和没测过的部分写进一页交接单。

[直接复制交接单](https://ink110.github.io/ink110/try/tome/#handoff)　·　[翻原文摘录和同源记录](examples/ai-collaboration/)　·　[在 GitHub 读完整五章](examples/ai-collaboration/read.md)

## 换成你自己的问题

**已经有收藏**，把文件或链接交给助手，告诉它要做哪个决定。

> 用 Tome 帮我研究「用户觉得功能太多，该合并页面，还是让入口更好找？」先读我给的访谈，再找两种做法各自失败的案例。保留原话和配图，按我做决定的顺序编成书，附上出处。

**想系统读懂一个人**，从一位博主的作品出发。

> 用 Tome 整理这位设计师的 B 站合集和公众号专辑。按他解决过的问题分章，把早期主张和后来改主意的那次复盘放在一起。我还想按发布时间连读原稿。

同一批材料可以按问题读，也可以按原稿顺序读。想看区别，试试虚构的产品设计课《改版之前》。[从一个导出按钮的需求读起](examples/mini-demo/study/read.md#ch1)　·　[按三讲原稿连读](examples/continuous/)

## 可以从哪些资料开始？

- B 站视频和合集、公众号单篇和专辑、小红书图文或视频、微信视频号，以及本地音视频、Markdown 和 TXT。
- 研究一个主题时，还可以通过助手的搜索工具查阅公开网页、论文和 GitHub 项目。可获取的关键图表、文章截图和视频画面随对应内容保存。

跨站搜索、截图和转写取决于助手工具、平台权限和可访问范围。没有公开的互动数会留空。只用已有原稿在本地编书，Python 3.9+ 即可，无需模型 API 或 Pandoc。[查看使用条件](docs/usage.md)

## 快速开始

### 先试一本书

[在线读五章](https://ink110.github.io/ink110/try/tome/)或[下载《当 AI 比我快》](https://ink110.github.io/ink110/try/tome/book.epub)后自行导入微信读书。暂时不想安装技能，可以直接[下载离线网页](https://github.com/ink110/tome/raw/refs/heads/main/examples/ai-collaboration/offline.html)，用浏览器打开。

### 交给助手来做

```bash
git clone https://github.com/ink110/tome.git ~/tome
cd ~/tome && ./install.sh
```

默认把 8 个技能链接到 Claude Code 的 `~/.claude/skills/`。安装完成后开新会话，用上面的任一例句开始。已有原稿时，直接告诉它文件位置。已用软链接安装的用户可在仓库目录执行 `git pull --ff-only` 后重开会话。

### 用 Python 在本机出书

在仓库根目录，使用 Python 3.9 或更新版本。[跟着《当 AI 比我快》从材料重新编书](examples/ai-collaboration/#在本机复做)。下面另用虚构课程《改版之前》对比两种排法。

按四个问题编成学习版，附三讲原文和一份可单独打开的阅读地图。

```bash
python3 -B tome-book/scripts/study_book.py \
  --config examples/mini-demo/study.json \
  --out 改版之前-学习版.epub --html-out 改版之前-学习版.html --map-out 改版之前-阅读地图.md
```

按三次分享的顺序编成连读版，另附主题导读。

```bash
python3 -B tome-book/scripts/build_book.py \
  --config examples/continuous/book.json \
  --guide examples/mini-demo/study.json \
  --out 改版之前.epub
```

同一目录会出现 `改版之前.epub` 和 `改版之前.html`。换成自己的笔记，只需指定书名、原稿和封面。

```bash
python3 -B tome-book/scripts/build_book.py \
  --notes "第一讲.md" "第二讲.md" \
  --title "设计课" --cover "封面.png" --out "设计课.epub"
```

有图片的书请保留原稿与本地附件的相对路径。大书的 HTML 旁会生成同名 `.media` 文件夹，移动时一起带走。需要原封不动的源文件，可加 `--originals-out 原稿.zip`。

[挑一款封面](tome-book/references/jackets.md)　·　[更多成书选项](tome-book/references/continuous.md)　·　[检查 EPUB](tome-book/SKILL.md#验收)　·　[配置、采集和常见问题](docs/usage.md)　·　[更新记录](CHANGELOG.md)

---

**关于原文**　Tome 保留你交给它的笔记和本地附件。原稿缺失的音视频、未转写的段落和未下载的外链内容不会自动补齐。仅处理你有权使用的材料，分享前检查原稿中的个人信息、授权范围和媒体版权。

[MIT License](LICENSE)　·　[更多作品](https://ink110.github.io/ink110/)
