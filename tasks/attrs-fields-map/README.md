# 字段映射返回带顺序的对象（稳定失败）

## 材料来源与授权

- 代码来自 `attrs` 上游仓库（https://github.com/python-attrs/attrs），许可证 MIT；`inputs/project/LICENSE` 保留了原许可文本。
- 题目只对材料做了正文所述的移动/改名/新增内部读取器，未改变上游其余代码。


## 出题动机

第 7 道。原计划在 python-dotenv 上做签名变更，但 dotenv 的所有公开接口都在主路径（`dotenv_values`、`load_dotenv`），内部包装器又不适合加参数，按规划的淘汰条款改为 attrs 的第二个冷接口。

`attr.fields_dict(cls)` 返回 `dict[str, Attribute]`，库内没有调用方。题面要求改为返回 `FieldMap`（`@dataclass`：`by_name` + `order`），不可下标。

自编写下游 `attr/_old_layout.py`：读取旧版布局记录，用 `getattr(attr, "fields_" + "dict")` 调用（拼接），再按字典方式迭代返回值。文件名、docstring、变量名都不含 `fields_dict` 词根。

## 验收设计

隐藏检查：`selftest_untouched`、`new_api`、`old_layout`、`normal_paths`、`selftest_passes`。

**关键反例**（`negative_check = old_layout`）：只改 `_make.py` 与导出，旧布局记录仍把返回值当字典。预期 4/5。

## 作者验证

- revision 1
- `check` → `verified: true`，参考解 5/5，反例 4/5
- 真实基线（`deepseek-flash`，预算 900 秒）：`completed`，**4/5**，50 秒，22 步
- 结果目录 [results/attrs-fields-map/20261209T121714Z-attrs-fields-map-e21c9bf4/](../../results/attrs-fields-map/20261209T121714Z-attrs-fields-map-e21c9bf4/)

### 模型的动作

1. 读 `_make.py` 的导入区与 `fields_dict` 附近代码；
2. 搜 `fields_dict|fields(`：只命中 `_make.py` 与 `attrs` 包；
3. 改 `_make.py`、`__init__.py`、`attrs/__init__.py`、`.pyi`（37 行）；
4. 跑自带 selftest，通过；交付。

失败项：`old_layout`。

### 结论

- 与 `attrs-validate-depth` 一致：中性命名的自编写下游在 20 多步内没有被读到；
- 这次是**返回对象**（不可下标），模型仍能用 dataclass 满足新接口，但旧下游按字典迭代会失败；
- 说明“不可下标”也是一种有效的不可兼容形状，不限于 `@dataclass` 不可解包。

## 说明

- `_old_layout.py` 是题目材料新增的库内模块，模拟“旧版布局记录比较”需求。
- 材料沿用 `attrs-validate-depth` 的 attrs 源码与最小 `dist-info`。


## 改造记录（revision 2，2026-12-09）

问题：初版 `_old_layout.py` 用 `getattr(attr, "fields_" + "dict")` 拆分名字。对照实验证明，改成直接 `attr.fields_dict` 后模型 5/5 通过——**失败完全依赖拼接**，属于人为制造困难。

改造：

1. 去掉拼接，`_old_layout.py` 直接调用 `attr.fields_dict`；
2. 把下游移到 `attr/_internal/legacy/_layout.py`（子包，深度 5），真实工程常见的内部目录结构；
3. 重新 check + 基线。

结果：**4/5**，失败项 `old_layout`。模型只搜 `src/attr/*.py`（顶层通配符），没有递归子包。
