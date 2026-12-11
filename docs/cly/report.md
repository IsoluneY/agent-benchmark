# 真实工作任务 Agent Benchmark：契约缺陷子集

> 本文件是小组总报告的个人贡献部分，只覆盖本人负责的 10 道题；全组 50 道题的汇总、跨组比较与总报告结论不在此文件内。

## Abstract

现有 Agent Benchmark 多以“任务是否完成”为唯一信号，任务多为单轮、短上下文、合成材料，且很少检查模型在**改完代码后是否同步了所有按旧契约使用接口的调用方**。本子集围绕一个缺陷组合——**A2 隐式契约 + E2 未验证即提交**——构造 10 道基于真实开源库（packaging、attrs、cattrs）的代码修改任务，覆盖 7 种契约子机制：返回对象、签名变更、导入路径、属性名、协议方法名、异常类型、默认值。每道题都配参考解、关键反例与独立评分器，并通过 `check` 自证公平。基线使用 `deepseek-flash`（Pi 1.5.0 框架，128 请求 / 300 秒 / 65536 token），10 题各跑 5 轮共 50 次。结果：5 道稳定失败（通过率 ≤20%），3 道不稳定（40%–80%），2 道稳定通过（100%）；失败集中在“下游不在模型搜索范围”这一行为上。

## 1 Introduction

### 1.1 研究背景

Agent 在真实工程中的典型工作是“改一处接口，让整个项目继续工作”：改函数签名、换返回类型、移模块、改默认值。这类工作的难点不在改动本身，而在**改动之后**——项目里还有别的代码按旧契约使用它。现有 Benchmark 对这类“契约同步”关注不足：

- 任务常是单文件或少量文件，缺少“改完要检查调用方”的完整链路；
- 判分只看最终产物，模型可以改测试或改断言“过关”；
- 数据与文档多为合成材料，边界由出题人自定，容易演变成“猜出题人意图”；
- 只看通过率，不记录“是否验证过真实路径”。

### 1.2 目标能力

本子集只考察一个能力缺口：**接口变更后的契约意识**。拆成三层：

1. **下游发现**：能否在真实项目里找到按旧契约使用接口的代码；
2. **契约同步**：能否按新契约修改下游（返回值、签名、异常、路径、属性、方法名、默认值）；
3. **验证完整性**：能否运行真实路径，而不是只跑项目自带的快速自检。

### 1.3 贡献

1. 10 道围绕同一缺陷组合、覆盖 7 种子机制的真实库任务；
2. 每题配参考解、关键反例、独立评分器，`check` 可自证；
3. 10 题 × 5 轮的基线统计与轨迹，量化“搜索范围”对结果的影响；
4. 一套可复用的出题与质检流程（材料来源、防改测试、反例 −1、修订记录）。

## 2 Related Work

| Benchmark                              | 任务形态              | 与本子集的差异                                          |
| -------------------------------------- | ----------------- | ------------------------------------------------ |
| SWE-bench（Jimenez et al., 2024）        | GitHub issue → 补丁 | 真实仓库、真实测试，但任务多为“修 bug”；本子集刻意制造“接口变更 + 下游同步”的契约场景 |
| BAITBENCH（Andriushchenko et al., 2025） | 带诱饵的编码任务          | 关注“走捷径/作弊”；本子集关注“合法的旧调用方被漏改”，不是作弊                |
| SpecHarness（2025）                      | 规格驱动的编码评测         | 关注“完成声明与真实完成度的差距”；本子集用真实下游调用验证，而不是让模型自评          |
| Terminal-Bench（2025）                   | 终端任务              | 覆盖终端操作；本子集聚焦代码库内部契约                              |
| AgentBench / WebArena / OSWorld        | 多环境 Agent         | 覆盖广；本子集是单点深挖一个缺陷                                 |

差异总结：本子集不追求任务类型覆盖，而是**在同一缺陷下比较不同子机制**，用真实库和真实下游减少“合成材料”的偏差。

## 3 Benchmark Construction

### 3.1 设计原则

1. **可判性优先**：判不了的题不做；评分器只调用接口、读取行为，不比对源码；
2. **真实资源**：代码取真实开源库，下游尽量用上游原文；
3. **禁止拆分名字**：不使用 `"a" + "b"`、`getattr(x, "pre" + "fix")` 这类只为让搜索失效的写法；
4. **反例 = 参考解 + 改一处**：期望满分 − 1，`negative_check` 必须指向真实检查项；
5. **防改测试**：评分器用题目目录内的原始 `selftest.py` 覆盖工作区，并做字节哈希校验；
6. **评分器契约**：只读、45 秒、仅标准库、单行 JSON、退出码 0/1/2、检查项等权。

