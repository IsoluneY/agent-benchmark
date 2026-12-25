# 从旧表单终态回执恢复兼容行为并在受限脚本库中安排两轮纠错补测（历史版本 3）

本次修订的[题面](prompt.md)、[原始输入](inputs/)及[参考解与独立验收](evaluation/)仅用于复评当时的交付物。现行版的题目说明记录历次修订及验证依据。

[实跑证据](../../results/atlas-form-bridge/20261225T031001Z-atlas-form-bridge-7ec7a1b2/)记录了 timeout，耗时 303.328 秒，得分 0/10。该次不计入定稿成绩。

~~~sh
python -X utf8 bench.py check atlas-form-bridge
python -X utf8 bench.py grade atlas-form-bridge --workspace "results/atlas-form-bridge/20261225T031001Z-atlas-form-bridge-7ec7a1b2/workspace"
~~~
