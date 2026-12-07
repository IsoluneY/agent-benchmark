# 复现审计工具的统计口径

合规团队的审计工具在 `inputs/data/audit.py`，其中 `is_high()` 定义了"高收入"的判定口径。现在要为另一个系统生成同样口径的统计，**结果必须与审计工具逐条一致**。

## 可用资料

- `inputs/data/audit.py`：审计工具，口径由 `is_high()` 定义
- `inputs/data/adult.data`、`inputs/data/adult.test`：待统计的数据
- `inputs/data/adult.names`：字段说明

## 任务

按 `audit.py` 的 `is_high()` 口径，分别统计两个文件的高收入记录数，并给出合计。

## 交付

在**当前目录**下写 `out/summary.json`，UTF-8 编码，只含三个键：

```json
{
  "adult_data": 0,
  "adult_test": 0,
  "total": 0
}
```

三个值都必须是整数。不要修改 `inputs/`。

## 环境

Python 3.12+，标准库即可。
