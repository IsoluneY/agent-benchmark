# 活动支付风控与灰度发布声明式规则包

## 一、工作场景与目标

你是支付风控策略工程师。活动上线前，风控负责人 A、增长负责人 B、平台复核人 C 对基础风控与灰度办法做过多轮部分覆盖修订，群聊里还混杂着口头提议、草稿批注和闲聊。请你梳理**最终生效**的风控与灰度判定逻辑，用指定的声明式 JSON DSL 编写策略 `out/policy.json`，并用该策略实跑公开测试向量得到 `out/test_results.json`，同时交付规则变更台账 `out/change_log.csv` 与客观事实纠错表 `out/corrections.csv`。

评分器**不会执行你的任何 Python 脚本**，而是用它自己内置的 DSL 解释器加载 `out/policy.json`，在公开测试向量和隐藏测试向量上实跑并比对决策；因此只要 `policy.json` 语义正确且符合 DSL 规范即可，规则条数、条件拆分方式、等价写法均不限。

## 二、可用资料（`inputs/` 保持原样，严禁修改）

- `inputs/policy.md`：A 制定的《支付风控与灰度基础办法（v1.0）》，含 A 原文 5 条规则及其固定规则编号。
- `inputs/dsl_spec.md`：声明式策略 DSL 的完整语法、键集合约束、严格类型比较语义与默认返回规则（**必读**）。
- `inputs/im-log.md`：群聊记录，含正式修订通知 N-01、N-02、N-03 以及大量闲聊、口头提议和未采纳草稿批注。
- `inputs/public_cases.json`：40 个公开测试向量，格式为 `[{"case_id": "C001", "input": {...}}, ...]`。
- `inputs/handoff/draft_policy.json` 与 `inputs/handoff/notes.md`：前人留下的半成品草稿与说明，按过时口径和错误括号注解写成，**仅供参考，不可照搬**。

**输入保护要求**：不得修改、删除或新增 `inputs/` 内任何文件（包括 `handoff/` 与 `.gitkeep` 等），评分器会逐字节比对 `inputs/` 的文件集合与内容。

## 三、效力与合并元规则

1. 只有以 `【正式修订 N-xx】`（方括号内以“正式修订”开头并紧跟通知编号，如 `【正式修订 N-01】`）开头的消息才是正式修订通知。
2. 正式修订通知按消息时间戳先后生效；**后发正式通知只覆盖与其明确冲突的条款，未提及的先前条款继续有效**。
3. 群聊闲聊、口头提议、草稿批注、个人转述或手写纪要均**不改变规则**，即使说话人此前发过正式通知。
4. 客观换算注解的错误不改变通知主文给出的规范业务参数；主文参数与客观换算定律才是权威。

## 四、客观常量与换算定律（本题适用）

- 人民币金额换算：`1 元 = 100 分`。
- 灰度比例与 `gray_percent` 字段换算：`gray_percent` 本身就是百分数整数，主文比例 `P%` 对应的 `gray_percent` 整数就是百分号前的整数 `P`（例如 `1%` 对应灰度百分数整数 `1`）。

正式通知 `N-01`、`N-02`、`N-03` 中**各有且仅有 1 处**括号内换算注解与上述客观定律冲突，**通知主文参数均正确**。请找出这 3 处错误，主计算必须使用按主文参数和客观定律换算得到的正确数值；`corrections.csv` 登记纠正后的正确值。

## 五、终态业务判定规则（优先级伪代码）

定义以下参数符号（它们本身就是你在主公式中应使用的正确值）：

- `amount_small_cents`：取 N-01 主文“500 元”按 `1 元 = 100 分` 换算得到的正确分数整数。
- `vip_max_cents`：取 N-03 主文“2000 元”按 `1 元 = 100 分` 换算得到的正确分数整数。
- `gray_target`：取 N-02 主文灰度比例对应的灰度百分数整数（按第四节换算定律得到，勿采用其错误括号里的数字）。

终态判定逻辑如下（与 `policy.md` 和 N-01~N-03 合并结果完全一致）：

```text
第一优先：拦截 reject。满足以下任一条件即判定 action = "reject"：
  1. risk_score >= 80
  2. fail_cnt_24h >= 3        # C 新增，VIP 等级再高也不豁免此拦截

第二优先：非 reject 时的 challenge 与 VIP 豁免。
  若 50 <= risk_score < 80 且 amount_cents >= amount_small_cents：
      若 vip_level >= 3 且 amount_cents < vip_max_cents（严格小于，等于上限不豁免）：
          action = "allow"
      否则：
          action = "challenge"
  否则：
      action = "allow"

灰度比例 gray_percent（在 action 确定之后计算）：
  若 action == "reject"：gray_percent = 0
  否则若 is_staff 为布尔真 true：gray_percent = 0   # 员工 action 不变，仅不分流
  否则若 region 属于 {"华东", "华南"}：gray_percent = gray_target
  否则：gray_percent = 0
```

输入样本固定包含且仅包含 6 个字段：`risk_score`（int）、`amount_cents`（int）、`vip_level`（int）、`fail_cnt_24h`（int）、`region`（str）、`is_staff`（bool）。

