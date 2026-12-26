# mini-demo · 三讲成一本书

一个完全虚构的示例项目，用来验证 tome 的**成书链路**能不能在你机器上跑通。

- 人物「林舟」是虚构的，三篇口播稿是演示数据，链接指向 `example.com`，不联网。
- 目录结构与真实项目一致：`00-收集/` 放语料，`10-画像/` 放画像，`20-输出/` 放成品。
- 这里不演示采集（那一步需要 B站 cookie 或公众号链接），只演示「已有语料 → epub」。

## 连读与完整原文

[连读三讲](../continuous/read.md)　·　[构建同款双版本样书](../continuous/)

## 学习版 · 三讲重编为四个问题

[试读《改版之前》](study/read.md) · [下载样书](https://raw.githubusercontent.com/ink110/tome/main/examples/mini-demo/study/sample.epub) · [查看编排方案](study.json)

已编好的例子可以离线重建。原稿中的总纲保留在经典版，学习版的原文区只取三讲的口播稿。核对原话时按原始行匹配，案例文字为编辑转述。尝试从第二章进第三讲，再返回同一案例。

```bash
python3 -B tome-book/scripts/study_book.py --config examples/mini-demo/study.json --check
python3 -B tome-book/scripts/study_book.py --config examples/mini-demo/study.json \
  --out ./study.epub --html-out ./study.html --md-out ./study.md
```

[如何把自己的材料编成学习版](../../tome-book/references/study.md)

## 先读合并稿

在仓库根目录运行以下命令。只需 Python，不调用模型，也不用安装 pandoc。已有同名文件时请换一个文件名。

```bash
python3 tome-book/scripts/build_book.py --config examples/mini-demo/book.json --md-only --md-mode reading --md-out ./mini-demo.md
```

## 跑通成书

在仓库根目录执行：

```bash
python3 ~/.claude/skills/tome-book/scripts/build_book.py \
  --config examples/mini-demo/book.json \
  --out ./mini-demo.epub
```

完成后用 `python3 -B tome-book/scripts/epub_reader_check.py mini-demo.epub` 复查。官方校验和阅读器实测分开记录。

不指定 `--config` 也可以，构建器会自动识别目录：

```bash
python3 ~/.claude/skills/tome-book/scripts/build_book.py \
  --project examples/mini-demo \
  --title "林舟 · 思维操作系统" --out ./mini-demo.epub
```

## 跑通阅读卡片

这三篇示例笔记已经含有人工编辑的速览和正文。若要试验公众号提炼，请使用它们的副本和独立输出目录。用 Claude 档位导出任务：

```bash
python3 ~/.claude/skills/tome-wechat/wechat_distill.py \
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
└── book.json
```
