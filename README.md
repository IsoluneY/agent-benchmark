# 工作任务 Agent Benchmark

这是《智能推理与规划》作业三的五人协作试点。我们评测 Agent 能否从工作材料中识别有效要求，使用工具交付符合验收标准的产物。当前仓库包含一道演示题和一条可运行的暂定基线。演示题是否计入最终 50 题，由小组审核后决定。

- [讨论方案](docs/benchmark-plan.md)涵盖题型取舍、差异化、分工与实验设计。
- [出题与交叉审核](CONTRIBUTING.md)说明如何复制模板、编写验证器、提交 PR 和复测。
- [发运对账题](tasks/demo-dispatch-reconciliation/prompt.md)从结算规则、后续备忘和两份 CSV 生成对账表与交接汇总。
- [`configs/baseline.json`](configs/baseline.json)固定原版 Pi 1.5.0、`deepseek-v4.1-flash-1017` 和试点运行预算。

## 1. 验证参考解和评分器

在仓库根目录运行。需要 Python 3.12 或更高版本，Python 脚本只用标准库。若系统将 Python 安装为 `python3` 或 `py -3`，用相应命令替换 `python`。

```sh
python -X utf8 bench.py check demo-dispatch-reconciliation
```

命令在两个独立的临时工作目录运行参考解和错误解，分别交给同一个独立评分器。成功时输出 `verified: true`，参考解 3/3，错误解 1/3。只给已有产物评分时，使用以下命令，目录需同时包含 `inputs/` 和候选产物 `out/`。

```sh
python -X utf8 bench.py grade demo-dispatch-reconciliation --workspace PATH_TO_WORKSPACE
```

## 2. 安装 Pi，运行免费模拟检查

从 [Node.js 官网](https://nodejs.org/en/download)安装 Node.js 22.19 或更新版本，然后安装锁定的依赖。安装需要网络访问 npm registry。环境若已有 pnpm 11.25.0，可以直接执行第二条命令。

```sh
npm install --global pnpm@11.25.0
pnpm install --frozen-lockfile --ignore-scripts
python -X utf8 bench.py smoke demo-dispatch-reconciliation
```

Windows 使用原生 PowerShell 工具，Linux、macOS 和 WSL 使用 Bash 工具。`smoke` 实际启动 Pi，通过本地 OpenAI 兼容流式模拟接口让 Pi 执行读取、列出输入、写入交付物等操作。模拟服务根据已验证的参考产物返回固定工具调用，成功时评分 3/3，模型供应商调用数为零。模拟轨迹用于验证工程流程。

## 3. 用自己的账号运行真实基线

每次运行一题。真实模型会产生费用，请先在供应商控制台确认模型权限、计费方式和额度。本试点限制每题 300 秒、至多 12 次请求、每次最多 4096 输出 token。输入 token 也会计费，运行预算不能换算成固定金额。首次只跑一道样例。课程通知如指定供应商或替代配置，以课程通知为准。模型版本固定，接入地址要对应自己的地区和业务空间。可参考[百炼 DeepSeek API 文档](https://help.aliyun.com/zh/model-studio/deepseek-api)。

`HW3_API_BASE_URL` 填供应商给出的 OpenAI 兼容 HTTPS 基础地址，通常以 `/compatible-mode/v1` 结尾。`HW3_API_KEY` 在本机终端隐藏输入。`HW3_ROUTE_LABEL` 可选，填如 `bailian-cn-beijing` 的公共标签，供小组归并实验条件。示例变量见 [`.env.example`](.env.example)。

Windows PowerShell

```powershell
$env:HW3_API_BASE_URL = Read-Host 'OpenAI 兼容基础地址（以 /v1 结尾）'
$hw3Secret = Read-Host 'API Key' -AsSecureString
$env:HW3_API_KEY = [System.Net.NetworkCredential]::new('', $hw3Secret).Password
Remove-Variable hw3Secret
python -X utf8 bench.py baseline demo-dispatch-reconciliation --allow-paid
Remove-Item Env:HW3_API_KEY
```

Linux、macOS 和 WSL，在 Bash 中运行

```bash
read -r -p 'OpenAI 兼容基础地址（以 /v1 结尾）: ' HW3_API_BASE_URL
read -r -s -p 'API Key: ' HW3_API_KEY
printf '\n'
export HW3_API_BASE_URL HW3_API_KEY
python -X utf8 bench.py baseline demo-dispatch-reconciliation --allow-paid
unset HW3_API_KEY
```

Pi 只接收临时本地网关地址和占位凭据。网关在转发请求时加入真实密钥，记录请求序号、状态和单次输出预算。Pi 以临时工作目录启动，初始材料只有 `inputs/` 和题面内容。评分器随后检查留存的产物副本。终端工具拥有运行账号的普通文件权限，真实实验宜在只含合成任务材料的专用账号、容器或虚拟机中运行，统一实验系统和工具权限。

## 4. 查看结果与提交新题

`smoke` 和 `baseline` 将每次记录写到独立的 `runs/` 子目录。真实运行和模拟运行在 `config.json` 中分别标为 `paid` 和 `mock`。

| 文件 | 内容 |
| --- | --- |
| `config.json` | Git 提交及工作树状态、题目版本及摘要、Pi/Node/Python 版本、平台、工具、模型和预算 |
| `prompt.md`、`trace.jsonl`、`stderr.log` | 题面、原版 Pi 事件轨迹及诊断信息 |
| `requests.json` | 请求计数、状态和输出上限 |
| `workspace/` | 原始输入与候选产物的留存副本，跳过链接并限制为 32 MiB 和 2000 个文件 |
| `score.json`、`result.json` | 核验项、总分、运行状态、耗时、工具调用次数和可用的 token 统计 |

退出码 `0` 表示通过，`1` 表示已评分且未通过（`check` 中表示正负检查组合失败），`2` 表示配置、执行、预算、产物或评测工程问题。正式统计只汇总同一冻结条件下 `mode=paid` 且 `status=completed` 的评测结果，并单列超时、预算耗尽和外部故障。Pi token 统计供分析，实际费用看供应商账单。原始运行记录只留在本地，课程所需证据应审阅脱敏后另行提交。

复制 [`templates/task/`](templates/task/) 到 `tasks/<题目ID>/`，填写题面、输入、参考解、独立验收及关键规则反例。运行 `python -X utf8 bench.py check <题目ID>` 后提交 PR，由另一位成员按照[审核规范](CONTRIBUTING.md)复跑并审查。
