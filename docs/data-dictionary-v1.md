# v1.0 数据字典（第六周增量与完整关系索引）

2026-10-14修订依据为[重做的第五周实体清单](design/entities.md)及[原问题清单](design/issues.md)。基线20表143列34FK，目标20活跃表141列32FK；29CHECK及5过滤唯一索引保留。兑换归属分解不解决I05全部领券政策；PointLedger仍有R26/R27的3/2条上限及I07归属约束缺口。I03等缺失事实不擅自回填。

本字典与 [v0.1 全字段字典](data-dictionary.md) 合起来构成 v1.0 全字段定义：下面列明全部20个活跃关系，19张未改表的全部字段、域、默认值、候选码与外码沿用原字典；兑换关系的差异在本页完整列出。ER、范式及设计取舍见 [第六周报告](../result/stage2/design/normalization.md)。此处的 v1.0 指数据库结构，本周不包含第7—9周应用。

| 活跃表 | 主码 | 其他候选码 | v1.0 变化 |
| --- | --- | --- | --- |
| Product | ProductID | ProductCode | 无 |
| Ingredient | IngredientID | IngredientName | 无 |
| Recipe | ProductID,IngredientID | 无 | 无 |
| Stock | IngredientID | 无 | 无 |
| Employee | EmployeeID | EmployeeCode | 无 |
| Member | MemberID | MemberCode；Phone | 无 |
| Coupon | CouponID | 无 | 无 |
| Promotion | PromotionID | PromotionCode | 无 |
| MemberCoupon | MemberCouponID | MemberID,CouponID | 新增已兑换券身份保护触发器；字段不变 |
| RechargeRecord | RechargeID | RechargeNo | 无；可空外部号是条件唯一性 |
| SalesOrder | OrderID | OrderNo | 无；券归属联合FK保留 |
| OrderItem | OrderID,LineNumber | 无 | 无；历史快照保留 |
| OrderPromotionUsage | OrderID | 无 | 无 |
| Payment | PaymentID | ReferenceNo | 无 |
| WalletLedger | WalletID | ReferenceNo | 无 |
| PointExchangeEvent | ExchangeID | ExchangeNo | 替代旧兑换表的活跃存储，移除MemberID/CouponID |
| PointLedger | PointID | 无 | ExchangeID 的外码改指新事件表 |
| Delivery | OrderID | 无 | 无 |
| StockMovement | MovementID | 无 | 无 |
| StockReservation | ReservationID | OrderID,IngredientID | 无 |

## PointExchangeEvent 全字段

| 字段 | 类型 | 空值/默认值 | 约束与含义 |
| --- | --- | --- | --- |
| ExchangeID | int | 非空，无默认 | PK；沿用原兑换ID，不自增重排 |
| ExchangeNo | varchar(30) | 非空，无默认 | UNIQUE候选码；原业务号保持 |
| MemberCouponID | int | 非空，无默认 | FK→MemberCoupon.MemberCouponID；归属与规则的唯一来源 |
| PointsCost | int | 非空，无默认 | CHECK >0；当次扣分事实 |
| Status | varchar(12) | 非空，默认SUCCESS | CHECK IN(SUCCESS,CANCELLED)；迁移保留原状态 |
| ExchangedAt | datetime2(0) | 非空，默认SYSDATETIME() | 原发生时间保持 |

`MemberCouponID` 不是此表候选码；本周不擅自增加“一张券实例最多一次兑换事件”的新唯一性规则。MemberCoupon 现有 `(MemberID,CouponID)` 唯一性仍限制同人同规则一张券，未来支持重复领券时必须重新设计候选码及回归。

新表不再有 MemberID 与 CouponID。查这两个属性时关联 MemberCoupon，或使用兼容视图。PointLedger.MemberID 仍为冗余账本属性，单列 ExchangeID 外码不能保证同一持有人，需后续事务入口核对，不能将换 FK 宣称解决了所有归属问题。

## 兼容、归档与元数据

`dbo.PointExchange` 是视图，列顺序为 ExchangeID,ExchangeNo,MemberID,CouponID,MemberCouponID,PointsCost,Status,ExchangedAt。字段类型与原表相同；由于联接视图元数据的推断，工具显示的 nullability 应以 sys.columns 为准，不能将视图列当可独立写入的表约束。`TR_PointExchange_ReadOnly`明确拒绝INSERT/UPDATE/DELETE，错误56019，不将旧写入转发到新表，也不向业务角色授权。新代码写 PointExchangeEvent；旧查询可以继续读取视图。

`archive.PointExchange` 保存旧表全部字段、主码、业务号唯一性及原外码，冻结触发器拒绝 INSERT/UPDATE/DELETE。它是备查证据，不参与活跃查询或重复扣分。已被兑换引用的会员券，其 MemberID/CouponID 修改由 `TR_MemberCoupon_ExchangeIdentity` 拒绝，防止连接重建的历史归属变化。

`evidence.Baseline(Name sysname PK, RecordCount bigint NOT NULL, Payload nvarchar(max) NOT NULL)` 保存20关系、4业务视图、显式权限和角色成员快照。Payload为确定主码顺序的JSON，保留NULL。

`evidence.MigrationHistory(Version varchar(20) PK, AppliedAt datetime2(0) NOT NULL, Description nvarchar(300) NOT NULL)` 保存本次结构版本与应用时间。这两张表和1张archive表不计入20张活跃业务表。

数据库原有10个视图保持原定义和授权；新增兼容视图后共11个业务视图。现有7类角色/9用户不变。脚本执行者需建库、备份/还原、建模式、建表/视图/触发器及调整约束权限；经营角色无这些维护权限。
