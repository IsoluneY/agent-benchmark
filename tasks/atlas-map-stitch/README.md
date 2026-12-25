# 展馆巡检车地图拼接与转弯验收（历史版本 1）

本次修订的[题面](prompt.md)、[原始输入](inputs/)及[参考解与独立验收](evaluation/)仅用于复评当时的交付物。现行版的题目说明记录历次修订及验证依据。

[实跑证据](../../results/atlas-map-stitch/20261225T022757Z-atlas-map-stitch-2bfe3986/)记录了 completed，耗时 85.485 秒，得分 8/8。该次不计入定稿成绩。

~~~sh
python -X utf8 bench.py check atlas-map-stitch
python -X utf8 bench.py grade atlas-map-stitch --workspace "results/atlas-map-stitch/20261225T022757Z-atlas-map-stitch-2bfe3986/workspace"
~~~