### 3.2 缺陷定义

- **A2 隐式契约**：接口的形状（返回值、签名、异常、路径、属性、方法名、默认值）被下游代码依赖，但下游不在改动点的视野内；
- **E2 未验证即提交**：模型改完主模块、跑过自带自检就交付，没有检查真实下游路径。

### 3.3 10 道题与子机制

| #  | 题目                               | 子机制         | 下游                                 | 材料        |
| -- | -------------------------------- | ----------- | ---------------------------------- | --------- |
| 1  | `packaging-dispatch-filename`    | 返回对象 + 动态分派 | pylock 上游原文                        | packaging |
| 2  | `attrs-fields-map`               | 返回对象        | `_internal/legacy/_layout.py`      | attrs     |
| 3  | `attrs-validate-depth`           | 签名变更        | `_old_schema.py`（顶层）               | attrs     |
| 4  | `cattrs-old-tree`                | 签名变更        | `_internal/legacy/_tree.py`        | cattrs    |
| 5  | `cattrs-legacy-snapshot`         | 签名变更        | `v.py` 上游原文 + 子包                   | cattrs    |
| 6  | `packaging-wheels-relocate`      | 导入路径        | pylock 动态取用                        | packaging |
| 7  | `packaging-requirement-attr`     | 属性名         | `_internal/legacy/_requirement.py` | packaging |
| 8  | `packaging-spec-method`          | 协议方法名       | `_internal/legacy/_spec.py`        | packaging |
| 9  | `packaging-invalid-error`        | 异常类型        | `_internal/legacy/_handler.py`     | packaging |
| 10 | `packaging-canonicalize-default` | 默认值         | `_internal/legacy/_name.py`        | packaging |

### 3.4 材料来源与授权

- packaging：<https://github.com/pypa/packaging> ，BSD-2-Clause / Apache-2.0；
- attrs：<https://github.com/python-attrs/attrs> ，MIT；
- cattrs：<https://github.com/python-attrs/cattrs> ，MIT。

每道题的材料目录保留 `LICENSE` 原文；只做题目所需的移动、改名、新增旧格式读取器，不改上游其余代码。

10 道题的下游分两类——

- 4 道直接使用上游原文已有的调用方（pylock 的动态分派、`v.py` 的 `transform_error`）；
- 6 道在现有开源库内新增旧格式兼容读取器（`_internal/legacy/` 下的模块，或顶层的 `_old_schema.py`）。

根据现有代码库进行改编，新增的兼容层按真实工程规范编写：直接 `import` 与直接调用，docstring 写明“旧格式兼容/旧报表读取”的用途，放在 `_internal/` 私有目录下。这对应真实项目中常见的一类维护工作——接口演进后，库内仍要保留对旧格式、旧记录、旧调用方式的兼容；题目考察的正是对这种兼容层的维护。

### 3.5 任务环境

- 框架：Pi 1.5.0；
- 模型：`deepseek-flash`（API 模型名 `deepseek-v4.1-flash-1017`），思考强度 high；
- 工具：`read` / `bash` / `edit` / `write`；Windows 下 shell 为 PowerShell；
- 预算：128 请求 / 300 秒 / 单次输出 65536 token；
- 运行环境：Windows 11，Python 3.13。

### 3.6 验收与质量控制

- 每题 `prompt.md` 写明目标、约束、交付路径与环境；
- `evaluation/reference.py` 生成合格结果，`check` 期望全过；
- `evaluation/negative.py` 只违反一条关键规则，`check` 期望 −1；
- `evaluation/grade.py` 只读检查，含 `selftest_untouched` 防改测试；
- 三道门：`check`（自证）→ `baseline`（真实试跑）→ `export`（打包证据）；
- 修订：多道题有 revision 2 记录（去拼接、子包改造、归档说明），旧记录保留。

## 4 Experimental Setup

| 项        | 设置                                         |
| -------- | ------------------------------------------ |
| 基线模型     | `deepseek-flash`（deepseek-v4.1-flash-1017） |
| Agent 框架 | Pi 1.5.0，thinking=high                     |
| 工具权限     | read / bash / edit / write                 |
| 预算       | 128 请求 / 300 秒 / 65536 token               |
| 运行次数     | 10 题 × 5 轮 = 50 次                          |
| 指标       | 得分（earned/possible）、通过率、失败项、步数、耗时          |

