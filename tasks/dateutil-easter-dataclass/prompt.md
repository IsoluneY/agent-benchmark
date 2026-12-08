# 复活节日期想把“用了哪种历法”一起带回来

我们在做节假日排班，需要知道某年的复活节是哪天，也要记录这个日期是按哪种历法算的（东正教和西方教会的日期不一样，报表里要分开）。

现在 `dateutil.easter.easter` 只返回一个日期，用了哪种方法得自己再从参数里记一遍，容易错。想这样改：

1. `easter` 返回一个 `EasterDate` 对象（放在 `dateutil.easter` 里），里面有两个东西：`date`（现在返回的那个日期）和 `method`（实际使用的方法）；这个对象要用 `@dataclass` 定义，**不要继承 `datetime.date`**，也不要把日期运算能力带过去；
2. `date` 的日期要和现在完全一样，`method` 要能区分三种历法；
3. 其他日期的计算结果和行为都保持不变；
4. `from dateutil.easter import EasterDate` 能拿到这个类型。

项目根目录附了 `selftest.py`，改完可以在项目目录下运行 `python selftest.py` 做快速自检。

## 环境

Python 3.12+，仅使用标准库，源码通过 `src/` 布局导入。
