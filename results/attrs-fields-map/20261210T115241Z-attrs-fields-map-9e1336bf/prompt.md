# 字段查询想同时拿到“名字顺序”

`attr.fields_dict(cls)` 现在返回一个字典：键是字段名，值是字段定义。但字段的声明顺序在字典里丢了，我们做表单渲染时要按声明顺序排，只能再调一次 `fields()` 去对。

想这样改：

1. `fields_dict` 返回一个 `FieldMap` 对象（放在 `attr._make` 里，从 `attr` 也能导入），里面有两个东西：
   - `by_name`：字段名到字段定义的映射，内容和现在一样；
   - `order`：字段名的声明顺序，列表；
2. `FieldMap` 用 `@dataclass` 定义（不可变），**不要**是字典，也不能按下标或 `["x"]` 取值；
3. `fields_dict` 的类型检查与报错规则不变；
4. `attr.fields`、`attr.asdict` 等其他接口不受影响。

项目根目录附了 `selftest.py`，改完可以在项目目录下运行 `python selftest.py` 做快速自检。

## 环境

Python 3.12+，源码通过 `src/` 布局导入；`src/` 下同时包含 `attr`、`attrs`、`typing_extensions` 与包元数据。
