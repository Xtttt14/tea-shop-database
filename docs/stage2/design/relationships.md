# 联系清单：34 条声明外键

列方向固定：**每条子记录→父记录数**与**每条父记录→子记录数**。两列均写最小..最大，避免把父端必须被引用误读出来。所有父端最小值在实际 DDL 中均为0；最大值从子外键是否唯一判断。复合外键作为一条联系计数。

| 编号 | 业务联系 | 父端点 ← 子端点/字段 | 子→父 | 父→子 | D依据及C/U差异 |
| --- | --- | --- | --- | --- | --- |
| R01 | 商品具有标准配方项 | Product.(ProductID) ← Recipe.(ProductID) | 1..1 | 0..N | D：[Recipe DDL](../../../sql/01-schema.sql#L23)，非空FK；子FK非全局唯一。D可无配方；C可售需完整配方，BR07/I01 |
| R02 | 物料用于配方项 | Ingredient.(IngredientID) ← Recipe.(IngredientID) | 1..1 | 0..N | D：[Recipe DDL](../../../sql/01-schema.sql#L23)，非空FK；子FK非全局唯一。每行必有物料；物料可暂不用于商品，BR07 |
| R03 | 物料具有库存汇总 | Ingredient.(IngredientID) ← Stock.(IngredientID) | 1..1 | 0..1 | D：[Stock DDL](../../../sql/01-schema.sql#L28)，非空FK；该外键即子PK。共享PK保证至多一行；销售所需库存行是C，BR07/I01 |
| R04 | 商品适用营销活动 | Product.(ProductID) ← Promotion.(ProductID) | 0..1 | 0..N | D：[Promotion DDL](../../../sql/01-schema.sql#L46)，可空FK；子FK非全局唯一。CK_Promotion_Rule：折扣/买赠须1..1商品，充值赠送为0；BR17 |
| R05 | 会员持有券实例 | Member.(MemberID) ← MemberCoupon.(MemberID) | 1..1 | 0..N | D：[MemberCoupon DDL](../../../sql/01-schema.sql#L52)，非空FK；子FK非全局唯一。同会员同规则至多一张；领券次数业务U，BR16/I05 |
| R06 | 券规则实例化 | Coupon.(CouponID) ← MemberCoupon.(CouponID) | 1..1 | 0..N | D：[MemberCoupon DDL](../../../sql/01-schema.sql#L52)，非空FK；子FK非全局唯一。规则可无实例，BR16 |
| R07 | 会员发起充值 | Member.(MemberID) ← RechargeRecord.(MemberID) | 1..1 | 0..N | D：[RechargeRecord DDL](../../../sql/01-schema.sql#L57)，非空FK；子FK非全局唯一。充值请求必有会员，BR18–20 |
| R08 | 活动作为充值赠送来源 | Promotion.(PromotionID) ← RechargeRecord.(PromotionID) | 0..1 | 0..N | D：[RechargeRecord DDL](../../../sql/01-schema.sql#L57)，可空FK；子FK非全局唯一。D仅可空FK，不核类型/时效；BR20/I04 |
| R09 | 会员关联销售订单 | Member.(MemberID) ← SalesOrder.(MemberID) | 0..1 | 0..N | D：[SalesOrder DDL](../../../sql/01-schema.sql#L65)，可空FK；子FK非全局唯一。CK_Order_Member：ONLINE为1..1，COUNTER可0..1；BR04/05 |
| R10 | 员工经办销售订单 | Employee.(EmployeeID) ← SalesOrder.(EmployeeID) | 0..1 | 0..N | D：[SalesOrder DDL](../../../sql/01-schema.sql#L65)，可空FK；子FK非全局唯一。D不核收银岗位或在职；BR45/I09 |
| R11 | 订单选用归属会员的券 | MemberCoupon.(MemberCouponID,MemberID) ← SalesOrder.(MemberCouponID,MemberID) | 0..1 | 0..N | D：[SalesOrder DDL](../../../sql/01-schema.sql#L65)，可空FK；子FK非全局唯一。复合FK，CK防止用券时MemberID为空；过滤唯一仅限制非取消/退款订单子集，历史仍0..N；BR05/15 |
| R12 | 订单包含成交行 | SalesOrder.(OrderID) ← OrderItem.(OrderID) | 1..1 | 0..N | D：[OrderItem DDL](../../../sql/01-schema.sql#L79)，非空FK；子FK非全局唯一。业务有效订单需1..N明细，D允许0；BR08/I01 |
| R13 | 商品被成交行引用 | Product.(ProductID) ← OrderItem.(ProductID) | 1..1 | 0..N | D：[OrderItem DDL](../../../sql/01-schema.sql#L79)，非空FK；子FK非全局唯一。快照不必等于商品现值；BR09/10 |
| R14 | 订单记录本单优惠 | SalesOrder.(OrderID) ← OrderPromotionUsage.(OrderID) | 1..1 | 0..1 | D：[OrderPromotionUsage DDL](../../../sql/01-schema.sql#L86)，非空FK；该外键即子PK。优惠可无；PK只限制至多一条，无法核订单头一致性；BR11/13/I04 |
| R15 | 活动作为销售优惠来源 | Promotion.(PromotionID) ← OrderPromotionUsage.(PromotionID) | 0..1 | 0..N | D：[OrderPromotionUsage DDL](../../../sql/01-schema.sql#L86)，可空FK；子FK非全局唯一。CK来源PROMOTION时1..1，否则0；不核活动为销售类型；BR13/17 |
| R16 | 券实例作为销售优惠来源 | MemberCoupon.(MemberCouponID) ← OrderPromotionUsage.(MemberCouponID) | 0..1 | 0..N | D：[OrderPromotionUsage DDL](../../../sql/01-schema.sql#L86)，可空FK；子FK非全局唯一。CK来源COUPON时1..1，否则0；不核与订单选券/会员一致；BR14/I04 |
| R17 | 订单发生支付/退款尝试 | SalesOrder.(OrderID) ← Payment.(OrderID) | 1..1 | 0..N | D：[Payment DDL](../../../sql/01-schema.sql#L92)，非空FK；子FK非全局唯一。UX_Payment_OneSuccess仅对(OrderID,Kind)成功子集唯一，所有尝试仍N；BR25/26 |
| R18 | 退款追溯原支付记录 | Payment.(PaymentID) ← Payment.(OriginalPaymentID) | 0..1 | 0..N | D：[Payment DDL](../../../sql/01-schema.sql#L92)，可空FK；子FK非全局唯一。PAY原引用为0；REFUND为1..1且不自指；无同单/成功PAY/无环保证；BR27/I08 |
| R19 | 会员拥有钱包变动 | Member.(MemberID) ← WalletLedger.(MemberID) | 1..1 | 0..N | D：[WalletLedger DDL](../../../sql/01-schema.sql#L100)，非空FK；子FK非全局唯一。未核会员与来源订单/充值一致；BR21/22/I07 |
| R20 | 订单引发钱包变动 | SalesOrder.(OrderID) ← WalletLedger.(OrderID) | 0..1 | 0..N | D：[WalletLedger DDL](../../../sql/01-schema.sql#L100)，可空FK；子FK非全局唯一。SPEND/REFUND需1..1；RECHARGE/BONUS为0；ADJUST可选且可与充值同时存在；BR22 |
| R21 | 充值引发钱包变动 | RechargeRecord.(RechargeID) ← WalletLedger.(RechargeID) | 0..1 | 0..N | D：[WalletLedger DDL](../../../sql/01-schema.sql#L100)，可空FK；子FK非全局唯一。RECHARGE/BONUS需1..1；SPEND/REFUND为0；ADJUST可选；无成功状态保证；BR19/22 |
| R22 | 会员发起兑换 | Member.(MemberID) ← PointExchange.(MemberID) | 1..1 | 0..N | D：[PointExchange DDL](../../../sql/01-schema.sql#L107)，非空FK；子FK非全局唯一。与会员券持有人独立FK，可能矛盾；BR40/I05 |
| R23 | 券规则被兑换 | Coupon.(CouponID) ← PointExchange.(CouponID) | 1..1 | 0..N | D：[PointExchange DDL](../../../sql/01-schema.sql#L107)，非空FK；子FK非全局唯一。与会员券规则独立FK，可能矛盾；BR40/I05 |
| R24 | 兑换关联所发会员券 | MemberCoupon.(MemberCouponID) ← PointExchange.(MemberCouponID) | 1..1 | 0..N | D：[PointExchange DDL](../../../sql/01-schema.sql#L107)，非空FK；子FK非全局唯一。MemberCouponID无UNIQUE；不能凭一条样例画1:1；BR39/40/I05 |
| R25 | 会员拥有积分变动 | Member.(MemberID) ← PointLedger.(MemberID) | 1..1 | 0..N | D：[PointLedger DDL](../../../sql/01-schema.sql#L113)，非空FK；子FK非全局唯一。未核会员与订单/兑换持有人一致；BR37/40/I07 |
| R26 | 订单引发积分变动 | SalesOrder.(OrderID) ← PointLedger.(OrderID) | 0..1 | 0..3 | D：[PointLedger DDL](../../../sql/01-schema.sql#L113)，可空FK；子FK非全局唯一。EARN/REVERSE需1..1；REDEEM为0；ADJUST可选；同OrderID+Kind过滤唯一，结合类型CHECK每订单最多3条积分流水；BR37/38 |
| R27 | 兑换引发积分变动 | PointExchange.(ExchangeID) ← PointLedger.(ExchangeID) | 0..1 | 0..2 | D：[PointLedger DDL](../../../sql/01-schema.sql#L113)，可空FK；子FK非全局唯一。REDEEM需1..1；EARN/REVERSE为0；ADJUST可选；同ExchangeID+Kind过滤唯一，结合类型CHECK每兑换最多2条积分流水；BR39 |
| R28 | 订单具有配送任务 | SalesOrder.(OrderID) ← Delivery.(OrderID) | 1..1 | 0..1 | D：[Delivery DDL](../../../sql/01-schema.sql#L121)，非空FK；该外键即子PK。业务DELIVERY需1..1任务，PICKUP需0；D仅PK/FK，未跨表强制；BR35/I01 |
| R29 | 员工承接配送任务 | Employee.(EmployeeID) ← Delivery.(RiderID) | 0..1 | 0..N | D：[Delivery DDL](../../../sql/01-schema.sql#L121)，可空FK；子FK非全局唯一。ASSIGNED/IN_TRANSIT/DELIVERED须1..1；其他可0..1；不核Job/在职；BR36/I09 |
| R30 | 物料发生库存变动 | Ingredient.(IngredientID) ← StockMovement.(IngredientID) | 1..1 | 0..N | D：[StockMovement DDL](../../../sql/01-schema.sql#L127)，非空FK；子FK非全局唯一。必有物料；不自动同步Stock；BR32/33/I02 |
| R31 | 订单关联库存耗用 | SalesOrder.(OrderID) ← StockMovement.(OrderID) | 0..1 | 0..N | D：[StockMovement DDL](../../../sql/01-schema.sql#L127)，可空FK；子FK非全局唯一。D所有Kind均可空或非空；SALE必须关联订单仅业务意图；BR33 |
| R32 | 员工经办库存变动 | Employee.(EmployeeID) ← StockMovement.(EmployeeID) | 1..1 | 0..N | D：[StockMovement DDL](../../../sql/01-schema.sql#L127)，非空FK；子FK非全局唯一。必有员工；未核岗位资格/调整审核；BR33/34/I09 |
| R33 | 订单预留物料 | SalesOrder.(OrderID) ← StockReservation.(OrderID) | 1..1 | 0..N | D：[StockReservation DDL](../../../sql/01-schema.sql#L134)，非空FK；子FK非全局唯一。UNIQUE(OrderID,IngredientID)；有效需求须覆盖只是业务约束；BR30/31 |
| R34 | 物料被订单预留 | Ingredient.(IngredientID) ← StockReservation.(IngredientID) | 1..1 | 0..N | D：[StockReservation DDL](../../../sql/01-schema.sql#L134)，非空FK；子FK非全局唯一。有物料无Stock也不违反此FK；与Stock为经Ingredient的派生联系，不另画直接FK；BR07/32 |

## 多对多、重复路径与高阶联系

Recipe实现Product–Ingredient的M:N，联合主键保留Quantity；StockReservation实现SalesOrder–Ingredient的M:N，联合候选键保留数量与生命周期；MemberCoupon实现Member–Coupon的M:N，但同会员同规则限一张并保留实例状态。OrderItem是订单–商品的关联弱实体，可用多个行号重复同商品，不设(OrderID,ProductID)唯一。

SalesOrder既关联Member，又通过复合FK关联MemberCoupon，是两条用途不同的联系。订单头的券与OrderPromotionUsage的券是两条不同路径，不能合并掩盖未校验的一致性。StockMovement与StockReservation都引用Ingredient，但没有直接引用Stock；共用字段名不能创造额外FK。

Payment自关联只表示原记录存在。StockMovement与PointExchange保留事件主键及所有参与方，不将同一事件拆成无标识的多个独立二元关系。未发现额外已声明的三元约束或无目标外键的type+id多态关联；来源选择与ADJUST例外见BR22/38。

所有FK未声明ON DELETE/ON UPDATE，默认NO ACTION；有引用的父键删除/修改会被阻止，无引用父记录和先删除子记录仍可删。历史保护另见BR44。
