# 评测结果

提交题目时，将每次真实基线的结果一起提交到本目录，报告可直接从这里汇总。失败、超时、预算耗尽和复测均保留各自的运行目录。

```sh
python -X utf8 bench.py export "runs/RUN_ID"
```

把 `RUN_ID` 换成终端打印的目录名。命令生成 `results/<题目ID>/<运行目录>/`，包含运行配置、状态与评分、请求记录、题面、压缩轨迹 `trace.jsonl.gz`、诊断 `stderr.txt` 和保存的 `workspace/`。原有文件名与内容在产物中保持一致，可用 `grade --workspace` 复评。无法产生评分的运行可能缺少 `score.json`。

导出会检查常见凭据并隐去轨迹中的本机用户目录。提交前查看导出内容，确认材料可公开分享。压缩轨迹可以用 Python 的 `gzip` 模块解压。`config.json` 的 `mode` 区分模拟检查和真实模型，汇总正式实验时采用 `live` 记录。

```sh
git add tasks/TASK_ID results/TASK_ID
```

将 `TASK_ID` 换成题目 ID。每条结果由运行目录唯一标识，保留当时的配置、题目 revision 和代码提交。题目修订或基线配置变化后，新结果使用新的目录名。
