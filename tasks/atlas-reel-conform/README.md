# 从多层代理剪辑回溯原片并生成回套单（历史版本 1）

本次修订的[题面](prompt.md)、[原始输入](inputs/)及[参考解与独立验收](evaluation/)仅用于复评当时的交付物。现行版的题目说明记录历次修订及验证依据。

[实跑证据](../../results/atlas-reel-conform/20261225T022449Z-atlas-reel-conform-44220c2e/)记录了 completed，耗时 35.328 秒，得分 6/6。该次不计入定稿成绩。

~~~sh
python -X utf8 bench.py check atlas-reel-conform
python -X utf8 bench.py grade atlas-reel-conform --workspace "results/atlas-reel-conform/20261225T022449Z-atlas-reel-conform-44220c2e/workspace"
~~~