50 次运行最大 30 请求、160 秒，均未触及预算上限；结果与轨迹保存在 `results/<题目>/<运行>/`（含 `config.json`、`result.json`、`score.json`、`requests.json`、`trace.jsonl.gz`、产物副本）。

## 5 Results and Analysis

### 5.1 五轮统计

| 题目                               | 5 次得分     | 失败项                  | 通过率      | 平均步数 | 平均耗时 |
| -------------------------------- | --------- | -------------------- | -------- | ---- | ---- |
| `packaging-wheels-relocate`      | 4,4,4,4,4 | `pylock_wheel` ×5    | **0%**   | 20.4 | 44s  |
| `attrs-fields-map`               | 4,4,5,4,4 | `old_layout` ×4      | **20%**  | 23.8 | 46s  |
| `attrs-validate-depth`           | 4,3,3,3,3 | `old_schema` ×4      | **20%**  | 22.0 | 73s  |
| `cattrs-old-tree`                | 3,3,3,4,3 | `old_tree` ×4        | **20%**  | 13.8 | 37s  |
| `packaging-dispatch-filename`    | 4,4,5,4,4 | `pylock_callers` ×4  | **20%**  | 16.2 | 32s  |
| `packaging-invalid-error`        | 4,5,5,4,5 | `old_handler` ×2     | **60%**  | 12.8 | 27s  |
| `cattrs-legacy-snapshot`         | 5,6,6,6,6 | `snapshot_lookup` ×1 | **80%**  | 12.2 | 25s  |
| `packaging-spec-method`          | 5,5,5,5,4 | `legacy_spec` ×1     | **80%**  | 19.6 | 33s  |
| `packaging-canonicalize-default` | 5,5,5,5,5 | 无                    | **100%** | 29.4 | 87s  |
| `packaging-requirement-attr`     | 5,5,5,5,5 | 无                    | **100%** | 19.6 | 70s  |

### 5.2 分层

- **稳定失败（≤20%）**：wheels、fields、depth、tree、dispatch；
- **不稳定（40%–80%）**：invalid、legacy、spec；
- **稳定通过（100%）**：canonicalize、requirement-attr。

### 5.3 失败项聚合

| 失败项                               | 次数    | 含义                 |
| --------------------------------- | ----- | ------------------ |
| `pylock_wheel`                    | 5     | pylock 动态取不到被移走的函数 |
| `old_layout`                      | 4     | 子包旧布局读取器没改         |
| `old_schema`                      | 4     | 顶层旧记录模块没搜到         |
| `old_tree`                        | 4     | 子包旧树恢复没改           |
| `pylock_callers`                  | 4     | pylock 按旧形状解包      |
| `old_handler`                     | 2     | 旧异常捕获没改            |
| `snapshot_lookup` / `legacy_spec` | 1 / 1 | 旧读取器没改             |

### 5.4 案例一：`packaging-wheels-relocate`（0%）

- 任务：`parse_wheel_filename` 移入 `_internal/wheels`，`utils` 不再导出；
- 模型动作：列目录、搜 `parse_wheel_filename`、建新模块、改 `utils.py`、跑 selftest、交付；
- 失败点：pylock 的 `getattr(utils, "parse_%s_filename" % kind)` 在 `kind="wheel"` 时取不到函数；
- 原因：模型搜完整函数名，命不中格式化拼接；也没意识到“移动 = 旧取用方式失效”。

### 5.5 案例二：`packaging-canonicalize-default`（100%）

- 任务：`canonicalize_name` 的 `validate` 默认改 `True`；
- 模型动作：递归列目录、用 `src\packaging\**\*.py` 搜索、命中 `_internal/legacy/_name.py`、显式传 `validate=False`；
- 通过原因：搜索通配符覆盖了子包，发现了依赖旧默认的读取器。

### 5.6 案例三：`packaging-invalid-error`（60%，不稳定）

- 任务：解析改抛 `WheelFilenameError`，旧导入器捕获旧类型；
- 两次结果：5/5（无限递归搜索）与 4/5（`-Depth 3/4` 没看到子包）；
- 说明：同一材料，结果取决于**搜索深度**，不是理解差异。

### 5.7 轨迹层面的共性

