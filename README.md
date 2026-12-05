# 真实工作任务 Agent Benchmark

## 1. Benchmark 的设计方向

**Agent 能否在真实工作任务中正确理解要求、使用工具，并交付符合验收条件的结果？**

本项目用于《智能推理与规划》作业三，五人共同构建 **50 道原创、可验证、可复现的任务**。每题提供明确的工作需求、必要输入、参考解和独立验收方式。通过产物检验完成度，通过执行轨迹分析需求理解、规划、工具使用和自检中的问题。

| 候选方向 | 工作任务 | 验收方式举例 |
| --- | --- | --- |
| 代码开发 | 跨文件修改、兼容性修复 | 接口契约、回归与边界测试 |
| 终端操作 | 文件处理、环境配置、产物生成 | 文件字节、系统状态、可重复执行 |
| 文档处理 | 多份材料阅读、结构化交付 | 规则优先级、来源覆盖、字段一致性 |
| 数据分析 | 清洗、指标计算、异常处理 | 独立复算、边界输入、数据变更 |
| 网页或浏览器 | 页面操作、功能实现 | 可重放交互、页面状态、导出内容 |

这些方向可以交叉，覆盖比例和成员分工由小组讨论。难度来自工作中合理的约束、状态变化和多步骤依赖。每题都应有可行解，任务质量通过明确的评测价值和可靠验收体现。

仓库提供 **1 道环境演示题**，用于检查参考解、评分器和基线流程。新增题目及审核状态登记在[题库索引](tasks/README.md)，研究动机和小组讨论见[设计方案](docs/design.md)。

## 2. Baseline 配置与运行方法

### 固定配置

| 项目 | 当前设置 |
| --- | --- |
| Agent | 原版 Pi 1.5.0，依赖由 `pnpm-lock.yaml` 锁定 |
| 目标模型 | DeepSeek-V4.1-Flash-1017 |
| 官方调用名 | `deepseek-flash`，服务端可能更新别名指向 |
| 思考强度 | `high` |
| 每响应输出上限 | 65,536 token，包含思考和回答 |
| 每题预算 | 最多 128 次请求、300 秒 |
| 工具 | `read`、`edit`、`write` 和终端工具 |
| 终端 | Windows 使用 PowerShell，Linux、macOS、WSL 使用 Bash |

