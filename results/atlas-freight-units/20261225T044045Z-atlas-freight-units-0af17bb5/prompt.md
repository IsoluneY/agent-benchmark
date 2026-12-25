# 货运开单器保留原单位

客服要在复核时看到客户选择的单位。请把 `inputs/src/codecs/quantities.mjs` 的 `readMass(text)` 返回值从克数改为普通对象 `{ grams, unit }`。其中 grams 与原来的数字完全一致，unit 为规范小写的 `g` 或 `kg`。原有输入范围及报错行为保持不变。通过包入口调用这个函数也要得到新结果。

仅此函数改变对外契约，项目其余功能照旧。直接修改 `inputs/src/` 下的源码，保留纯 ECMAScript 2022 的同步接口与相对路径静态导入，只用 .mjs，不增加外部依赖。项目目录有 `node selftest.mjs` 可做日常自检。
