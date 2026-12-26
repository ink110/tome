<picture>
  <source media="(max-width: 640px)" srcset=".github/reading-mobile.png">
  <img src=".github/reading.png" width="100%" alt="Tome · 把笔记编成书，一口气读下去。样书《改版之前》和《取书之前》。">
</picture>

<p align="center">
  <strong><a href="examples/continuous/read.md">读样章</a></strong>&nbsp;·&nbsp;
  <a href="https://raw.githubusercontent.com/ink110/tome/main/examples/continuous/sample.epub">下载样书 EPUB</a>&nbsp;·&nbsp;
  <a href="https://github.com/ink110/tome/raw/refs/heads/main/examples/continuous/reader.zip">离线网页</a>&nbsp;·&nbsp;
  <a href="#快速开始">快速开始</a>
</p>

# Tome

**把散落的笔记、公众号文章或演讲稿，一键编成能一口气读完的 EPUB 和离线阅读网页。**

解决收藏夹吃灰、跨篇阅读断层、找不到原话出处的问题：正文默认顺着连读，**原稿、时间戳与配图完整随书保留**，随时跳转核对。

`本地成书` · `无需账号 / API / Pandoc` · `Python 3.9+` · `含 8 个 Claude Code 技能`

> 直接对助手说：“用 Tome 把这三场分享编成一本书。按顺序读，图片跟着内容走，原稿也放进去方便回查。”

## 读到哪儿，就从哪儿看原文

<picture>
  <source media="(max-width: 640px)" srcset=".github/same-line-mobile.png">
  <img src=".github/same-line.png" width="100%" alt="离线网页实拍。连读时看到用户想加一个导出按钮，切到完整原文，同一句话前出现 00:12 的时间戳。">
</picture>

在《改版之前》里，用户说想加个导出按钮。他每天最费时间的事，却是在三个系统间复制数据。

- **先顺着读。** 第一讲读完，下一讲自然接上。没有必答题，也不用反复点“下一篇”。
- **想查一句话。** 离线网页点「完整原文」，回到对应段落。点「返回连读」，继续刚才的思路。EPUB 可从目录进入整篇原稿。
- **想读得更深。** 需要时另加主题导读，把几篇材料放在一起看。练习和答案在独立目录里，自己决定何时打开。

[读读这三讲](examples/continuous/read.md)　·　[对照第一份原始笔记](examples/mini-demo/00-收集/001：用户说的需求不是真需求.md)　·　[看看如何跨篇对读](examples/mini-demo/study/read.md#ch2)

## 你手里有什么？

| 材料 | 可以这样说 |
| --- | --- |
| 一个文件夹的笔记 | “把这几篇按我给的顺序编成书，保留原来的图片和表格。” |
| 一场大会的整理稿 | “每场优先读讲稿，关键幻灯片放在讲到它的地方。全部课件图和总览留在原文里。” |
| 一批公众号收藏 | “把这批文章编成一本书。另做一份专题导读，帮我找出结论互相矛盾的两篇。” |
| 访谈或视频合集 | “先整理我有权使用的字幕，按集成书。原始时间戳留着，方便回听。” |

已有原稿可直接成书。需要采集、转写或生成导读时，Tome 再调用对应技能。[查看各环节的使用条件](docs/usage.md)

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

默认把 8 个技能链接到 Claude Code 的 `~/.claude/skills/`。安装完成后开新会话，用上面的例句说明要读哪些文件。已用软链接安装的用户可在仓库目录执行 `git pull --ff-only` 后重开会话。

### 用 Python 在本机出书

在仓库根目录，使用 Python 3.9 或更新版本。下面的例子自带原稿、导读和封面。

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
