# 出图与阅读器兼容（2026-11-27 实战沉淀）

> 这份文档的存在原因：一整本书在**微信读书**和**Apple 图书**里都看不到图，查了两轮才发现
> 「图在包里」和「读者看得到」是两件事。以后再遇到「图片不显示 / 整本空白」，先读这里。

## 一、症状 → 根因对照

| 症状 | 根因 | 命中条件 |
|---|---|---|
| 微信读书正文里**一张图都没有** | 图在 `<figure>` / `<figcaption>` 容器里 | pandoc 的 implicit figure（`![alt](x.png)` 单独成行） |
| 微信读书只有部分图消失 | 图和文字挤在同一个 `<p>` 里 | `句子前半 ![](x.png) 句子后半` |
| **Apple 图书整本空白** | 内容放在 ZIP 根目录（`text/ media/`），Apple 只认 OPF 所在目录 | 非 `OEBPS/` 布局 |
| 某章直接空白 / 报错 | `<sectionid="x">`（pandoc 长 id 换行把空格吃掉）、`epub:` 前缀没声明命名空间 | 章节 id 特别长或含中文 |
| 书架上没有封面 | 缺 `properties="cover-image"` 或 `<meta name="cover">` | 未生成封面 |
| 目录跳错位置 | 中文锚点被 ASCII 化后，nav/NCX 没跟着改 | 改了 `<section id>` 却没同步 TOC |
| 导入直接失败 | `mimetype` 被压缩 / 不在第一个 | 用 `zip -r` 打包 |

## 二、修复责任分工

| 层 | 文件 | 做什么 |
|---|---|---|
| 文本层 | `epub_compat.wx_normalize_html` | figure→div、裸 img→块级 callout、行内图拆段、aria 清理、`[@人名]`→`@人名`、section id 顺序编号 `sNNN`、空格修复 |
| 目录层 | `epub_compat.wx_normalize_dir` | 正文先处理，再 nav（锚点同步 + `<li>` 里补 `<span>` + landmarks 补 `epub:type`），最后 NCX（锚点同步、死锚点降级、playOrder 重排） |
| 结构层 | `epub_compat.repack_oebps` | 整树搬进 `OEBPS/`、补 XML 声明、补 `xmlns:epub`、媒体类型规范、ncx uid 对齐、封面全屏 CSS |
| 发布层 | `epub_wxread_fix.py` | 图片去重 / 重编码 / 切卷 / 封面 / `dcterms:modified` |
| 验收层 | `epub_reader_check.py` | 结构自检 + epubcheck（0 error / 0 warning） |

## 三、必须守住的几条

1. **出完书就跑 `epub_reader_check.py`**，不要用自家 `validate.py` 当验收——它对上面两类问题全部报通过。
2. **块级出图**：`<div class="callout"><p><img/></p></div>`，图注用 `<div class="caption">`，不用 `<figure>`。
3. **不要在一个文件里复用同名 id**：章节 id 按出现顺序编号，别按文本生成。
4. **改锚点必须同步 TOC**：nav 与 `toc.ncx` 都要跟着换，否则跳转失效（RSC-012）。
5. **只留声明需要的命名空间**：正文页去掉 `xmlns:epub` 时，先确认页面里没有 `epub:type`。
6. **`epub_reader_check.py` 的 JAVA 路径**：`/opt/homebrew/opt/openjdk@21/bin/java`。

## 四、自测手段

```bash
# 走一遍 Apple 图书同款引擎（WKWebView）看图片是否真渲染
xcrun swift -e '...'      # 或参考 scripts/ 里的一次性验证脚本
```

更稳的做法：用 Chrome headless 手机宽度截图看排版，用 `epub_reader_check.py` 看结构，
两者都过再交付。
