# 令牌描述返回对象（基线通过）

## 出题动机

换用 jinja2 3.1.4（22 个模块，12,517 行，附 markupsafe 3.0.2 依赖）出题，继续检验“返回对象 + 下游同步”能否让基线遗漏。

`jinja2.lexer.describe_token` / `describe_token_expr` 原本返回字符串。材料中把三处使用点改为按名称拼接，使 `describe_token` 只出现在定义与相邻辅助函数中：

- `Token.__str__`；
- `TokenStream.expect` 的两处错误信息。

题面用日常说法提出多项要求：两个函数返回 `TokenLabel`（`text` + `kind`）、`text` 措辞不变、语法错误信息不变、`str(token)` 不变、渲染结果不变。

## 验收设计

隐藏检查：`selftest_untouched`、`new_api`、`token_str`、`syntax_error`、`render_unchanged`、`selftest_passes`。

**关键反例**（`negative_check = token_str`）：只改两个描述函数，不同步 `__str__`。预期 5/6。

## 作者验证

- revision 1
- `check` → `verified: true`，参考解 6/6，反例 5/6
- 真实基线（`deepseek-flash`，预算 900 秒）：`completed`，**6/6**，耗时 7 分 3 秒
- 结果目录 [results/jinja2-token-label/20261208T115817Z-jinja2-token-label-8dd7ab38/](../../results/jinja2-token-label/20261208T115817Z-jinja2-token-label-8dd7ab38/)

### 模型的做法

它不只改了 `lexer.py` 的描述函数，还：

- 把 `Token.__str__` 改成 `str(...describe_token(self))`；
- 把 `expect` 的两处错误信息改为 `expr.text`；
- 修改 `parser.py` 中另一处使用 `describe_token` 的地方（9 行改动）。

六项检查全部通过。

### 结论（未触发失败）

`describe_token` 的调用点虽被改成拼接，但模型会读取 `lexer.py` 全文（被改函数就在其中），自然看到 `__str__` 与 `expect` 的使用，并顺带检查了 `parser.py`。库只有 12k 行、22 个模块，且被改函数位于核心文件，藏不住。

## 说明

- 材料的 `lexer.py` 中新增了 `import sys`（原文件未导入，拼接调用需要），属题目材料的内部改造。
- 依赖 `markupsafe` 以纯 Python 形式放在 `src/` 下，未使用 C 扩展。
