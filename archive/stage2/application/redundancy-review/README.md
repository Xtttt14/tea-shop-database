# 六项冗余补充核对证据

核对日期：2026-10-14。仅执行SELECT和系统目录查询，未修改业务数据、表结构、授权或应用代码，未重跑会创建订单的测试。完整结论见[检查表第6.1节](../../../../result/stage2/reviews.md)。

## 范围与实际结果

| 检查 | 本轮结果 |
| --- | --- |
| 原v0.1库 | `TeaShopWeek6_20261014_Aligned_v01`：dbo20表，无4张被询问的app表 |
| 原v1.0库 | `TeaShopWeek6_20261014_Aligned_v10`：dbo20表，无4张被询问的app表 |
| 应用库 | `TeaShopApp_20261014_MVP2`：dbo20表、app5表，4张被询问的app表均存在 |
| 原库字段 | 两个原库均有会员Phone/DisplayName/Points/Balance、库存OnHand/Reserved、成交UnitPrice/商品快照、订单CreatedAt/Channel/MemberID、员工Job及库存流水EmployeeID；原订单无PointsDecisionSource/PointsAwardSnapshot |
| D01 | 绑定账号2个；电话副本相同2个、称呼副本相同2个、缺失或不同0个 |
| D02/D03 | 扩展订单12条；来源分类符合当前代码推导12条；两个创建时间相同12条 |
| D04 | 操作事件69条；员工值与账号当前映射一致69条 |
| D05 | 库存、积分、钱包汇总差异均0；应用EARN与积分快照差异0 |
| D06 | 主要岗位MANAGER对应CASHIER、MAKE、MANAGE各1项；CASHIER与MAKER分别有对应授权。岗位与权限表达不同事实 |

原始观察时间见[输出](database-check.txt)的ObservedAt。本次默认受限环境无法连接实例，允许访问本机SQL Server后只读查询成功，退出码0。当前样例一致不证明未来写入不会出现不一致，EmployeeID相同不证明历史映射永远不变，两个时间相同不证明语义相同。

## 证据文件与复核方式

- [只读核对SQL](read-only-check.sql)：系统目录存在性、原库属性、当前列/默认值、汇总数据、CHECK及相关触发器。
- [本轮实际输出](database-check.txt)：不输出个人资料值或密码，只输出结构、计数、汇总与约束定义。

SQL固定读取上述两个原库目录，并要求当前库为应用MVP2库；复核时使用有读取权限的连接，在该应用库执行该文件。库名变化需先明确范围再调整，不可将应用库的新增字段算作原库已有结构。本轮只做核查，D01—D04的精简/语义建议尚未部署。
