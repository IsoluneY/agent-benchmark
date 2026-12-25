# 前台交接 · 法语版

这是用来接待团体的三个独立业务。Réservation 对应预约单 reserve，Liste d’attente 对应候补单 wait，Infolettre 对应订阅单 news。三个地址和三套偏好可以同时填写，不能相互覆盖。为方便对照，界面按信息类别横排，底层顺序与视觉位置不一定相同。

## 班组约定

- 一张单由该业务的发行号 ticket、邮箱 email、回执语言 lang 和复选项组成。R-6、W-6、N-6 分别给预约、候补、订阅。复选项按法语标签所属业务提交。预约还带上 places，候补还带上 code。每个业务只收自己的字段，包括本次点击的提交键。接口保留控件现有 name 和 value，选中的多个 option 同名项须全部保留。
- 订阅和候补不得改动已填写的预约；各自的 Effacer 只重置本业务所有输入。停用的历史面板不得恢复旧业务，其保留的发行号仍须送达。按 notices.csv 中的入口及回车约定派送。同一业务需要发给不同服务时，仍使用同一份表单数据。
- 站内导航点击业务名就到对应的邮箱。标签点按聚焦对应字段，语言选项的标签按法语文字对应实际值。三个邮箱的 aria-describedby 都应先读各自业务的提示段，再读共同隐私声明。其他助读和键盘文案都已签核。

## 可改范围

保留 XML 可解析的 XHTML 及原有命名空间。除了下面的接线属性，元素、层次、顺序、属性和值、文案和样式原样保留。不添加脚本、隐藏副本、注释标记或其他元素。忽略命名空间前缀、属性顺序、注释和文字节点两端空白。

- form 的 action、method、novalidate；button 的 type、form、formaction、formmethod、formnovalidate；input 和 select 的 form。
- label 的 for、nav 中 a 的 href、邮箱的 aria-describedby。

法语词表：courriel 为邮箱，français / anglais 为法语 / 英语，copie 为副本，rappel 为提醒，places 为名额。
