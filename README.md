# 真实工作任务 Agent Benchmark

**Agent 能否在真实工作任务中正确理解要求、使用工具，并交付符合验收条件的结果？**

这是《智能推理与规划》作业三的五人协作项目，目标是共同设计、互审并评测 **50 道原创、可复现的任务**。候选方向包括代码开发、终端操作、文档处理、数据分析和网页或浏览器操作，题目可跨方向。每题提供题面、输入和独立验收。当前仓库提供一道[发运对账演示题](tasks/demo-dispatch-reconciliation/)和一条已经实跑的基线。

## 克隆后怎么跑

在仓库根目录执行以下命令。`check` 只需要 **Python 3.12+**。`smoke` 和 `baseline` 还需要 **Node.js 22.19+**、npm 和 pnpm 11.25.0。系统若使用 `python3`，替换下文的 `python`。

**1. 验证题目与评分器**

```sh
python -X utf8 bench.py check demo-dispatch-reconciliation
```

预期 `verified: true`，参考解 **3/3**，因误用旧版结算规则而被拒绝的反例 **1/3**。

**2. 安装 Pi 并检查运行链路**

```sh
npm install --global pnpm@11.25.0
pnpm install --frozen-lockfile --ignore-scripts
python -X utf8 bench.py smoke demo-dispatch-reconciliation
```

已有指定版本 pnpm 时跳过第一条。`smoke` 以本地模拟接口驱动原版 Pi 执行工具和写入产物。预期 `completed`，评分 **3/3**。

**3. 运行真实基线**

```sh
python -X utf8 bench.py baseline demo-dispatch-reconciliation
```

创建自己的 DeepSeek API Key 后，在本机终端提示时隐藏输入，或预先设置 `DEEPSEEK_API_KEY`。暂定基线采用原版 Pi **1.5.0**。官方 API 调用名 `deepseek-flash` 当前指向 DeepSeek-V4.1-Flash-1017，服务端可能更新别名。每次运行都会记录请求模型名、时间和配置。[创建 Key](https://platform.deepseek.com/api_keys) · [DeepSeek 官方文档](https://api-docs.deepseek.com/)

工具和运行预算见 [`configs/baseline.json`](configs/baseline.json)。Windows 使用 PowerShell，Linux、macOS 和 WSL 使用 Bash。正式对比应统一系统和工具，在专用环境中运行。

## 查看结果

终端会打印 `runs/<运行目录>`。先看 `result.json` 的状态和分数，再按需查看其他文件。

| 文件 | 内容 |
| --- | --- |
| `result.json`、`score.json` | 运行状态、耗时、总分和验收明细 |
| `config.json` | `mock` 或 `live` 模式、题目与代码版本、模型和运行预算 |
| `trace.jsonl`、`requests.json` | Pi 的执行轨迹和模型请求状态 |
| `workspace/` | 留存的工作目录，演示题交付物位于 `workspace/out/` |

`completed` 表示评分已完成，全部验收通过才算解题成功。遇到 `provider_error`，从 `requests.json` 查看请求状态。正式评测使用 `live` 记录。真实演示题已独立复评为 **3/3**。API Key 和原始运行记录保留在本机。

单独给产物重新评分时，用 `--workspace` 指向含 `inputs/` 和候选产物的目录。示例中的 `RUN_ID` 换成实际运行目录名。

```sh
python -X utf8 bench.py grade demo-dispatch-reconciliation --workspace "runs/RUN_ID/workspace"
```

## 项目结构

```text
bench.py                命令入口
benchmark/              题目验证、Pi 运行、DeepSeek 接入和本地模拟
configs/baseline.json    版本、模型、工具和预算
tasks/<题目ID>/          每道题使用相同布局
  task.json             元数据
  prompt.md             给 Agent 的题面
  inputs/               给 Agent 的输入
  evaluation/           参考解、反例和独立评分器
templates/task/         空白题目模板
docs/                   小组讨论稿
runs/                   本机运行结果，由 Git 忽略
```

## 提交新题

从 `main` 建分支，将 [`templates/task/`](templates/task/) 复制到 `tasks/<题目ID>/`，填写题面、输入和验收脚本。运行 `python -X utf8 bench.py check <题目ID>`，通过后提 PR，由另一位成员独立复跑和审核。详见[出题与交叉审核规范](CONTRIBUTING.md)和[小组讨论稿](docs/benchmark-plan.md)。
