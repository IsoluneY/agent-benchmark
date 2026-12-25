# `session_rules.json` 声明式规则 DSL 规范

本 DSL 是固定键集合的规则 JSON，不允许自由表达式。顶层必须且只能含：

```text
gap_seconds, gap_inclusive, attribution, attribution_tiebreak, filters,
billing_day_offset_seconds, billing_day_anchor, zero_session_accounts,
timestamp_formats
```

对象键集合必须精确。秒数必须是 JSON 非负 integer；布尔字段必须是 JSON boolean，不能用 0/1；字符串和数组类型严格检查。

## 字段 schema

- `gap_seconds`：非负整数秒，终态为 1800。
- `gap_inclusive`：布尔；`true` 表示相邻有效事件秒差 `<=gap_seconds` 时同会话，`>gap_seconds` 才切开。
- `attribution`：枚举 `"last_touch"`。
- `attribution_tiebreak`：枚举 `"event_id_max"`，即最晚同秒事件取 `event_id` 字典序最大者的 channel。
- `filters`：仅含 `bot_flag, staff_prefix, user_tag_suffix` 三个字符串。
  - 剔除 `is_bot==bot_flag`；终态 bot_flag 为 `"1"`。
  - 剔除账号负责人以 `staff_prefix` 开头的账号全部事件及账号汇总行；终态为 `"EMP-T"`。
  - 剔除 `user_tag.endswith(user_tag_suffix)` 的事件；终态后缀为 `"_test"`。
- `billing_day_offset_seconds`：非负整数秒，终态为 28800。
- `billing_day_anchor`：枚举 `"first_event"`，取会话按 `(epoch,event_id)` 排序后的首事件。
- `zero_session_accounts`：布尔；`true` 表示所有未被 staff_prefix 排除的账号即使无有效事件也输出一行 0/0。
- `timestamp_formats`：恰好包含两个字符串 `"YYYY-MM-DDTHH:MM:SSZ"` 与 `"YYYY-MM-DDTHH:MM:SS+08:00"`，顺序不限。解析时分别接受末尾 `Z` 和末尾 `+08:00` 的秒级 ISO 时间戳，转成 UTC epoch 整数秒；不接受无时区或其他偏移格式。

## 固定求值顺序与输出语义

1. 对每条事件先应用 staff 账号过滤，再应用 bot 与测试标签过滤。所有过滤都剔除后才进入会话。
2. 每个账号内按 `(epoch_seconds,event_id)` 升序排列。逐个事件只与当前会话上一条有效事件比较：`diff>gap_seconds` 开新会话，否则追加。编号按时间顺序从 1 开始，`session_id=f"{account_id}-S{index:03d}"`。
3. `start_utc/end_utc` 分别为会话首/末事件的 UTC 秒，统一格式 `YYYY-MM-DDTHH:MM:SSZ`；`touch_count` 为有效事件数。
4. last-touch 归因等价于取上述排序最后一条的 channel，因而同秒由 event_id 最大者决定。
5. `billing_day=UTC日期(start_epoch+billing_day_offset_seconds)`。锚点是首事件，不是末事件或账号首事件；UTC 16:00:00（含）在 +28800 秒后进入下一日。
6. 账号汇总只含未被 staff_prefix 整体剔除的账号；zero_session_accounts=true 时包括 0 会话账号。`event_count` 是该账号有效会话内事件总数。
7. `summary.json` 的四个整数分别为会话数、账号汇总行数、全部 touch_count 之和、最大 touch_count（无会话时为 0）。

CSV 的精确列和 JSON 汇总键见 `prompt.md`。规则文件不得含账号或会话答案；评分器将在公开输入及未公开新账号、临界时间组合上执行 DSL。
