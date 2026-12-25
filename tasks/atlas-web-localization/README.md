# 法语预约页的跨站接力与无障碍键位切换（历史版本 2）

本次修订的[题面](prompt.md)、[原始输入](inputs/)及[参考解与独立验收](evaluation/)仅用于复评当时的交付物。现行版的题目说明记录历次修订及验证依据。

[实跑证据](../../results/atlas-web-localization/20261225T025240Z-atlas-web-localization-9c7e2741/)记录了 timeout，耗时 302.297 秒，得分 10/11。该次不计入定稿成绩。

~~~sh
python -X utf8 bench.py check atlas-web-localization
python -X utf8 bench.py grade atlas-web-localization --workspace "results/atlas-web-localization/20261225T025240Z-atlas-web-localization-9c7e2741/workspace"
~~~
