# 多时钟偏移对齐与故障时间线还原

## 出题动机

支付网关故障复盘需要先对齐不同主机的本地时钟，再从监控告警、维护窗口、发布回滚流水、探针日志和请求流水中还原精确时间线，同时合并多轮正式修订。rev2 将 rev1 的固定 UTC+8 换算升级为 hostA/hostB 分别估计有符号时钟偏移：探针来自 hostA，请求来自 hostB，心跳样本含离群值，算术平均、下中位数和固定 UTC+8 会得到不同时间线。终态仍保留维护窗口闭区间“只剔 warning、保留 critical”、根因回溯、回滚后连续 3 次 ok、业务请求窗口、half-up bp 与精确交叉相乘定级等边界，并检验 A（N-01）→ B（N-02）→ C（N-03）修订链的部分覆盖。

所有告警指纹、部署 ID、时钟心跳、探针记录、请求流水、人物与制度文本均为原创合成数据，不含真实生产或个人隐私信息，可公开分享。使用 AI 辅助生成输入与脚本，经独立脚本和 `bench.py check` 验证。

## 验收设计

终态核心口径（详见 `prompt.md`）：
- 每个样本严格计算 `offset_sec = utc_ts_epoch - local_ts_epoch`，其中 `local_ts` 按朴素 epoch 秒处理；每 host 将样本偏移升序排列后取下中位数 `sorted_offsets[(n-1)//2]`，再执行 `utc_epoch = local_epoch + median_offset`。hostA 有 11 个样本，正确偏移 `-28837`、算术平均 `-25237`；hostB 有 12 个样本，正确下中位数 `-25200`、算术平均 `-22800`。固定 UTC+8 对应偏移 `-28800`，不是 `+28800`。
- 修订链：N-01（A）发布多时钟下中位数、30 分钟回溯、`T3-t_rb` MTTR 与 P 级阈值；N-02（B）提出维护窗口告警全删、MTTR 改为 `T3-T0`、分母含探针；N-03（C）将回溯改为 60 分钟、维护窗口改为只剔 `warning` 保留 `critical`、分子分母只算 `is_probe == "0"` 业务请求，并保留 B 的 MTTR 与 N-01 的时钟规则。
- 客观事实纠正：N-01 将 5 分钟误注为 `3000 秒`，正确 `"300"`；N-02 将 1% 误注为 `10 bp`，正确 `"100"`；N-03 将 60 分钟误注为 `36000 秒`，正确 `"3600"`。主计算必须使用纠正后的值。
- 舍入与定级分离：`error_rate_bp` 用 `Decimal` `ROUND_HALF_UP`；`p_level` 用原始比值的精确交叉相乘。正确结果中 `failed_biz=10`、`total_biz=1001`，舍入值恰为 `100 bp`，但原始比值小于 1%，故为 `"P3"`。

9 个独立检查项（每个均在独立 `try/except Exception` 中执行）：
1. `inputs_preserved`：`workspace/inputs` 文件集合与字节与原题完全一致。
2. `clock_offsets`（`negative_check`）：`clock_offsets.json` 的 host 顺序、样本数、严格整数类型及有符号下中位数偏移正确。
3. `maintenance_filter`：维护窗口过滤后的 `alerts_clean.csv` 与 T0 正确，覆盖 warning 剔除、critical 保留、闭区间端点和指纹聚合。
4. `timeline_points`：`incident.json` 的四个 UTC 时间点精确正确。
5. `mttr_and_root_cause`：根因部署、60 分钟左闭右开回溯、同刻字典序、严格大于根因部署时刻的回滚及 MTTR 正确。
6. `error_rate_and_level`：业务请求闭区间、探针剔除、half-up bp 和精确定级正确。
7. `report_sync`：`postmortem.md` 的四行时间线表及 `MTTR秒数`、`根因部署`、`hostA偏移秒数`、`hostB偏移秒数`、`P级别` 五条键值行与候选 JSON 同步。
8. `fact_corrections`：`corrections.csv` 恰好 3 行，`N-01/N-02/N-03` 分别为 `"300"`、`"100"`、`"3600"`。
9. `cross_artifact_consistency`：`out/` 恰好为 `clock_offsets.json`、`incident.json`、`alerts_clean.csv`、`postmortem.md`、`corrections.csv` 五个文件；schema、时间顺序、MTTR 算术、跨产物同步及独立重算均通过。

反例与边界设计：
- 参考解分数：**9/9**。
- 反例 `evaluation/negative.py` 调用 `solve(workspace, offset_mode="mean")`，使用四舍五入算术平均偏移并重算全部下游产物，保持结构、勾稽和 `postmortem.md` 内部同步。
- 实测反例分数：**4/9**；实际失败 check IDs 为 `clock_offsets`、`timeline_points`、`mttr_and_root_cause`、`error_rate_and_level`、`cross_artifact_consistency`。反例的 T3 为 `2026-11-20T04:30:30Z`、错误率为 `1184 bp`、`P1`，而正确结果分别为 `2026-11-20T04:30:40Z`、`100 bp`、`P3`。
- 关键边界样本均有真实数据触发并做了敏感性断言：
  - 两台 host 的离群心跳均使平均数偏离下中位数；hostB 为偶数样本，专门验证下中位数而非上中位数或均值。平均法与固定 UTC+8 都能生成完整但错误的下游报告，三者 T3 与错误率不同。
  - 维护窗口内更早的 warning 被剔除、critical 被保留并成为 T0；窗口起止端点、无效指纹及第二个维护窗口均被覆盖。
  - `t0-3600` 恰有目标 deploy，同刻字典序决胜；`t0-3601` 在窗口外，`t0` 的 deploy 被右开区间排除，另有非 gateway deploy 干扰。
  - 根因部署时刻恰有 rollback，必须因严格大于而排除；回滚前已有连续 2 次 ok，回滚时刻恰有 ok，正确 T3 是其后连续 3 次 ok 的第 3 次。
  - 请求在 `t0`、`t3` 端点计入，`t0-1s`、`t3+1s` 的 503 不计入；窗口内大量 `is_probe="1"` 请求必须从分子分母同时剔除。

