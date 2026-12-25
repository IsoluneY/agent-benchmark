# 收回烫箔配色读取器

手帐图章工坊准备精简开放给插件的接口。请把 `src/stock/colors.mjs` 的 `loadFoil` 实现和它专用的解析规则移到 `src/internal/foil.mjs`，在那里仍能按原名具名导入。调用参数、结果和异常行为不变。

原模块和对外目录 `src/catalog.mjs` 均不再导出 `loadFoil`。保留其余公开接口和项目现有功能。

在工作区 `inputs/src/` 直接改源码。沿用纯 ES2022 模块、相对路径静态导入和同步函数，不使用宿主 API 或外部依赖。项目的快速检查可运行 `node inputs/selftest.mjs`。
