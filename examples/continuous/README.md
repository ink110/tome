# 改版之前

[直接读三讲](read.md) · [EPUB 全本](https://raw.githubusercontent.com/ink110/tome/main/examples/continuous/sample.epub) · [离线阅读网页](https://github.com/ink110/tome/raw/refs/heads/main/examples/continuous/reader.zip)

虚构的产品顾问林舟遇到三次改版选择。先听他讲导出按钮的故事，再看看另一次合并为何失败。素材来自[三篇示例笔记](../mini-demo/00-收集/)，人物与数据均为演示。

网页解压后直接打开。试着在“导出按钮”那句话切到完整原文，对照时间戳，再返回连读。四章主题导读与练习在目录里。EPUB 的目录也收录了三份原文。

在仓库根目录复现，输出文件需空闲。

```bash
python3 -B tome-book/scripts/build_book.py --config examples/continuous/book.json \
  --guide examples/mini-demo/study.json --out 改版之前.epub
python3 -B tome-book/scripts/epub_reader_check.py 改版之前.epub
```

第二步另需 Java 和 EPUBCheck。只需连读和完整原文时，第一步可省略 --guide。
