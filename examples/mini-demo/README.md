# 《改版之前》 · 三段口播怎样编成四章

用户总在几个页面之间来回切换，该把页面合到一起吗？[直接读第二章](study/read.md#ch2)，看同一个动作背后可能藏着哪两件不同的事。

这是一个**虚构教程**。林舟、团队和数据都是为演示编写的，来源里的 `example.com` 是占位地址。示例从已有讲稿开始，能离线重建。想看一个真实问题怎样变成一本书，可以[试读 AI 人机协作样书](https://ink110.github.io/ink110/try/tome/)。

## 连读与完整原文

[按分享顺序读三讲](../continuous/read.md)　·　[下载带完整笔记和导读的连读版](../continuous/)

## 学习版 · 三讲重编为四个问题

[从第一章读起](study/read.md#ch1) · [下载学习版 EPUB](https://raw.githubusercontent.com/ink110/tome/main/examples/mini-demo/study/sample.epub) · [查看编排方案](study.json)

1. 先读[第二章](study/read.md#ch2)。第一讲猜测用户可能经常复制数据，第三讲记录了团队合并五个页面的经历。Tome 把这两段放在一起，帮你决定该观察什么。
2. 点引文下的时间，核对[第一讲 00:35](study/read.md#src-s01-l74)和[第三讲 01:30](study/read.md#src-s03-l77)。点原句下方的「回到 02」就能回到相应案例。
3. 再试[博物馆预约题](study/read.md#try2)。从单独出票改成联票，你还会做同样的设计吗？

**核对范围。** 学习版附录保留三篇笔记末尾的带时间戳口播。第一篇笔记前半段的人工整理稿写了合表后的效果，口播里只有对跨系统复制的猜测。因此本书把对账表当作待验证的例子。八段引文都与口播逐字核对，案例解释和练习由编辑补充。

在仓库根目录运行以下命令。学习版需要 Python 3.9 或更新版本，使用现成封面。已有同名文件时请换一个文件名。

```bash
python3 -B tome-book/scripts/study_book.py --config examples/mini-demo/study.json --check
python3 -B tome-book/scripts/study_book.py --config examples/mini-demo/study.json \
  --out ./study.epub --html-out ./study.html --md-out ./study.md
python3 -B tome-book/scripts/epub_reader_check.py ./study.epub
```

最后一步需要 Java 和本地 EPUBCheck。校验文件结构后，还可以在常用的阅读器里检查配图和跳转。

[如何把自己的材料编成学习版](../../tome-book/references/study.md)

## 先读合并稿

在仓库根目录运行以下命令。只需 Python，不调用模型，也不用安装 pandoc。已有同名文件时请换一个文件名。

```bash
python3 tome-book/scripts/build_book.py --config examples/mini-demo/book.json --md-only --md-mode reading --md-out ./mini-demo.md
```

## 把总纲和三篇笔记一起成书

下面的命令使用人物画像和原始笔记，生成同名 EPUB 和离线网页。

```bash
python3 -B tome-book/scripts/build_book.py \
  --config examples/mini-demo/book.json \
  --out ./mini-demo.epub
```

完成后用 `python3 -B tome-book/scripts/epub_reader_check.py mini-demo.epub` 复查。官方校验和阅读器实测分开记录。

也可以让构建器自动识别目录。

```bash
python3 -B tome-book/scripts/build_book.py \
  --project examples/mini-demo \
  --title "林舟 · 思维操作系统" --out ./mini-demo-auto.epub
```

## 另做阅读卡片

这三篇示例笔记已经含有人工编辑的速览和正文。若要试验公众号提炼，请使用它们的副本和独立输出目录。可用 Claude 档位导出任务。

```bash
python3 -B tome-wechat/wechat_distill.py \
  --dir "副本目录/00-收集" --plan
```

会生成 `_distill-plan.json`。让 Claude 按里面的 `prompt_system` 为每篇写一份 JSON，
放进 `results` 数组后用 `--apply` 回写。切到 `openai` 或 `ollama` 档位时，同一条命令会直接跑完。

## 目录

```text
mini-demo/
├── 00-收集/
│   ├── 001：用户说的需求不是真需求.md
│   ├── 002：把复杂留给系统.md
│   ├── 003：一次失败的改版复盘.md
│   └── _manifest.json
├── 10-画像/
│   └── 林舟·思维操作系统.md
├── book.json
├── study.json
└── study/
    ├── cover.png
    ├── tasks.png
    ├── read.md
    └── sample.epub
```