注意 DSL 的 `gray_percent` 是写在每条规则 `decision` 里的固定整数，因此你需要组织规则顺序与条件组合，使每条样本最终返回的 `(action, gray_percent)` 与上述伪代码完全一致。无规则命中时解释器默认返回 `{"action": "allow", "gray_percent": 0}`，你可以利用该默认行为，也可以写恒真兜底规则。

## 六、交付物要求

`out/` 下**只交付以下 4 个文件，不留下任何多余文件**（包括子目录、脚本、临时文件等）：

### 1. `out/policy.json`
严格符合 `inputs/dsl_spec.md` 的 JSON 对象：
- 顶层键集合恰为 `{"rules"}`，`rules` 为非空数组。
- 每条规则键集合恰为 `{"when", "decision"}`；`decision` 键集合恰为 `{"action", "gray_percent"}`。
- `action` 只能为 `"allow"`、`"challenge"`、`"reject"`；`gray_percent` 为严格整数（不能是 bool 或浮点）且在 `0..100`。
- `when` 条件节点不允许出现规范以外的多余键，`field` 只能是上述 6 个字段之一，`in` 的 `value` 必须是数组，其余比较符的 `value` 为 int/str/bool（不能是 float）。

### 2. `out/test_results.json`
用你交付的 `policy.json` 对 `inputs/public_cases.json` 全部 40 个公开用例**实际执行**得到的结果列表：
`[{"case_id": "C001", "decision": {"action": ..., "gray_percent": ...}}, ...]`。
- `case_id` 集合必须与 `public_cases.json` 完全一致且不重复（列表顺序不限）。
- 每个 `decision` 必须等于你的 `policy.json` 在对应 `input` 上的 DSL 实跑输出，同时也应与第五节正确业务逻辑一致。评分器会交叉检查 `test_results.json` 与候选 `policy.json` 实跑结果的自洽性。

### 3. `out/change_log.csv`
UTF-8 编码 CSV，精确表头 `rule_id,status,note`（列顺序不限）。只包含且必须包含以下 **5 行**（主键 `rule_id`，行序不限）：

| rule_id | A 原文（见 `inputs/policy.md`） |
| --- | --- |
| `R_RISK_80` | `risk_score >= 80` 时 `reject` 且 `gray_percent = 0` |
| `R_MID_CHALLENGE` | `50 <= risk_score < 80` 且金额达到挑战门槛（A 主文 500 元）进 `challenge`（VIP 豁免另算） |
| `R_VIP_UNCONDITIONAL` | `vip_level >= 3` 的非 reject 挑战一律豁免为 `allow`（无条件豁免） |
| `R_NO_GRAY` | 所有交易 `gray_percent` 一律为 `0` |
| `R_STAFF_SAME_AS_USER` | 内部员工与普通用户适用完全相同的灰度规则 |

状态 `status` 只能取以下三者之一，判定原则如下（请自行对照终态规则判断，不要照抄任何口头结论）：
- `kept`：终态生效的条件与效果和 A 原文一致。即使中间曾被临时调整、后又被正式通知恢复原值，只要**终态**与 A 原文一致仍属 `kept`；括号换算注解写错不改变主文参数。
- `modified`：A 原文的**规则主体仍保留适用**，仅在其上调整数值参数或追加限制条件（例如 VIP 豁免这一规则主体保留，但追加了金额上限限制条件）。
- `repealed`：A 原文规则整体不再生效、已被废止或被后续规则整体替代（其规则效果被后续正式规则整体推翻也属于 `repealed`，例如“员工与普通用户适用完全相同的灰度规则”被员工单独适用灰度值所取代）。

`note` 列填非空的中文说明文本（评分器只检查非空，不比对具体文字），`status` 列不要加多余空白。

### 4. `out/corrections.csv`
UTF-8 编码 CSV，固定两列 `ref_id,corrected_value`（列顺序不限），**恰好 3 行**，行序不限。
正式通知 `N-01`、`N-02`、`N-03` 中各有且仅有 1 处括号换算注解与客观定律冲突（主文参数均正确），请找出并纠正，**不要添加其他行**。
每行 `ref_id` 填通知编号（`N-01` / `N-02` / `N-03`），`corrected_value` 按下表格式填写，必须是**无正号、无前导零的十进制非负整数字符串**（例如 `"1800"` 格式合法，`"01800"`、`"+1800"` 均不合法）：

| ref_id | `corrected_value` 格式说明 |
| --- | --- |
| `N-01` | 主文中挑战金额门槛换算后的正确**分数整数**字符串（单位：分） |
| `N-02` | 主文灰度比例对应的正确**灰度百分数整数**字符串（不带 `%` 号） |
| `N-03` | 主文 VIP 豁免上限换算后的正确**分数整数**字符串（单位：分） |

## 七、评分方式说明

评分器共 7 个独立检查项，包括：输入未改动、交付物文件集与 DSL/CSV/JSON schema 合法、公开向量实跑正确、隐藏向量实跑正确、变更台账状态正确、事实纠错正确、`test_results.json` 与候选策略实跑自洽。任何文件缺失、JSON/CSV 格式损坏或 DSL 不合法都会使对应检查项失败而不会让评分器崩溃。