配置以 [`configs/baseline.json`](configs/baseline.json) 为准。正式对比统一模型、平台、工具和预算，并记录调用名及日期。[DeepSeek 官方文档](https://api-docs.deepseek.com/)

运行器创建临时工作目录，复制题目 `inputs/` 并向 Pi 提供 `prompt.md`。Pi 执行结束后，运行器保存产物副本，再调用独立评分器。命令工具拥有运行账号的普通文件权限，应使用专用实验环境。

### 安装与环境检查

需要 Git、Python 3.12+、Node.js 22.19+ 和 npm。Python 脚本使用标准库。系统若使用 `python3`，替换下文的 `python`。先克隆仓库并进入根目录。

```sh
git clone https://github.com/IsoluneY/agent-benchmark.git
cd agent-benchmark
npm install --global pnpm@11.25.0
pnpm install --frozen-lockfile --ignore-scripts
```

已有指定版本 pnpm 时跳过全局安装。首次运行先检查参考解和评分器，再检查 Pi 工具链路。

```sh
python -X utf8 bench.py check demo-dispatch-reconciliation
python -X utf8 bench.py smoke demo-dispatch-reconciliation
```

`check` 预期输出 `verified: true`，参考解 **3/3**、关键反例 **1/3**。`smoke` 使用本地模拟接口，预期 `completed`、**3/3**，用于确认 Pi 能执行工具并交付产物。

### 配置 Key 并运行真实模型

```sh
python -X utf8 bench.py auth set
python -X utf8 bench.py baseline demo-dispatch-reconciliation
```

`auth set` 提示隐藏输入 DeepSeek API Key，每台机器的当前用户配置一次即可。新终端可以直接运行 `baseline`，其他题目将命令末尾替换成相应题目 ID。[创建 API Key](https://platform.deepseek.com/api_keys)

### 查看与复评结果

终端打印本次的 `runs/<运行目录>`。查看 `result.json` 的运行状态和评分，再按需检查证据。

| 文件 | 内容 |
| --- | --- |
| `result.json`、`score.json` | 运行状态、耗时、总分和分项验收 |
| `config.json` | 题目与代码版本、平台、模型、工具、预算及 `mock`/`live` 模式 |
| `trace.jsonl`、`stderr.log` | Pi 事件轨迹与诊断信息 |
| `requests.json` | 模型请求次数、状态和输出上限 |
| `workspace/`、`prompt.md` | 保存的工作目录和任务说明 |

`completed` 表示运行正常结束并完成评分，全部验收通过表示产物合格。`timeout`、`request_limit`、`provider_error` 等状态应结合分项评分记录。原始轨迹保留在本机，共享经过审阅的实验摘要，记录方式见[实验记录](docs/experiments.md)。

重新评分时，将 `RUN_ID` 换成真实目录名。

```sh
python -X utf8 bench.py grade demo-dispatch-reconciliation --workspace "runs/RUN_ID/workspace"
```

CLI 退出码 `0` 表示检查或评分通过，`1` 表示有效的未通过结果，`2` 表示配置、运行预算、接口或评分工程问题。`check` 的退出码对应参考解通过且关键反例被拒绝这一整组验证。

## 3. 编写与提交新题

1. 从小组确认的 `main` 建分支，选用小写字母、数字和连字符组成的题目 ID，将 `templates/task/` 整个复制到 `tasks/<题目ID>/`。
2. 填写 `README.md` 的动机与材料来源、`task.json` 的元数据、`prompt.md` 的任务说明，以及 `inputs/` 的必要资源。题面明确环境、交付路径、约束和验收条件。
3. 在 `evaluation/` 编写参考解、独立评分器和关键反例。评分器应接受不同的正确实现。反例违反的验收项 ID 填入 `task.json` 的 `negative_check`。
4. 执行下面两条命令，将结果登记进题目说明和 PR。发现题目或评分器缺陷后提高 revision，保留旧记录并复测。

```sh
python -X utf8 bench.py check TASK_ID
python -X utf8 bench.py baseline TASK_ID
```

将 `TASK_ID` 替换为题目 ID。提交前检查 `git diff` 和暂存内容。PR 包含题目文件、动机、参考解与反例结果、真实基线的配置、状态、得分和证据索引。Key、原始日志、运行目录和依赖目录留在本机。脚本输出格式等细节见[出题与审核规范](CONTRIBUTING.md)。

## 4. 交叉验证与合并

由另一位成员在干净分支或克隆中完成审核。

1. 先读题面和输入，独立确认目标清楚、资源完整、存在合理解法。
2. 复跑 `check`，确认参考解通过，关键反例因对应规则被拒绝。再构造至少一个边界反例或等价正确产物，检查误判。
3. 检查作者真实基线的配置、状态、产物和评分证据。对作者保存的产物运行 `grade`，按统一配置独立运行 `baseline`，记录本次结果与差异。
4. 在 PR 中记录发现、修订和复测。作者与批准人分开，审核通过后合并，并更新[题库索引](tasks/README.md)。

五人都参与出题与互审，建议每人约 10 道。最终为全部 50 题保留有效性、验收、基线及修订证据，并汇总至少三个代表性案例和成员贡献。

## 5. 项目结构

```text
agent-benchmark/
├── README.md                   项目入口与完整使用流程
├── CONTRIBUTING.md             出题、评分脚本契约与审核细则
├── bench.py                    CLI 启动入口
├── benchmark/                  评测实现
│   ├── cli.py                  命令解析与调度
│   ├── tasks.py                题目装载、工作区准备和独立评分
│   ├── runner.py               Pi 启动、产物收集与运行记录
│   ├── gateway.py              DeepSeek 接入和请求预算
│   ├── credentials.py          本机凭据保存与读取
│   └── smoke.py                模拟模型响应
├── configs/baseline.json        基线配置的统一入口
├── tasks/
│   ├── README.md               题库索引与审核状态
│   └── <题目ID>/
│       ├── README.md           动机、验收设计和审核说明
│       ├── task.json           ID、revision、标签与反例检查项
│       ├── prompt.md           Agent 收到的任务说明
│       ├── inputs/             Agent 的初始资源
│       └── evaluation/         reference.py、negative.py、grade.py 等
├── templates/task/             统一的空白题目
├── docs/
│   ├── design.md               研究动机、覆盖与小组讨论事项
│   └── experiments.md          实验记录格式与汇总方法
├── tests/                      评测工程的回归检查
├── .github/                    PR 模板
├── package.json                Pi 版本与包管理器要求
├── pnpm-lock.yaml              依赖锁定
└── runs/                       本机轨迹、产物与评分，由 Git 忽略
```

题目所需输入和验收脚本随仓库共享。`node_modules/`、缓存和运行记录由 `.gitignore` 排除。修改评测代码后，可运行 `python -X utf8 -m unittest discover -s tests`，并复跑 `check` 和 `smoke` 验证入口。
