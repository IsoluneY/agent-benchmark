# 博物馆预约机 · 法语无脚本版上线

请把 `inputs/` 中的英语原型和场次导出合成为一份可直接交给终端的法语预约表单，写到 `out/booking.xhtml`。既要保留后端提交协议，也要让键盘用户在重复行中准确定位控件。请离线处理，可用 Python 3.12 标准库。先读终校单 `release.md`，它的优先级最高。

## 页面与控件

以 shell.xhtml 为骨架，lang 和 xml:lang 均改成 fr-CA，隐藏的 locale 值同步更新。将 slots.json 的每个场次按 order 升序复制一份 row.xhtml，作为 div#slots 的直接子项。其余节点、顺序、命名空间、样式、属性和值保持原样，只应用明确要求的改动。

- 组件内每个本地 id 都加上前缀 `场次代码-`，例如 S2-qty。同步改写 for、片段 href 以及 aria-labelledby、aria-describedby 中的本地引用，保持词序。壳页面的全局引用保持原样，所有引用应可解析。
- 每行 legend 内 offer 的 value 设为场次代码，name 不变。其余三个控件 name 从字段名改成 `visits[场次代码][字段名]`。qty 只给与导出值一致的 option 加 selected，tour 根据布尔值设置 checked，memo 的 value 填对应初值。不能翻译接口字段和提交值。
- open 行正常启用。self 行在 tour 复选框上加 disabled，closed 行只在 fieldset 上加 disabled。只读与禁用不同。布尔属性出现即为真，假时删除，真值可用空字符串或属性名。
- 终端按文档顺序提交，禁用的 fieldset 仍提交第一个 legend 中的隐藏控件。只读值照常提交，未勾选及禁用复选框不提交，只提交被点击的提交按钮。注意表单外使用 form 属性的关联控件。验收会检查默认状态及修改控件后的行为，交付物只需静态页面。

## 文案

catalog.tsv 以制表符分隔，按 key 替换所有 data-msg 指定的元素文字及 data-ph 指定的 placeholder，渲染后删除这两个标记。忽略 draft。对每个 key 按下述优先级选第一条匹配的记录。

1. 行内依次查场次代码、mode、row、all 四种 scope，壳页面只查 all。
2. 在同一 scope 内先查 fr-CA，再查 fr。命中 clear 则按终校移除属性。
3. 将花括号中的字段替换成该场次的终校值。保留重音、标点和大小写，特殊字符按 XML 转义。

## 热键

kiosk 的两类用户共用同一张键位表。为每个有效启用的 qty、tour、memo 控件自身分别写一个小写 accesskey，其他行内节点不设热键。使用 keypad.csv 中对应行 preferences 的单个字母，遵守终校禁用键，整页不重复。

- 每个控件的偏好损失是所选字母在原 preferences 中的从零开始的位置。分别乘 weekday 和 weekend 的使用次数，再对所有启用控件求和，得到两个时段的总损失 W、E。
- 先最小化 `max(W,E)`，再最小化 `W+E`。所有同等最优的键位表均接受。不能按场次分别优化。

提交 UTF-8、符合 XML 语法的 XHTML，保持模板的 XHTML 命名空间，无 DTD、脚本和额外节点。验收忽略命名空间前缀、属性顺序、注释和文字两端空白。
