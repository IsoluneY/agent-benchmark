# 重编潮间带电子书并修复两代阅读器的导航（历史版本 1）

本次修订的[题面](prompt.md)、[原始输入](inputs/)及[参考解与独立验收](evaluation/)仅用于复评当时的交付物。现行版的题目说明记录历次修订及验证依据。

[实跑证据](../../results/atlas-epub-repair/20261225T022236Z-atlas-epub-repair-fc977955/)记录了 completed，耗时 110.422 秒，得分 8/8。该次不计入定稿成绩。

~~~sh
python -X utf8 bench.py check atlas-epub-repair
python -X utf8 bench.py grade atlas-epub-repair --workspace "results/atlas-epub-repair/20261225T022236Z-atlas-epub-repair-fc977955/workspace"
~~~