格式等价与容错规则：CSV 使用 `utf-8-sig` 和 strict reader，按列名映射并允许行序、列序、BOM 和整数前导零差异，拒绝重复主键、错误列集合及非法整数；JSON 拒绝重复键，`strict_equal` 严格区分 `int`、`bool`、`float`；Markdown 仅对约定结构做宽松解析。所有缺文件、坏 CSV、截断 JSON、错误类型和多余产物均在 check 内捕获，输出合法 checks JSON 并退出 `1`，不得崩溃为 `2`。

## 难度加深与 revision 说明

- `revision` 从 `1` 升至 `2`。rev1 假设全部本地日志固定为 UTC+8；rev2 新增 `clock_sync.csv` 和 `clock_offsets.json`，探针与请求分别改用 hostA/hostB 的独立时钟，平均数、固定时区和朴素本地时间直接当 UTC 均会产生稳定可检出的错误。
- rev1 的维护过滤、根因窗口、回滚、连续 ok、请求窗口、half-up 与精确定级陷阱原样保留；因新增时钟产物，交付由 4 个增至 5 个，检查由 8 个重组为 9 个，`negative_check` 从 `maintenance_filter` 改为 `clock_offsets`。
- rev1 评测证据保留在 [`result.json`](../../results/incident-timeline-reconstruct/20261225T065923Z-incident-timeline-reconstruct-ffb9b92d/result.json) 与 [`score.json`](../../results/incident-timeline-reconstruct/20261225T065923Z-incident-timeline-reconstruct-ffb9b92d/score.json)，未修改旧 `results/` 内容。

## 作者验证

- 在仓库根目录使用指定 Python 运行 `python -X utf8 bench.py check incident-timeline-reconstruct`：退出码 `0`，`verified: true`，参考解 `9/9`，反例 `4/9`；完整 stdout 原样保存于 `evaluation/check-evidence.json`。
- `/tmp/test_incident-timeline-reconstruct.py`（未留在任务目录）全部通过：
  - `reference.py` 与 `grade.py` 中不 import reference 的独立时间线重算结果一致；另以独立 epoch 换算交叉核对 hostA/hostB 偏移，结论一致。
  - 格式等价：CSV 行序/列序/BOM/整数前导零、JSON 键序/缩进及 Markdown 分隔行和空白变化均保持 `9/9`。
  - 严格类型：3 个 bool/float 等类型替换案例均按预期失败；6 个独立敏感性篡改均退出 `1` 并输出合法 JSON。
  - 容错：7 个缺失、损坏、多余产物或输入改动案例均退出 `1`（非 `2`），未出现未捕获异常。
  - 性能：子进程实测 `reference.py` 约 `0.0254` 秒，`grade.py` 约 `0.0268` 秒，均远低于 5 秒。

## 真实 Pi/DeepSeek 基线运行记录

- 题目 revision：2；保留实际运行记录（含未通过项），未做失败重试选优。
- 配置：Pi 1.5.0；目标模型 `deepseek-v4.1-flash-1017`，接口调用名 `deepseek-flash`；thinking `high`；预算 `128` 次请求 / `300` 秒；工具 `read, bash, edit, write`；平台 `Darwin`。
- 运行状态：`completed`；产物评分：**9/9**，整题通过 `true`。
- 实际模型请求 `4` 次，工具调用 `4` 次，耗时 `15.675` 秒；开始时间（UTC）`2026-12-25T07:47:42+00:00`。
- 运行时代码提交 `974df5d7106c13b1c179a52cd0fae696d0526373`（working_tree_changed=`true`），题目 SHA256 `c2663878282b0e7daad4fe669ffbc30027d3a74fc8539e22bd942b8655d0d337`。
- 共享证据目录：[results/incident-timeline-reconstruct/20261225T074742Z-incident-timeline-reconstruct-06c51ab3](../../results/incident-timeline-reconstruct/20261225T074742Z-incident-timeline-reconstruct-06c51ab3)（含 config/result/score/requests、压缩 trace 与实际产物）；导出产物经 `bench.py grade` 独立复评，结果一致：`true`。
- 历史版本与复测运行记录（全部保留，未覆盖）：
  - `results/incident-timeline-reconstruct/20261225T065923Z-incident-timeline-reconstruct-ffb9b92d`（题目 revision `1`）：状态 `completed`，评分 `8/8`。
  - `results/incident-timeline-reconstruct/20261225T074742Z-incident-timeline-reconstruct-06c51ab3`（题目 revision `2`）：状态 `completed`，评分 `9/9`。
