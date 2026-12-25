# 从旧表单终态回执恢复兼容行为并安排两轮容错补测（历史版本 2）

本次修订的[题面](prompt.md)、[原始输入](inputs/)及[参考解与独立验收](evaluation/)仅用于复评当时的交付物。现行版的题目说明记录历次修订及验证依据。

[实跑证据](../../results/atlas-form-bridge/20261225T024130Z-atlas-form-bridge-43b6f93d/)记录了 completed，耗时 189.422 秒，得分 9/9。该次不计入定稿成绩。

~~~sh
python -X utf8 bench.py check atlas-form-bridge
python -X utf8 bench.py grade atlas-form-bridge --workspace "results/atlas-form-bridge/20261225T024130Z-atlas-form-bridge-43b6f93d/workspace"
~~~
