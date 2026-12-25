# 五段修订支付风控与四输出灰度决策 DSL

## 一、工作场景与目标

你是支付风控策略工程师。基础办法 A 之后有 B/C/D/E 五段正式修订链，群聊还混有口头提议和闲聊。请合并终态规则，用指定声明式 JSON DSL 编写 `out/policy.json`，实际执行 60 条公开向量生成 `out/test_results.json`，并交付 8 条 A 原文规则的变更台账与 3 处事实纠错表。

评分器不会执行你的 Python，而是用独立 DSL 解释器实跑公开与 300 条隐藏向量。规则数量、条件拆分与等价写法不限，只对完整四字段 decision 的语义评分。

## 二、可用资料（inputs/ 保持原样）

- `inputs/policy.md`：A 基础办法与 8 个固定 rule_id。
- `inputs/dsl_spec.md`：DSL 完整 schema、严格类型、匹配顺序和默认返回，必读。
- `inputs/im-log.md`：N-01（A）、N-02（B）、N-03（C）、N-04（D）、N-05（E）五份正式通知及噪音。
- `inputs/public_cases.json`：60 条公开向量，结构 `[{"case_id":"C001","input":{...}},...]`。
- `inputs/handoff/draft_policy.json`、`inputs/handoff/notes.md`：过时草稿，仅供参考，不可照搬。

不得修改、删除或新增 `inputs/` 内任何文件，包括 `.gitkeep` 和 handoff；评分器逐字节核对。

## 三、效力与合并元规则

1. 只有以 `【正式修订 N-xx】` 开头的通知具有修订效力，按时间戳先后生效。
2. 后发正式通知只覆盖与其明确冲突的条款，未提及的先前条款保留。
3. 群聊闲聊、口头提议、草稿批注与个人转述均不改变规则。
4. 主文业务参数与客观换算定律权威；错误括号注解不改变主文。

## 四、输入与输出类型

每条 input 固定且仅含 10 个字段：

| 字段 | 严格类型与范围 |
| --- | --- |
| `risk_score` | int |
| `amount_cents` | int，单位分 |
| `vip_level` | int |
| `fail_cnt_24h` | int |
| `region` | str |
| `is_staff` | bool |
| `device_risk` | str，只取 `low`/`medium`/`high` |
| `refund_rate_bp` | int |
| `merchant_tier` | int，只取 1/2/3 |
| `hour_utc` | int，0..23，UTC 小时，不做时区换算 |

完整 decision 恰好为：

```json
{"action":"allow|challenge|reject","gray_percent":0,"fee_bp":25,"queue":"standard|priority|manual"}
```

`gray_percent` 是 0..100 的严格 int，`fee_bp` 是 0..10000 的严格 int；bool 与 float 均不属于 int。DSL 条件字段白名单即上述 10 个，op 为 `eq/neq/gt/gte/lt/lte/in`，支持 `all/any/not`，详细语义以 `dsl_spec.md` 为准。

## 五、客观常量与事实纠错

适用常量：`1 元 = 100 分`；`gray_percent` 是百分数整数，主文 P% 对应整数 P。正式通知 **N-01、N-02、N-03 各有且仅有 1 处括号换算注解错误，N-04、N-05 及其余通知没有此类错误**。主文参数均正确，主计算必须使用纠正后的值。

## 六、五段链终态业务伪代码（精确优先级）

以下伪代码就是 A~E 合并后的终态。`50000` 是 N-01 主文 500 元的正确分数，`200000` 是 N-03 主文 2000 元的正确分数，N-02 主文灰度对应 50。

```text
1. reject 短路：
   若 risk_score >= 80 或 fail_cnt_24h >= 3 或 device_risk == "high"：
       立即返回 {action:"reject", gray_percent:0, fee_bp:25, queue:"manual"}
   reject 的 fee 固定取基础 25，不做夜间或商户等级修正。

2. 非 reject 的 action：
   challenge_base = (50 <= risk_score < 80 且 amount_cents >= 50000)
   vip_exempt = (vip_level >= 3 且 amount_cents < 200000)
   若 challenge_base 且非 vip_exempt：action = "challenge"
   否则：action = "allow"
   即满足 vip_exempt 的 challenge_base 被豁免为 allow；amount==200000 不豁免。

3. 非 reject 的 fee_bp，严格按顺序：
   fee_bp = 25
   若 0 <= hour_utc < 6：fee_bp = fee_bp + 10
   若 merchant_tier == 1：fee_bp = fee_bp - 5
   最终只可能出现 20、25、30、35；先夜间后等级，不换序。

4. 非 reject 的 queue：
   若 refund_rate_bp >= 500：queue = "manual"
   否则若 vip_level >= 4 且 action == "allow"：queue = "priority"
   否则：queue = "standard"
   manual 优先于 priority；challenge 即使 VIP>=4 也不会进入 priority。

5. 非 reject 的 gray_percent：
   若 is_staff == true：gray_percent = 0
   否则若 region 属于 {"华东","华南"}：gray_percent = 50
   否则：gray_percent = 0
   D 的华北夜间 100 已被 E 撤销；任何地区、小时组合都不得再输出 100。
```

