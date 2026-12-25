# 条幅测量结果改为具名字段

编辑器升级时想消除对数组下标的依赖。请把 `src/tools/ribbon.mjs` 中的 `measureRibbon` 从返回 `[width, stops]` 改为返回只有 `width`、`stops` 两个字段的普通对象。入参、数值、单位和错误行为不变。原有公开导出位置都能用到新返回值。项目其余功能和接口保持兼容。

直接改工作区 `inputs/src/` 的源码。仍使用纯 ES2022、相对路径静态导入和普通同步函数，不依赖外部包或宿主 API。项目附带的快速自检可在仓库根目录运行 `node inputs/selftest.mjs`。
