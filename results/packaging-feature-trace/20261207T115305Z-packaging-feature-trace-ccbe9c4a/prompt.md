# 为 packaging 的新功能建立溯源表

团队准备升级 `packaging`。评审时需要一份对照表：每条新能力对应哪个公开 API、定义在哪个模块、写在哪份文档里。现在只有一堆文档和源码，还没有这张表。

## 可用资料

- `inputs/project/docs/`：20 份 rst 文档（含 `markers.rst`、`ranges.rst`、`tags.rst`、`specifiers.rst` 等）
- `inputs/project/CHANGELOG.rst`：完整变更日志，**26.4 一节列出了本次新增的能力**
- `inputs/project/src/packaging/`：源码（22 个模块，约 13,600 行）
- `inputs/project/LICENSE`：上游许可

## 任务

为下面 5 条能力描述，找到对应的**公开 API 名**、**定义它的模块文件**、**说明它的文档文件**：

1. 把环境标记编译成可复用的求值器，避免对同一环境反复解析
2. 用显式的上下界直接构造一个版本区间
3. 把区间端点移动到已知版本上
4. 描述两个版本区间之间关系（包含 / 不相交 / 重叠）的枚举类型
5. 取当前解释器的 ABI 标签

## 交付

在**当前目录**下写 `out/trace.csv`，UTF-8 编码，恰好 6 行（表头 + 5 条）：

```csv
id,api,module,doc_file
1,api_name,packaging/example.py,docs/example.rst
2,...
```

- `id`：1–5，与上面的描述编号严格对应
- `api`：只写 API 名本身（如 `from_bounds`），不要带类名前缀，不要带括号
- `module`：**定义**该 API 的文件，格式 `packaging/xxx.py`（不是调用它的文件）
- `doc_file`：说明该 API 的 rst 文件，格式 `docs/xxx.rst`

不要输出额外行或列，不要修改 `inputs/`。

## 环境

Python 3.12+，标准库即可。
