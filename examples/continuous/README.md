# 改版之前

[直接读三讲](read.md) · [EPUB 全本](https://raw.githubusercontent.com/ink110/tome/main/examples/continuous/sample.epub) · [离线阅读网页](https://github.com/ink110/tome/raw/refs/heads/main/examples/continuous/reader.zip)

用户说想加导出按钮，林舟猜测他也许每天都在几个系统之间复制数据。后来在另一段分享里，林舟谈起团队把五个页面合成一个工作台，两周后活跃度却掉了三成。要解决来回切换的麻烦，先看用户到底在做什么。

这是[三篇示例笔记](../mini-demo/00-收集/)编成的**虚构教程**。林舟、团队和数据均为演示。想看真实问题的研究过程，可以[试读 AI 人机协作样书](https://ink110.github.io/ink110/try/tome/)。

## 试试三种读法

- **连读**按原顺序读三段口播。网页解压后打开 `改版之前.html` 即可离线使用。
- **完整原文**保留笔记里的人工整理和带时间戳的口播。可以在第一讲提到导出按钮时切换过去，核对 00:35 的「可能」。人工整理稿写了合表效果，口播没有提供这样的结果。
- **主题导读**按四个问题重排。打开[第二章](../mini-demo/study/read.md#ch2)，看如何区分需要合表的假设和需要切换任务的观察，再试一道[博物馆预约题](../mini-demo/study/read.md#try2)。

## 在自己的电脑上重建

在仓库根目录复现，输出文件需空闲。

```bash
python3 -B tome-book/scripts/build_book.py --config examples/continuous/book.json \
  --guide examples/mini-demo/study.json --out 改版之前.epub
python3 -B tome-book/scripts/epub_reader_check.py 改版之前.epub
```

第二步另需 Java 和 EPUBCheck。只需连读和完整原文时，第一步可省略 --guide。
