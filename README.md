# 真实工作任务 Agent Benchmark

## 1. Benchmark 主题

**Agent 能否在真实工作任务中正确理解要求、使用工具，并交付符合验收条件的结果？**

本项目计划构建 50 道原创、可验证的工作任务，候选方向包括代码开发、终端操作、文档处理、数据分析和网页或浏览器操作。

研究背景、现有 Benchmark 分析、目标能力、整体设计、任务分类和预期贡献详见 [Benchmark 设计方案](docs/design.md)。题目及验证状态见[题库索引](tasks/README.md)。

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

需要 Git、Python 3.12+、Node.js 22.19+ 和 npm。Python 脚本使用标准库。JavaScript 代码题的评分还会用到下方 pnpm 安装的 QuickJS WebAssembly 运行时。系统若使用 `python3`，替换下文的 `python`。先克隆仓库并进入根目录。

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

`completed` 表示运行正常结束并完成评分，全部验收通过表示产物合格。`timeout`、`request_limit`、`provider_error` 等状态应结合分项评分记录。运行完成后，导出结果并随题目提交，实验报告从 `results/` 汇总。

```sh
python -X utf8 bench.py export "runs/RUN_ID"
```

将 `RUN_ID` 换成实际目录名，得到 `results/<题目ID>/<运行目录>/`，保留配置、评分、请求记录、压缩轨迹和产物。导出会检查常见凭据并隐去日志中的本机用户目录，提交前查看生成内容。目录格式见[评测结果](results/README.md)。

重新评分时，将 `RUN_ID` 换成真实目录名。

```sh
python -X utf8 bench.py grade demo-dispatch-reconciliation --workspace "runs/RUN_ID/workspace"
```

CLI 退出码 `0` 表示检查或评分通过，`1` 表示有效的未通过结果，`2` 表示配置、运行预算、接口或评分工程问题。`check` 的退出码对应参考解通过且关键反例被拒绝这一整组验证。

用 `python -X utf8 bench.py summary` 汇总已导出的运行记录。实际耗时 **超过 300 秒** 的记录无论得分如何，单列为探索记录，不进入正式通过率。筛选条件见[统计说明](results/README.md#统计口径)。

## 3. 编写与提交新题

1. 每位成员从 `main` 建立一个个人出题分支，例如 `members/alex`，在该分支中完成自己负责的 10 道正式题。每道题选用小写字母、数字和连字符组成唯一 ID，将 `tasks/_template/` 整个复制到 `tasks/<题目ID>/`。
2. 填写 `README.md` 的动机与材料来源、`task.json` 的元数据、`prompt.md` 的任务说明，以及 `inputs/` 的必要资源。题面明确环境、交付路径、约束和验收条件。
3. 在 `evaluation/` 编写参考解、独立评分器和关键反例。评分器应接受不同的正确实现。反例违反的验收项 ID 填入 `task.json` 的 `negative_check`。
4. 执行下面的命令，将结果登记进题目说明和 PR。发现题目或评分器缺陷后提高 revision，保留旧记录并复测。

```sh
python -X utf8 bench.py check TASK_ID
python -X utf8 bench.py baseline TASK_ID
python -X utf8 bench.py export "runs/RUN_ID"
```

将 `TASK_ID` 替换为题目 ID，`RUN_ID` 替换为运行目录名。个人分支可随着进度多次提交，完成自己负责的全部题目后，统一向 `main` 提交 PR，同时提交 `tasks/<题目ID>/` 和 `results/<题目ID>/`。PR 列出各题的 ID、revision、动机、验证结果和结果目录。提交前检查 `git diff` 和暂存内容。Key 和依赖保留在本机。脚本输出格式等细节见[出题与验证规范](CONTRIBUTING.md)。

## 4. 项目结构

```text
agent-benchmark/
├── README.md                   项目入口与完整使用流程
├── CONTRIBUTING.md             出题、评分脚本契约与验证细则
├── bench.py                    CLI 启动入口
├── benchmark/                  评测实现
│   ├── cli.py                  命令解析与调度
│   ├── tasks.py                题目装载、工作区准备和独立评分
│   ├── runner.py               Pi 启动、产物收集与运行记录
│   ├── gateway.py              DeepSeek 接入和请求预算
│   ├── esm.py、esm.mjs         JavaScript 题隔离验收
│   ├── summary.py              按题目版本、配置和耗时汇总结果
│   ├── results.py              整理可提交的运行结果
│   ├── credentials.py          本机凭据保存与读取
│   └── smoke.py                模拟模型响应
├── configs/baseline.json        基线配置的统一入口
├── tasks/
│   ├── README.md               题库索引与验证状态
│   ├── _template/              统一的空白题目
│   └── <题目ID>/
│       ├── README.md           动机、验收设计和验证记录
│       ├── task.json           ID、revision、标签与反例检查项
│       ├── prompt.md           Agent 收到的任务说明
│       ├── inputs/             Agent 的初始资源
│       └── evaluation/         reference.py、negative.py、grade.py 等
├── docs/design.md              Benchmark 完整研究设计
├── tests/                      评测工程的回归检查
├── results/                    随题目共享的配置、轨迹、产物与评分
├── .github/                    PR 模板
├── package.json                Pi 版本与包管理器要求
├── pnpm-lock.yaml              依赖锁定
└── runs/                       本机轨迹、产物与评分，由 Git 忽略
```

题目和 `results/` 随仓库共享。本机 `runs/`、依赖、缓存和凭据由 `.gitignore` 排除。修改评测代码后，可运行 `python -X utf8 -m unittest discover -s tests`，并复跑 `check` 和 `smoke` 验证入口。
