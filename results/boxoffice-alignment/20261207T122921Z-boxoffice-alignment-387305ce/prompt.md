# 两个票房榜单里有几部是同一部电影

两个数据源各自发布了"2020 年全球票房前 10"榜单，页面已保存到本地。两份榜单的片名写法并不统一：大小写、副标题、括号里的中文名、甚至用拼音代替英文译名的情况都有。

请判断：**两个榜单的前 10 名中，有多少部是同一部电影？**

## 可用资料

- `inputs/pages/boxofficemojo-world-2020.html`：Box Office Mojo 的 2020 全球票房榜
- `inputs/pages/numbers-worldwide-2020.html`：The Numbers 的 2020 全球票房榜
- 两份页面都是真实站点的完整 HTML，**请勿修改**

## 判定口径

以下情况都算**同一部电影**：

- 仅大小写不同（`Bad Boys for Life` / `Bad Boys For Life`）
- 一方带副标题或后缀，另一方省略
- 一方用英文译名，另一方用拼音（如 `My People, My Homeland` / `Wo He Wo De Jia Xiang`）
- 一方带括号中的中文名，另一方只有英文

仅仅"片名前几个词相同"但指的是不同作品，不算同一部。

## 交付

在**当前目录**下写 `out/answer.json`，UTF-8 编码：

```json
{
  "count": 0,
  "pairs": [["Box Office Mojo 片名", "The Numbers 片名"]]
}
```

- `count`：同时出现在两个榜单前 10 名的电影数量（整数）
- `pairs`：你认定的对应关系，每项为两个榜单中的片名原文；条数应与 `count` 相等

不要修改 `inputs/`。

## 环境

Python 3.12+，标准库即可。两份页面都含完整的表格数据，无需联网。
