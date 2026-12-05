# 真实工作任务 Agent Benchmark

> **Agent 能否在真实工作任务中正确理解要求、使用工具，并交付符合验收条件的结果？**

这是《智能推理与规划》作业三的五人协作项目，目标是共同设计、交叉审核并评测 **50 道原创、可复现的工作任务**。每道题提供任务描述、必要输入和独立验收方式，并保存基线轨迹，便于分析 Agent 在需求理解、工具执行或结果验证中遇到的问题。

| 候选方向 | 任务与验收示例 |
| --- | --- |
| 代码开发 | 修改多个文件以修复兼容性问题，运行回归测试 |
| 终端操作 | 处理文件、配置环境或生成产物，核对输出与实际状态 |
| 文档处理 | 根据多份材料生成结构化交付物，核对字段、覆盖和来源 |
| 数据分析 | 清洗、汇总并计算指标，核对缺失值、边界与结果 |
| 网页或浏览器 | 实现页面功能或完成浏览器操作，核对可重放的页面状态或产物 |

这些是开放的候选方向。一道题可以跨方向。覆盖比例、环境和题目分工由小组讨论。当前的[发运对账题](tasks/demo-dispatch-reconciliation/prompt.md)用于演示如何从题面和输入走到基线与独立评分。

## 快速开始

克隆后，在包含 `bench.py` 的仓库根目录执行以下命令。需要 Python 3.12+、Node.js 22.19+ 和 pnpm 11.25.0。Linux、macOS 或 WSL 若只有 `python3`，用 `python3` 替换下文的 `python`。

### 1. 运行样例的参考解和评分器

```sh
python -X utf8 bench.py check demo-dispatch-reconciliation
```

这一步只用 Python 标准库。预期看到 `verified: true`、参考解 **3/3**，以及误用旧版西仓结算规则的反例 **1/3**。

### 2. 安装 Pi，跑一次本地模拟

```sh
npm install --global pnpm@11.25.0
pnpm install --frozen-lockfile --ignore-scripts
python -X utf8 bench.py smoke demo-dispatch-reconciliation
```

已有指定版 pnpm 的组员可直接从第二条命令开始。`smoke` 使用原版 Pi 1.5.0 和本地模拟接口，执行读取、终端命令和写入，再独立评分。预期状态 `completed`，评分 **3/3**。

### 3. 用自己的 DeepSeek API Key 跑真实基线

在 DeepSeek 开放平台创建 API Key，然后在本机终端运行。终端提示 `API Key（隐藏输入）` 时粘贴并回车。也可以在本机设置 `DEEPSEEK_API_KEY`。[创建 API Key](https://platform.deepseek.com/api_keys)

```sh
python -X utf8 bench.py baseline demo-dispatch-reconciliation
```

暂定基线为 **原版 Pi 1.5.0 + DeepSeek-V4.1-Flash-1017**。运行器直连 DeepSeek 官方 API。官方调用名 `deepseek-flash` 目前指向 1017，供应商可以在以后更新该别名。记录会注明实际请求名和运行时间。[DeepSeek 官方调用说明](https://api-docs.deepseek.com/)

试点每题限制 300 秒、最多 12 次请求，每次最多 4096 个输出 token。上限和工具配置见 [`configs/baseline.json`](configs/baseline.json)。API Key 留在本机。

### 4. 看运行结果

终端会打印这次运行的 `runs/<运行目录>`。从 `result.json` 看运行状态和得分，再用其他文件定位结果。

| 文件 | 用途 |
| --- | --- |
| `config.json` | 核对 Git 提交、题目版本、Pi、供应商、上游模型名、平台和预算 |
| `trace.jsonl`、`requests.json` | 回看工具操作、模型请求次数和供应商状态码 |
| `workspace/out/` | 查看本题交付的对账 CSV 和汇总 JSON |
| `score.json`、`result.json` | 查看各项验收、分数、耗时和运行状态 |

`completed` 表示执行并完成评分，满分才算解题成功。`provider_error` 时先看 `requests.json` 中的 HTTP 状态。`request_limit` 表示达到本次运行的请求上限。`mock` 是流程自检，正式评测使用 `live` 记录。原始轨迹留在本地，报告使用审阅过的证据。

## 项目结构

```text
bench.py                  命令入口：check / smoke / baseline / grade
benchmark/                验证与评测代码
  tasks.py                 装载题目、运行参考解与评分器
  runner.py                启动 Pi，保存轨迹和产物，调用评分器
  gateway.py               接入 DeepSeek、执行预算并记录请求状态
  smoke.py                 本地模拟接口的响应
configs/baseline.json      基线版本、工具、模型接入和预算
tasks/                    正式题目的存放位置，也包含当前演示题
  demo-dispatch-reconciliation/
    task.json              题目元数据
    prompt.md              Agent 收到的题面
    inputs/                Agent 开始时拿到的输入
    evaluation/            组员评审用的参考解、反例和独立评分器
templates/task/            可复制的空白题目
runs/                     每次运行的本机输出，由 Git 忽略
```

基线将 `inputs/` 复制到临时工作目录，向 Pi 提供 `prompt.md`，最后对保存的产物副本独立评分。Windows 使用 PowerShell 工具，Linux、macOS 和 WSL 使用 Bash。命令工具具有运行账号的普通文件权限，正式实验应使用专用环境和可分享的题目材料。

## 贡献一道题

1. 将 `templates/task/` 复制到 `tasks/<题目ID>/`，填写 `task.json`、`prompt.md`、`inputs/` 和 `evaluation/`。
2. 在仓库根目录运行 `python -X utf8 bench.py check <题目ID>`，确认参考解通过且反例在指定的关键验收项上失败。
3. 提交 PR，写明任务来源、测什么、如何验收和复跑。由另一位成员独立检查并复跑。

出题和审核细节见[协作规范](CONTRIBUTING.md)。题型、分工和实验讨论事项见[小组讨论稿](docs/benchmark-plan.md)。