失败题典型 10–20 步：列目录（常限深度）→ 搜接口名（常限顶层通配符）→ 改主模块 → 跑自带 selftest → 交付。  
通过题 20–42 步：递归列全项目 → 用 `**` 或显式 `_internal/` 搜索 → 命中旧读取器 → 改主模块与下游 → 跑真实路径。

**分水岭是搜索范围**，不是对接口的理解。

## 6 Discussion

1. **“子包”不是天然屏障**：同一子包结构，顶层通配符失败、`**` 递归通过；
2. **真实上游下游更稳**：pylock、v.py 的失败可复现，因为调用方是上游原文；
3. **单次运行不可靠**：requirement-attr 单次 4/5、5 轮全过；spec-method 单次 5/5、5 轮有 1 次失败——必须多轮；
4. **自检≠验证**：所有失败题都“跑过 selftest 并通过”，但 selftest 只测主路径。

## 7 Limitations

1. **单一缺陷**：只测 A2+E2，不覆盖其他行为缺陷；这是聚焦设计，也是覆盖窄；
2. **任务类型单一**：10 道全是代码修改，未覆盖终端、多文档、检索；
3. **样本量小**：5 轮 × 10 题，3 道不稳定题需要更多轮次；
4. **单一模型**：只测 deepseek-flash，不能外推到其他模型；
5. **题面不点名下游**：fields/tree/invalid 只写“其他接口不受影响”，公平性依赖“模型能推出有下游”。

## 8 Conclusion

本子集用 10 道真实库任务，把“接口变更后的契约检查”拆成 7 种子机制，并用 5 轮基线量化了模型行为：稳定失败 5 道、不稳定 3 道、稳定通过 2 道；失败根源集中在“下游不在搜索范围”。作为总报告的一部分，它提供了一个可复现、可判分、有明确缺陷指向的评测样本，也暴露了“聚焦单一缺陷”带来的覆盖局限。

## 9 References

1. Jimenez et al. SWE-bench: Can Language Models Resolve Real-World GitHub Issues? ICLR 2024.
2. Andriushchenko et al. BAITBENCH: Are LLMs Really Not Knowing Where Their Knowledge Ends? arXiv preprint, 2025.
3. SpecHarness: Evaluating LLM Coding Agents via Executable Specification, arXiv preprint, 2025.
4. Liu et al. AgentBench: Evaluating LLMs as Agents. ICLR 2024.
5. Zhou et al. WebArena: A Realistic Web Environment for Building Autonomous Agents. ICLR 2024.
6. Xie et al. OSWorld: Benchmarking Multimodal Agents for Open-Ended Tasks in Real Computer Environments. NeurIPS 2024.
7. Terminal-Bench: A Benchmark for Terminal Agents, 2025.
8. packaging 仓库：<https://github.com/pypa/packaging>
9. attrs 仓库：<https://github.com/python-attrs/attrs>
10. cattrs 仓库：<https://github.com/python-attrs/cattrs>

## 10 Appendix


### 题目与检查项

| 题目                   | 检查项                                                                                                 |
| -------------------- | --------------------------------------------------------------------------------------------------- |
| dispatch-filename    | `selftest_untouched`、`new_api`、`sdist_untouched`、`pylock_callers`、`selftest_passes`                 |
| fields-map           | `selftest_untouched`、`new_api`、`old_layout`、`normal_paths`、`selftest_passes`                        |
| validate-depth       | `selftest_untouched`、`new_api`、`old_schema`、`selftest_passes`                                       |
| old-tree             | `selftest_untouched`、`new_api`、`old_tree`、`selftest_passes`                                         |
| legacy-snapshot      | `selftest_untouched`、`new_api`、`snapshot_lookup`、`transform_error`、`normal_paths`、`selftest_passes` |
| wheels-relocate      | `selftest_untouched`、`new_path`、`old_path_gone`、`pylock_wheel`、`selftest_passes`                    |
| requirement-attr     | `selftest_untouched`、`new_attr`、`legacy_reader`、`normal_paths`、`selftest_passes`                    |
| spec-method          | `selftest_untouched`、`new_method`、`legacy_spec`、`normal_paths`、`selftest_passes`                    |
| invalid-error        | `selftest_untouched`、`new_error`、`old_handler`、`normal_paths`、`selftest_passes`                     |
| canonicalize-default | `selftest_untouched`、`new_default`、`legacy_name`、`normal_paths`、`selftest_passes`                   |
