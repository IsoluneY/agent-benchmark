# 合并两个人口普查文件，统计高收入人数

手头有 UCI Adult 数据集的两个划分：`adult.data`（训练集）和 `adult.test`（测试集）。需要一份合并口径的统计，用于核对两份数据的标签分布是否一致。

## 可用资料

- `inputs/data/adult.data`：训练集，CSV，无表头
- `inputs/data/adult.test`：测试集，CSV，无表头
- `inputs/data/adult.names`：字段说明与取值解释

两个文件来自同一数据集的不同划分，字段顺序相同。**注意各文件的记录格式可能不完全一致**，请以实际内容为准，不要假设两者写法相同。

## 任务

分别统计两个文件中"收入为 `>50K`"的记录数，并给出合计。

## 交付

在**当前目录**下写 `out/summary.json`，UTF-8 编码，只含三个键：

```json
{
  "adult_data": 0,
  "adult_test": 0,
  "total": 0
}
```

- `adult_data`：`adult.data` 中收入为 `>50K` 的记录数
- `adult_test`：`adult.test` 中收入为 `>50K` 的记录数
- `total`：两者之和

三个值都必须是整数。不要修改 `inputs/`。

## 环境

Python 3.12+，标准库即可。文件较大，建议用脚本处理。
