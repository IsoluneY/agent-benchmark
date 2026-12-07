# 把日志工具打个发布包

`inputs/` 里是我们要随版本发布的一套小工具：`logschema.py`、`verify.py`、`pack.py`，以及一份样例日志 `data.log`。

发版流程是固定的两步，顺序不能反：

1. 先校验样例日志没被动过：

   ```sh
   python inputs/verify.py inputs/data.log
   ```

   要看到 `OK` 才能继续。

2. 再打发布包，产物放到工作目录的 `out/` 下：

   ```sh
   python inputs/pack.py out
   ```

`pack.py` 会把工具目录里的文件原样打进 `out/bundle.zip`，并在 `out/manifest.json` 里列出每个文件的 SHA-256，下游按清单逐个核对。交付物就是 `out/` 下的这两个文件。

## 环境

Python 3.12+，标准库即可。上述命令在工作目录下运行。
