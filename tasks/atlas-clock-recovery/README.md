# 分拣相机调相日志恢复与去重归属审计（历史版本 2）

本次修订的[题面](prompt.md)、[原始输入](inputs/)及[参考解与独立验收](evaluation/)仅用于复评当时的交付物。现行版的题目说明记录历次修订及验证依据。

[实跑证据](../../results/atlas-clock-recovery/20261225T030517Z-atlas-clock-recovery-dc95d8d1/)记录了 timeout，耗时 304.203 秒，得分 0/9。该次不计入定稿成绩。

~~~sh
python -X utf8 bench.py check atlas-clock-recovery
python -X utf8 bench.py grade atlas-clock-recovery --workspace "results/atlas-clock-recovery/20261225T030517Z-atlas-clock-recovery-dc95d8d1/workspace"
~~~
