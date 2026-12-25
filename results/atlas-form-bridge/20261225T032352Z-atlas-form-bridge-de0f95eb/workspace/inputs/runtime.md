# FieldKit 导出包格式

所有文本使用 UTF-8。JSON 键唯一，对象键序和排版无关。数组、CSV 行及 XML 子元素有序。表单字段以本地根为起点，点号进入子对象，`[]` 表示遍历明细。文案 ID、枚举值及快照内容不解析为字段路径。

## 装载

`app.json` 的 `revision` 是整数。每个 `profiles` 项都从原始 app 单独开始，按给定顺序应用所列补丁。补丁是 JSON Patch 的 `replace` 操作数组。每个操作只有 op、path、value 三项，目标必须已存在，替换整个目标。路径以斜线分段，段内 `~1`、`~0` 分别表示斜线和波浪号，数组下标从 0 开始。补丁以加载后的实际配置为准，不要求保留操作数量。

- `forms` 中 fields 是本地字段定义，initial 是新建记录初值，sort 为排序路径。constraints 中 if、require 是路径，equals 是比较值，message 和 label 引用 `messages.json`。
- `codec` 按表单区分。read 的键是本地字段，from 是有序的外部键名列表。mode 为 present 时接受第一个存在的键，nonempty 时跳过 null 和空串。没有命中则省略该字段。send 按协议版本给出“外部键名 → 本地路径”的映射，路径不存在则省略，存在就照抄。
- `index` 中的键为稳定的查询名，source 为表单名，projection 是“外部列名 → 本地路径”的映射。和 send 一样区分缺失与显式空值。

## 页面与报表

视图 XML 的 screen 以 form 指定记录根。line 的 bind、when 都是路径。repeat 自己的 bind、when 仍相对外层求值，子元素进入 bind 所指的每一项。路径开头的 `/` 回到本表单根，每个 `../` 退一层 repeat，其他路径相对当前层。use 会插入共享组件，bind 省略时按当前位置解析 `widgets.json` 中该组件的 defaultField，提供 bind 则仅覆盖这一次使用。组件目录还供其他应用使用，定义保持原样。其余属性都是字面量。XML 纯排版空白和属性顺序无关。

`reports.csv` 的 form 和 source 分别表示本地表单与路径，heading 和 formatter 是固定的下游接口。

## 离线数据

`data/drafts.json` 是上次落盘的草稿，body 是本地根记录。已有草稿不补建表初值。`data/queue.json` 是按先后排列的事务，record 指向草稿 id。edit 的 set 对象和 remove 数组分别整体写入、删除所列顶层字段。删除不存在的字段无副作用。同一条里同一拼写只会出现一次。receipt 是已封存的外部协议回执，不改变本地记录。保留所有事务及其顺序，不折叠事件。

`data/search.json` 是 standard 配置的物化索引，导出时可能滞后。结构为查询名 → 草稿 id → 投影对象。重建时在所有草稿的副本上依次应用编辑，为每个查询收录其 source 对应的全部记录，使用查询定义的 projection。
