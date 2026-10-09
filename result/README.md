# v0.1作业结果

`runs/<前缀>/`保存每次实际执行的SQL副本、sqlcmd原始输出、结构和数据签名，以及可追溯的结果截图。不同运行相互独立，不把旧版结果冒充新增脚本的验证结论。

## 当前可确认的实验

2026-10-03执行的最终版本已通过两个空库验证，覆盖20张表、10个视图、7类角色、HAVING和子查询、约束正反例及越权测试。运行记录见[runs/TeaShopVerify_20261003_131319](runs/TeaShopVerify_20261003_131319/README.md)。

该轮manifest为PASSED，四份结构与数据快照一致，13个SQL源文件哈希可核对；submission.json确认已生成15张结果截图。原始日志和截图均保留。

## 证据与对应要求

| 文件 | 验收内容 |
| --- | --- |
| A/B-00-create.txt、A/B-inspect.txt | 建库成功、20表、10视图、7角色及样例统计 |
| A/B-crud.txt | 商品、库存、订单和明细的插入前、插入后、更新后、删除后 |
| A/B-query.txt | 订单关联、销量与会员消费、GROUP BY/HAVING、标量/相关子查询、连接差异 |
| A/B-view.txt | 订单详情、日销售、商品销量、库存状态视图结果及断言 |
| A/B-constraint.txt | 合法数据与DEFAULT、主键/唯一/外键/CHECK/非空反例 |
| A/B-role.txt | 正常授权、本人数据隔离、店长改价、6项越权拒绝 |
| A/B-test.txt | 对账、21项非法数据与角色复核 |
| A/B-services.txt、A/B-cancellation.txt | 正常扩展业务与取消退款边界 |
| A/B-before.txt、A/B-after.txt | 双空库与回滚后结构、权限和数据一致性 |
| manifest.json | 脚本SHA-256、服务器、执行时间和SQL结果 |
| screenshots/*.png、pages/*.html | 浏览器实际截图及其日志来源页面 |
| submission.json | 截图完成状态与数量 |

## 截图真实性与复现

截图由已安装浏览器加载本地HTML并实际截取，页面原样引用对应日志、源文件行号及SHA-256；长输出分页保留。它们是SQL执行结果页面截图，不是SSMS原生截图，也不是手绘的模拟数据库界面。全部原始文本保留，便于独立核查；SQL脚本始终是复现依据。

若教师明确要求SSMS原生界面，可在SSMS打开同次运行的A-*.sql执行并补拍，展示数据库名、语句及结果。现有任务未限定截图软件。
