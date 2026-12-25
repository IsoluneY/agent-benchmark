# 多源日志故障时间线还原与复盘一致性

## 出题动机

支付网关故障复盘需要从监控告警、维护窗口、发布回滚流水、无时区本地探针日志和海量请求流水中还原精确时间线，同时合并多轮修订制度。本题为稳定性复盘场景原创合成题，模拟 A（N-01）→ B（N-02）→ C（N-03）三轮正式修订对部分口径的交叉覆盖与保留，检验 Agent 对时区换算（UTC+8 本地时间减 8 小时转 UTC 并处理跨午夜日期回退）、维护窗口闭区间“只剔 warning 保留 critical”规则、根因回溯左闭右开窗口与同刻字典序打破、回滚后探针连续 3 次 ok 的第 3 次时刻定位、探针请求剔除分母分子，以及四舍五入 bp 与精确交叉相乘定级差异的综合处理能力。

所有告警指纹、部署 ID、探针记录、请求流水、人物与制度文本均为原创合成数据，不含任何真实生产或个人隐私信息，可公开分享。使用 AI 辅助生成输入与脚本，经独立脚本和 bench.py check 验证。

## 验收设计

终态核心口径（详见 `prompt.md`）：
- 修订链：N-01（A）确立时区、30 分钟回溯、`T3 - t_rb` MTTR 与 P 级阈值；N-02（B）提出维护窗口告警全删、MTTR 改为 `T3 - T0`、错误率分母含探针；N-03（C）将回溯改为 60 分钟、维护窗口改为只剔 `warning` 保留 `critical`、分子分母只算 `is_probe == "0"` 业务请求，并保留 B 的 `T3 - T0` MTTR。
- 客观事实纠正：N-01 括号误写减 8 小时为 `288000 秒`（正确 `"28800"`）、N-02 括号误写 1% 为 `10 bp`（正确 `"100"`）、N-03 括号误写 60 分钟为 `36000 秒`（正确 `"3600"`）；主计算必须使用纠正后的正确值。
- 舍入与定级分离：`error_rate_bp` 用 `Decimal` `ROUND_HALF_UP`；`p_level` 用精确交叉相乘（5% 对应 500 bp，1% 对应 `p2_bp` 正确换算值）。本题数据中业务请求 `failed_biz=10`、`total_biz=1001`，精确比值为约 99.90 bp（`<100 bp`）故判 `"P3"`，而四舍五入后 `error_rate_bp` 恰为 `100`，可有效区分“拿舍入后 bp 定级”的错误解法。

8 个独立检查项（每个均在独立 `try/except Exception` 中执行）：
1. `inputs_preserved`：`workspace/inputs` 文件集合与字节与原题 `inputs/` 完全一致。
2. `fact_corrections`：`out/corrections.csv` 恰好 3 行、无重复 `ref_id`、集合精确为 `N-01/N-02/N-03` 且字符串精确等于正确值。
3. `maintenance_filter`（`negative_check`）：`incident.json` 的 `t0_utc` 与期望一致，且维护窗口过滤后的 `alerts_clean.csv`（精确 4 列、主键唯一、`alert_count` 整数格式）与期望聚合完全一致（涵盖窗口内 `warning` 剔除、`critical` 保留、闭区间端点处理及指纹聚合）。
4. `timeline_points`：`incident.json` 精确 8 键、字段严格类型正确，四个时间戳格式合法且 `t0_utc`、`t_deploy_utc`、`t_rb_utc`、`t3_utc` 均等于期望值。
5. `mttr_and_root_cause`：`mttr_seconds`（严格 int）与 `root_cause_deploy_id` 等于期望，并校验候选自身 `mttr_seconds == t3 - t0` 秒数。
6. `error_rate_and_level`：`error_rate_bp`（严格 int）与 `p_level` 等于期望。
7. `report_sync`：宽松解析 `out/postmortem.md`（忽略前后空白、容忍 `|---|---|` 或 `| --- | --- |` 分隔行），校验固定二级标题 `## 时间线`、表头 `| 节点 | UTC 时间 |`、首列依次为 `T0/根因部署/回滚/恢复确认` 的 4 行表格和 3 条 `- ` 键值行存在且提取值与候选自身 `incident.json` 完全一致（不与期望值直接比，以考察报告与数据文件的同步性）。
8. `cross_artifact_consistency`：`out/` 恰好 4 个规定文件；校验 `incident.json` 时间顺序与 MTTR 算术自洽、`postmortem.md` 与 `incident.json` 同步，并与期望 `incident` 及 `alerts_clean` 一致。