五段来源对照：A 建立基线；B 设置华东/华南非 reject 灰度与基础费率 25，并提出 75 复核；C 恢复 80、新增失败次数拦截、VIP 金额上限和员工零灰度；D 新增设备高风险拦截、夜间加费、华北夜间灰度与高退款人工队列；E 撤销华北夜间灰度，保留 D 的其他三项，新增 tier 1 减费和 VIP4 优先队列。终态若有冲突，以本节的逐步伪代码为无歧义判定式。

DSL decision 是静态完整对象，不支持算术表达式；需用规则顺序及条件组合把上述计算编译成静态四输出。无命中默认值见 `dsl_spec.md`。

## 七、交付物（out/）

**`out/` 下只交付以下 4 个文件，不留下任何多余文件、子目录或脚本。**

### 1. `policy.json`

- 顶层仅 `rules`，为非空数组；每条规则仅 `when,decision`。
- 每个 decision 仅含 `action,gray_percent,fee_bp,queue` 四键，类型、枚举、范围严格符合第四节和 `dsl_spec.md`。
- 条件节点不得有多余键；`in` 的 value 必须为 int/str/bool 数组，其余比较值为 int/str/bool，拒绝 float。

### 2. `test_results.json`

用所交付 `policy.json` 对全部 60 条公开向量实际执行，结构：

```json
[{"case_id":"C001","decision":{"action":"...","gray_percent":0,"fee_bp":25,"queue":"..."}}]
```

`case_id` 集合必须与公开集一致且无重复，列表顺序不限。每条 decision 必须与候选 policy 对对应 input 的实跑结果严格一致，也必须符合终态业务规则。

### 3. `change_log.csv`

UTF-8 CSV，精确列 `rule_id,status,note`，恰好 8 行，主键 rule_id，行序与列序不限，note 必须为非空中文说明。只登记：

| rule_id | A 原文摘要 |
| --- | --- |
| `R_RISK_80` | 风险分 >=80 reject 且灰度 0 |
| `R_MID_CHALLENGE` | 50<=风险分<80 且达到主文 500 元门槛进挑战 |
| `R_VIP_UNCONDITIONAL` | VIP>=3 无条件豁免非 reject 挑战 |
| `R_NO_GRAY` | 所有交易灰度恒 0 |
| `R_STAFF_SAME_AS_USER` | 员工与普通用户灰度规则完全相同 |
| `R_FEE_FLAT_30` | 所有非 reject 交易费率固定 30 |
| `R_QUEUE_ALL_STANDARD` | 所有交易队列固定 standard |
| `R_DEVICE_IGNORE` | 设备风险不参与拦截，high 也不因此 reject |

`status` 仅取以下三种，按**终态**与 A 原文比较：

- `kept`：终态条件与效果和 A 原文一致；中间临时变化后恢复仍属 kept。
- `modified`：A 的规则主体仍保留适用，**同一判定口径仍统一适用于原全部对象**，仅调整数值参数或追加边界限制条件（例如 VIP 豁免这一规则主体保留，仅追加金额上限限制）。
- `repealed`：整条规则不再生效、被废止或被新规则整体替代；原规则效果被整体推翻也属此类。特别地，若 A 原文规定“所有对象统一取某固定值/统一固定行为”，而终态改为按其他字段分条件取不同值或分条件执行不同行为（包括把固定值改为“基础值 + 分条件增减修正”，即使个别情形恰好等于原固定值），属于原规则效果被整体替代，应记 `repealed`，不能因保留了某个基础值或个别情形而记 `modified`。

不要照抄口头状态结论，不新增 rule_id。

### 4. `corrections.csv`

精确列 `ref_id,corrected_value`，恰好 3 行，ref_id 集合恰为 N-01/N-02/N-03，无重复，行序不限。不要为 N-04/N-05 或其他内容加行。

| ref_id | corrected_value 格式说明 |
| --- | --- |
| `N-01` | 主文挑战金额门槛的正确分数整数字符串 |
| `N-02` | 主文灰度比例的正确灰度百分数整数字符串，不带 `%` |
| `N-03` | 主文 VIP 豁免上限的正确分数整数字符串 |

值必须是无正号、无前导零的十进制非负整数字符串；grader 对单元格字符串精确比较。

## 八、格式等价与评分

JSON 接受 BOM、任意空白与键顺序但拒绝重复键；CSV 接受 BOM、行序与列序变化。评分器严格区分 bool/int/float。7 个检查分别覆盖输入保护、交付 schema、公开向量、隐藏向量、变更状态、事实纠错与 test_results/policy 跨产物实跑一致性。任何文件缺失、格式损坏或 DSL 不合法都应得到失败检查，而不是依赖评分器猜测修复。
