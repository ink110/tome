<picture>
  <source media="(max-width: 640px)" srcset=".github/topic-mobile.png">
  <img src=".github/topic.png" width="100%" alt="Tome · 从一位博主，或一个问题开始。把零散的分享，编成一本有脉络的书。">
</picture>

<p align="center">
  <strong><a href="examples/mini-demo/study/read.md#ch2">试读一章</a></strong>&nbsp;·&nbsp;
  <a href="https://raw.githubusercontent.com/ink110/tome/main/examples/mini-demo/study/sample.epub">下载学习版 EPUB</a>&nbsp;·&nbsp;
  <a href="examples/continuous/">看连读版</a>&nbsp;·&nbsp;
  <a href="#快速开始">快速开始</a>
</p>

# Tome

你关注一位博主好几年，记得他讲过不少好案例。真要用的时候，却想不起他当时为什么那样做，又在什么情况下改了主意。

**Tome 把散落在文章、视频和笔记里的经验，编成一本可以导入微信读书的电子书。** 目录是一张知识地图，告诉你先读什么、接着想什么。通勤读完一章，想追究一个细节，随时能翻回作者的原话和配图。

## 两种开始方式

### 想读懂一个人，给 Tome 一条线索

> 我关注这位设计博主很久了。这是他的 B 站合集和公众号专辑。帮我理清他怎么做产品改版，尤其想读他后来推翻自己判断的那几次。

Tome 从你给的资料出发，沿着作者反复讨论的问题补找相关分享。早期的主张、后来的实践和一次失败的复盘，可以放进同一章。你能顺着时间看他怎么想，也能按主题读懂他的方法。

### 想弄懂一件事，直接说出你的困惑

> AI 一次能给我十个方案，我根本看不过来。遇到自己不懂的领域，我又怎么知道它做对了？帮我找不同人的经验和研究，编一本从入门读到实战的书。

有联网工具时，Tome 会围绕问题查找公开材料，先看实践者怎么做，再追到原始研究和反例。高赞、高收藏的分享和 GitHub 高星项目提供线索。同一项研究被转述十次，只算一份证据。两位作者结论相反，书里会交代他们各自面对的条件。

## 三次分享，为什么编成四章？

在虚构样书《改版之前》里，林舟讲过两次合并。一次把三份数据合成一张报表，省掉了每天来回复制的麻烦。另一次把五个页面合成一个工作台，上线两周，活跃度掉了三成。

按发布时间读，这两个故事隔了一讲。按问题读，它们就在第二章的同一页。**同样是合并，为什么结果相反？**

| 阅读顺序 | 这一章帮你做的判断 |
| --- | --- |
| [01　看清任务](examples/mini-demo/study/read.md#ch1) | 用户想要一个按钮，哪一步才最费时间？ |
| [02　比较方案](examples/mini-demo/study/read.md#ch2) | 什么时候应该合并，什么时候只需要一个入口？ |
| [03　分配操作](examples/mini-demo/study/read.md#ch3) | 系统替人做了选择，用户还能改吗？ |
| [04　复盘验证](examples/mini-demo/study/read.md#ch4) | 上线之后，什么证据足以让你改主意？ |

[按这个目录读](examples/mini-demo/study/read.md)　·　[听林舟从头讲](examples/continuous/read.md)　·　[回到第三讲 01:30](examples/mini-demo/study/read.md#src-s03-l77)

## 看完摘要，还能读到原话

<picture>
  <source media="(max-width: 640px)" srcset=".github/same-line-mobile.png">
  <img src=".github/same-line.png" width="100%" alt="离线网页连读版。切到完整原文，同一句话前出现 00:12 的时间戳。">
</picture>

**按问题读**，先看每章的判断和例外，再选一章细读。案例转述、原话和编辑归纳分开呈现，点引文旁的链接就能查出处。想试试自己能否用上，书里还有换个场景的练习。

**按原稿读**，文章和讲稿一篇接一篇。上图是连读版的离线网页，能在正文和原稿的对应段落间切换。EPUB 从目录进入整篇原稿。原文、摘录、转写的范围依实际材料标明。

## 可以从哪些资料开始？

- B 站视频和合集、公众号单篇和专辑、小红书图文或视频、微信视频号，以及本地音视频、Markdown 和 TXT。
- 研究一个主题时，还可以通过助手的搜索工具查阅公开网页、论文和 GitHub 项目。可获取的关键图表、文章截图和视频画面随对应内容保存。

跨站搜索、截图和转写取决于助手工具、平台权限和可访问范围。没有公开的互动数会留空。只用已有原稿在本地编书，Python 3.9+ 即可，无需模型 API 或 Pandoc。[查看使用条件](docs/usage.md)

## 让封面和内容说同一件事

![同一本虚构样书《取书之前》的三款书封，分别用聚焦、轨道和折页表现判断、关系与步骤](.github/jackets.jpg)

讲一个关键判断，用聚焦。讲几个人的关系，用轨道。讲一个过程，用折页。可以指定自己的封面，也可以让 Tome 在本机排好书名、作者和卷次。

[挑一款封面](tome-book/references/jackets.md)　·　[试读公众号导读《取书之前》](examples/wechat-demo/)

## 快速开始

### 先试一本书

[下载离线试读包](https://github.com/ink110/tome/raw/refs/heads/main/examples/continuous/reader.zip)，解压后在浏览器打开 `改版之前.html`。读到第一个案例时，试试右上角的「完整原文」。样书人物与案例均为虚构。

### 交给助手来做

```bash
git clone https://github.com/ink110/tome.git ~/tome
cd ~/tome && ./install.sh
```

默认把 8 个技能链接到 Claude Code 的 `~/.claude/skills/`。安装完成后开新会话，用上面的任一例句开始。已有原稿时，直接告诉它文件位置。已用软链接安装的用户可在仓库目录执行 `git pull --ff-only` 后重开会话。

### 用 Python 在本机出书

在仓库根目录，使用 Python 3.9 或更新版本。下面的例子自带原稿、导读和封面。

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

[更多成书选项](tome-book/references/continuous.md)　·　[检查 EPUB](tome-book/SKILL.md#验收)　·　[配置、采集和常见问题](docs/usage.md)　·　[更新记录](CHANGELOG.md)

---

**关于原文**　Tome 保留你交给它的笔记和本地附件。原稿缺失的音视频、未转写的段落和未下载的外链内容不会自动补齐。仅处理你有权使用的材料，分享前检查原稿中的个人信息、授权范围和媒体版权。

[MIT License](LICENSE)　·　[更多作品](https://ink110.github.io/ink110/)