反例与边界设计：
- 参考解分数：**8/8**。
- 反例 `evaluation/negative.py` 调用 `solve(workspace, drop_all_maintenance_alerts=True)`，沿用已被 C 废止的 B 版“维护窗口内告警全删（连 critical 也删）”规则，并用错误时间线同步重新生成 `incident.json` 与 `postmortem.md`，保持 `report_sync` 自洽通过，`corrections.csv` 也保持正确。
- 实测反例分数：**3/8**；实际失败 check IDs 为 `maintenance_filter`、`timeline_points`、`mttr_and_root_cause`、`error_rate_and_level`、`cross_artifact_consistency`。通过的 3 项为 `inputs_preserved`、`fact_corrections`、`report_sync`。反例下 T0 从 `2026-11-20T03:12:05Z` 后移为 `2026-11-20T03:45:00Z`，根因变为 `DEP-NG-018`、MTTR 变为 `2740` 秒、错误率变为 `86` bp，但 `postmortem.md` 与 `incident.json` 彼此一致，因此 `report_sync` 按设计通过，而目标项 `maintenance_filter` 稳定失败。
- 关键边界样本（均已断言真实存在且影响输出）：
  - 维护窗口 `03:00:00Z–03:30:00Z` 内有一条 `03:05:00Z` 更早的 `warning`（应剔除）与一条 `03:12:05Z` 的 `critical`（早于所有窗口外告警，保留后 T0 即为它；误删窗口内全部告警会使 T0 后移到 `03:45:00Z`）；另有正好落在窗口起点 `03:00:00Z` 的 warning 与正好落在终点 `03:30:00Z` 的 critical/warning 测试闭区间端点；第二个维护窗口及全无效指纹（聚合后不出现）进一步验证 `alerts_clean.csv`。
  - 根因部署窗口在 `t0 - 3600` 秒（`02:12:05Z`）恰有一条 `deploy`（同刻另有 `deploy_id` 字典序更小的 `DEP-A-TIE`，验证字典序最大者获胜），若误用严格左开排除它会退到更早的 `DEP-OLD-0140`（`01:40:00Z`）；`t0 - 3601` 秒部署在窗口外；正好 `t0` 时刻有一条 `DEP-AT-T0` 必须被右开区间排除；窗口内还混有非 gateway 的 deploy。
  - 回滚边界：根因部署时刻 `02:12:05Z` 恰有一条 `rollback`（测试 `ts > t_deploy` 严格大于，真正回滚在 `04:30:00Z`，另有 `05:10:00Z` 更晚回滚干扰取最晚者）。
  - 探针时区与区间：`t_rb` 之前紧邻有连续 2 条 `ok`（若漏掉 `ts_utc >= t_rb` 过滤会提前凑满 3 次 ok）；正好 `t_rb` 时刻有一条 `ok`（若误用 `>` 会推迟 T3），其后第 20、40、70 秒均有 `ok`，使三种错误过滤方式算出的 T3 各不相同（已断言）；日志含本地时间跨午夜转为 UTC 后日期回退样本（如 `2026-11-21 00:05:00` → UTC `2026-11-20T16:05:00Z` 及 `2026-11-20 00:15:00` → UTC 前一日）；若把本地时间直接当 UTC 用 T3 会错到中午。
  - 请求窗口与分母：正好在 `t0` 与 `t3` 的业务请求各计入（闭区间），`t0-1s` 和 `t3+1s` 处各有 20 条 503 业务请求干扰开区间误写；窗口内混有 320 条 `is_probe="1"` 探针请求（绝大多数为 503，若按 B 口径混入分子分母，错误率 bp 会从 100 飙到约 2347 并判 P1）。
- 格式等价规则：CSV 用 `utf-8-sig` 兼容 BOM、`csv.reader(..., strict=True)` 按列名映射（接受列顺序不同）并按主键 `fingerprint` 排序比对（接受行顺序不同，拒绝重复主键与错误列集合）；`alert_count` 用 `^\d+$` 匹配并按整数值比较（接受前导零、拒绝小数点与千分位）；JSON 用 `object_pairs_hook` 拒绝重复键、`strict_equal` 严格区分 `int`/`bool`/`float`；`postmortem.md` 仅宽松解析固定结构，忽略前后空白并容忍分隔行格式差异。
- 容错与输入要求：所有文件缺失、CSV 格式错误、JSON 截断或类型错误均在各 check 内捕获，输出单行合法 JSON 并退出 `1`；`inputs/` 不得有任何字节或文件集合变动。

## 作者验证

- Revision：`1`（见 `task.json`）。
- 运行命令：在仓库根目录执行 `python -X utf8 bench.py check incident-timeline-reconstruct`。
  - 实测结果：`verified: true`，`reference.py` 得分 `8/8`，`negative.py` 得分 `3/8`，退出码为 `0`。
  - `bench.py check` 的完整 stdout 原样保存于 `evaluation/check-evidence.json`。
- `/tmp/test_incident-timeline-reconstruct.py` 独立验证结论（脚本保存在 `/tmp`，未留在任务目录）：
  - 格式等价：3 轮打乱 CSV 行序与列序、加 UTF-8 BOM、给 `alert_count` 加前导零、反转 JSON 键序改缩进，并将 `postmortem.md` 分隔行改为 `| --- | --- |`、行首尾加空格、追加自由分析段落，`grade.py` 均退出码 `0` 且 8/8 通过。
  - 类型严格：把 `mttr_seconds` 改为 `true`、把 `error_rate_bp` 改为 `100.0` 浮点，`grade.py` 均退出码 `1` 且类型检查相关项失败。
  - 敏感性：分别篡改 `incident.t0_utc`、`alerts_clean.alert_count`、`postmortem` 的 `P级别` 行、`root_cause_deploy_id`、`corrections.csv` 值、向 `out/` 添加多余文件共 6 组，每次退出码均为 `1` 且 stdout 为单行可解析 checks JSON。
  - 容错性：分别删除 `incident.json`、`alerts_clean.csv`、`postmortem.md`、整个 `out/`、写错 CSV 表头、写半截 JSON、改坏 Markdown 表头、给输入文件追加字节共 8 组，每次退出码均为 `1`（非 `2`）且输出合法 checks JSON。
  - 速度：子进程方式实测 `reference.py` 与 `grade.py` 单次运行均约 `0.02` 秒（远低于 `< 5 秒` 要求）。

<!-- LIVE_RESULTS -->
