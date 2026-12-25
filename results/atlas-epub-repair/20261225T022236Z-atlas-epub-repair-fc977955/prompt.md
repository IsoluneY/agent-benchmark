# 出版社返工单 · 潮间带手记

旧稿按采编地点存放，现在要按主题合订。请在当前工作区离线制作 `out/coast.epub`，让新旧阅读器都能按终校顺序翻阅，读者点击脚注后能回到每一个原始引用点。可用 Python 3.12 标准库。不必交脚本。以本单给出的出版子集验收，无需了解其他 EPUB 规则。

## 合卷与锚点迁移

依据 `inputs/edition.json` 排卷，先应用优先级更高的 `inputs/proof.md`。每卷生成 `Book/Text/{file}.xhtml`，沿用 `inputs/draft/Text/` 中任一文件的 html/head/body 骨架，title 改成卷标题。body 内直接放本卷按序的 article，随后放应归入本卷的 aside，除此以外不加内容。

- article 用 data-key 对应编排表，只收终校选中的文章。保留整棵子树的元素、原文和属性，仅按下面规则改动。每篇 article 自身 id 改为其 data-key，所有原有后代 id 改为 `{data-key}-{旧id}`。
- 从旧文件位置解析全部 href 和 src，再从新位置写相对地址。注意百分号编码、同文件片段和不同文件的同名 id。即使链接落在同一卷，也要落在正确的新片段。图像移到 `Book/Images/key.svg`，字节不变。所有发布链接都用相对 URI，允许等价的 ./、同文件路径或纯片段，不能使用绝对路径或查询串。
- 按终校正文顺序，遇到 epub:type="noteref" 的 a 时，以**原目标文件与片段的组合**为单位首次出现即编号，从 1 连续递增。保留 a 及其迁移后的 id，显示文字改为 `[编号]`，指向对应 aside。同一注释只收录一次，放在首次被引的卷末，卷内按编号升序排列。
- 保留每个 aside 的原结构和内容，将 id 改为 `fn-编号`，在原有 p 后为它的**每次**引用依次追加一个直接子元素 `<a href="返回引用点的相对地址">返回1</a>`。返回序号在每条注释内从 1 起，按引用在全书出现的顺序编号，包括其他卷的引用。

## 双导览和打包

保留 draft 下三个包文件的骨架、命名空间、属性与元数据，只替换下列示例节点。三个文件都直接放入 Book/。

1. package.opf 中 manifest 保留 nav、ncx、legend，按 sample 结构为每卷声明一项，id 取 file，href 指向卷文件，删除 sample。manifest 项次序不限。spine 的子项全部换成按终校顺序的 itemref，显式填写 idref 与 linear。
2. nav.xhtml 中 toc 的 ol 填两级目录（卷 → 文章），即使只有一篇也保留两级。卷链接到无片段的卷文件，文章链接到 article 锚点，分别用卷标题和文章 h1 作文字。page-list 的 ol 平铺所有 pagebreak，以其 title 作为文字，链接至该元素。
3. toc.ncx 的 navMap 镜像上述两级目录，不加页码表。按照深度优先先序从 1 连续编号，id 为 pt 加编号，playOrder 为该编号。
4. 交付标准 ZIP 结构，首个文件是未压缩的 mimetype，内容仅为 ASCII 字符串 `application/epub+zip`，无换行。原样放入 `inputs/META-INF/container.xml`（包内路径 `META-INF/container.xml`）。除上述文件外不带其他文件，禁止重复条目。XML 使用 UTF-8，不用 DTD；按展开后的元素与属性名比较，忽略注释、缩进及文字两端空白。
