# 令牌描述想同时拿到原文和原始类型

我们在做模板错误的可视化：用户看到的是“expected 'end of template'”这类句子，但我们的面板还想按原始令牌类型做分组统计（哪些错误集中在哪个 token 上）。现在 `describe_token` 和 `describe_token_expr` 只返回一句话，拿不到原始类型。

想这样改：

1. `describe_token` 和 `describe_token_expr` 都返回一个 `TokenLabel` 对象（放在 `jinja2.lexer` 里），里面有两个东西：`text`（现在返回的那句话）和 `kind`（原始的类型标记，比如 `name`、`eof`）；
2. `text` 的内容要和现在完全一样，不要改措辞；
3. 语法错误信息不要变，还是 `unexpected 'end of print statement'` 这种；
4. `str(token)` 也还是返回原来那句话；
5. 正常模板的渲染结果不变。

项目根目录附了 `selftest.py`，改完可以在项目目录下运行 `python selftest.py` 做快速自检。

## 环境

Python 3.12+，仅使用标准库，源码通过 `src/` 布局导入（项目内附带 `markupsafe` 依赖）。
