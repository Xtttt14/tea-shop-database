# 第二周：关系、属性、码与模式

本页保留v0.1基线字段定义。第六周目标结构见[v1.0字典](../stage2/data-dictionary-v1.md)，图形与参与约束见[ER模型](../stage2/er-model.md)。除兑换事件分解及其入向外码、保护触发器外，其余字段沿用本页定义。

## 1. 设计约定与表清单

本设计把第一周的业务对象转为20个关系。使用SQL Server：金额为`decimal(10,2)`，物料数量为`decimal(12,3)`，时间为`datetime2(0)`（门店当地时间），中文为`nvarchar`，业务编码和状态为`varchar`，是/否为`bit`。`PK`表示主码，`UK`表示候选码（通过唯一约束实现），`FK`表示外码。除注明“可空”外，字段均不可空。

商品的“饮品+规格”视作一个可售SKU，例如原味奶茶中杯与大杯是两条商品记录。库存管理原料和包装物；糖度、温度先作为订单制作要求，不改变标准配方。金额、库存和积分的汇总字段用于快速查看，流水和明细用于解释历史变化。

| 编号 | 业务实体 | 关系（表） | 用途 |
| --- | --- | --- | --- |
| 1 | 商品 | Product | 可售饮品规格、售价和上下架状态 |
| 2 | 物料 | Ingredient | 原料、杯具等库存物料及单位 |
| 3 | 配方 | Recipe | 商品规格与物料的标准耗用关系 |
| 4 | 汇总库存 | Stock | 每种物料的现存量和预留量 |
| 5 | 员工 | Employee | 员工识别、主要岗位、在职状态 |
| 6 | 会员 | Member | 会员识别、必要联系方式、余额和积分汇总 |
| 7 | 优惠券规则 | Coupon | 满减券的门槛、面额和有效期 |
| 8 | 商品/储值活动 | Promotion | 商品折扣、买一送一、充值赠送活动 |
| 9 | 会员券 | MemberCoupon | 某会员获得的一张券及其占用、核销状态 |
| 10 | 充值请求 | RechargeRecord | 充值本金、赠送额、支付结果和外部参考号 |
| 11 | 订单 | SalesOrder | 一笔购买的渠道、履约、金额和总状态 |
| 12 | 订单明细 | OrderItem | 每杯饮品的成交快照与制作要求 |
| 13 | 订单优惠使用 | OrderPromotionUsage | 本单使用的券或活动及优惠快照 |
| 14 | 支付退款 | Payment | 销售订单的支付、退款请求及结果 |
| 15 | 钱包流水 | WalletLedger | 本金/赠送金额的充值、消费、退款、调整 |
| 16 | 积分兑换 | PointExchange | 扣积分并发放会员券的一次兑换业务 |
| 17 | 积分流水 | PointLedger | 积分获得、兑换、冲正、调整 |
| 18 | 配送任务 | Delivery | 收件信息快照、骑手和配送节点 |
| 19 | 库存流水 | StockMovement | 入库、耗用、损耗、盘点调整等库存变化 |
| 20 | 库存预留 | StockReservation | 订单按物料预留、耗用或释放的明细 |

## 2. 各关系的属性、域与码

### 2.1 Product（商品）

| 字段 | 类型/空值/默认值 | 域与含义 |
| --- | --- | --- |
| ProductID（PK） | int，非空，无默认值 | 商品内部编号，正整数 |
| ProductCode（UK） | varchar(20)，非空 | 可售SKU编码，全店唯一，如`TEA-M` |
| ProductName | nvarchar(60)，非空 | 饮品名称 |
| CupSize | nvarchar(10)，非空 | 规格，如中杯、大杯 |
| Price | decimal(10,2)，非空 | 当前售价，>0，单位元 |
| IsActive | bit，非空，默认1 | 1上架、0下架；有历史订单的商品不物理删除 |

### 2.2 Ingredient（物料）与Recipe（标准配方）

| 表/字段 | 类型/空值/默认值 | 域与含义 |
| --- | --- | --- |
| Ingredient.IngredientID（PK） | int，非空 | 物料内部编号 |
| Ingredient.IngredientName（UK） | nvarchar(60)，非空 | 单门店统一物料名称，如茶汤、杯具 |
| Ingredient.Unit | nvarchar(10)，非空 | 计量单位，如毫升、克、套 |
| Recipe.ProductID（PK组成，FK→Product.ProductID） | int，非空 | 配方所属商品规格 |
| Recipe.IngredientID（PK组成，FK→Ingredient.IngredientID） | int，非空 | 配方使用的物料 |
| Recipe.Quantity | decimal(12,3)，非空 | 每杯标准耗用量，>0；单位与Ingredient.Unit一致 |

Recipe的联合主码为(ProductID,IngredientID)，也是唯一候选码：同一商品配方不能重复列入同一种物料。

### 2.3 Stock（汇总库存）与StockMovement（库存流水）

| 表/字段 | 类型/空值/默认值 | 域与含义 |
| --- | --- | --- |
| Stock.IngredientID（PK，FK→Ingredient.IngredientID） | int，非空 | 一种物料对应一条汇总库存 |
| Stock.OnHand | decimal(12,3)，非空 | 现存量，≥0 |
| Stock.Reserved | decimal(12,3)，非空，默认0 | 已预留未耗用量，满足0≤Reserved≤OnHand；可用量为OnHand−Reserved |
| StockMovement.MovementID（PK） | int，非空 | 库存流水编号 |
| StockMovement.IngredientID（FK→Ingredient.IngredientID） | int，非空 | 发生变化的物料 |
| StockMovement.Kind | varchar(12)，非空 | `INBOUND`入库、`RETURN`退回、`SALE`制作耗用、`LOSS`损耗、`ADJUST`盘点调整 |
| StockMovement.Delta | decimal(12,3)，非空 | 变动数量；入库/退回为正，耗用/损耗为负，调整不为0 |
| StockMovement.OrderID（FK→SalesOrder.OrderID） | int，可空 | 订单耗用时填写；入库、盘点可为空 |
| StockMovement.EmployeeID（FK→Employee.EmployeeID） | int，非空 | 经办员工 |
| StockMovement.Note | nvarchar(200)，非空 | 原因或备注，如初始入库、洒漏 |
| StockMovement.CreatedAt | datetime2(0)，非空，默认当前时间 | 发生时间 |

### 2.4 Employee（员工）与Member（会员）

| 表/字段 | 类型/空值/默认值 | 域与含义 |
| --- | --- | --- |
| Employee.EmployeeID（PK） | int，非空 | 员工内部编号 |
| Employee.EmployeeCode（UK） | varchar(20)，非空 | 员工工号，全店唯一 |
| Employee.EmployeeName | nvarchar(40)，非空 | 员工姓名或课程虚构称呼 |
| Employee.Job | varchar(20)，非空 | 主要岗位：`MANAGER`、`CASHIER`、`MAKER`、`STOCK`、`RIDER`；兼岗后续用授权关系扩展 |
| Employee.IsActive | bit，非空，默认1 | 1在职、0停用 |
| Member.MemberID（PK） | int，非空 | 会员内部编号 |
| Member.MemberCode（UK） | varchar(20)，非空 | 会员业务编号，全店唯一 |
| Member.DisplayName | nvarchar(40)，非空 | 显示名称；不作为唯一识别 |
| Member.Phone（UK） | varchar(20)，非空 | 服务所需的账号/联系方式，课程仅使用虚构值 |
| Member.Balance | decimal(10,2)，非空，默认0 | 钱包总余额，≥0；应能由WalletLedger核对 |
| Member.Points | int，非空，默认0 | 当前可用积分，≥0；应能由PointLedger核对 |

### 2.5 Coupon（优惠券规则）、Promotion（活动）与MemberCoupon（会员券）

| 表/字段 | 类型/空值/默认值 | 域与含义 |
| --- | --- | --- |
| Coupon.CouponID（PK） | int，非空 | 券规则编号 |
| Coupon.CouponName | nvarchar(60)，非空 | 满减券名称；同名活动允许存在，非候选码 |
| Coupon.MinimumAmount | decimal(10,2)，非空 | 满减门槛，≥优惠金额；推荐按优惠后商品金额判断 |
| Coupon.DiscountAmount | decimal(10,2)，非空 | 减免金额，>0 |
| Coupon.StartsAt、ExpiresAt | datetime2(0)，非空 | 有效期，StartsAt<ExpiresAt，左闭右开 |
| Promotion.PromotionID（PK） | int，非空 | 活动编号 |
| Promotion.PromotionCode（UK） | varchar(20)，非空 | 活动编码，全店唯一 |
| Promotion.PromotionName | nvarchar(60)，非空 | 活动名称 |
| Promotion.PromotionType | varchar(20)，非空 | `DISCOUNT`商品折扣、`BUY_ONE_GET_ONE`买一送一、`RECHARGE_BONUS`充值赠送 |
| Promotion.ProductID（FK→Product.ProductID） | int，可空 | 商品折扣或买赠指定商品；充值赠送为空 |
| Promotion.DiscountRate | decimal(5,4)，可空 | 折扣比例，`DISCOUNT`时为0到1之间，如0.9000；其他类型为空 |
| Promotion.StartsAt、ExpiresAt | datetime2(0)，非空 | 活动有效期，开始早于结束 |
| Promotion.IsActive | bit，非空，默认1 | 1启用、0停用 |
| MemberCoupon.MemberCouponID（PK） | int，非空 | 会员券编号 |
| MemberCoupon.MemberID（FK→Member.MemberID） | int，非空 | 券归属会员 |
| MemberCoupon.CouponID（FK→Coupon.CouponID） | int，非空 | 对应券规则 |
| MemberCoupon.Status | varchar(12)，非空，默认`AVAILABLE` | `AVAILABLE`可用、`RESERVED`占用、`USED`核销、`EXPIRED`过期 |

MemberCoupon的候选码为(MemberID,CouponID)，表示本阶段同一活动每名会员至多一张；若后续确认允许重复领券，应改用发放批次或券实例号，而不能继续使用该候选码。

### 2.6 RechargeRecord（充值请求）与WalletLedger（钱包流水）

| 表/字段 | 类型/空值/默认值 | 域与含义 |
| --- | --- | --- |
| RechargeRecord.RechargeID（PK） | int，非空 | 充值请求内部编号 |
| RechargeRecord.RechargeNo（UK） | varchar(30)，非空 | 充值业务单号，全局唯一 |
| RechargeRecord.MemberID（FK→Member.MemberID） | int，非空 | 发起充值的会员 |
| RechargeRecord.PromotionID（FK→Promotion.PromotionID） | int，可空 | 使用的充值赠送活动；无活动为空 |
| RechargeRecord.PrincipalAmount | decimal(10,2)，非空 | 实际充值本金，>0 |
| RechargeRecord.BonusAmount | decimal(10,2)，非空，默认0 | 活动赠送金额，≥0 |
| RechargeRecord.Status | varchar(12)，非空，默认`PENDING` | `PENDING`请求中、`SUCCESS`成功、`FAILED`失败、`VERIFYING`待核对；成功必须有确认时间 |
| RechargeRecord.ExternalReferenceNo（过滤唯一索引） | varchar(60)，可空 | 支付接口返回的参考号；有值时唯一 |
| RechargeRecord.RequestedAt、ConfirmedAt | datetime2(0)，前者非空默认当前时间、后者可空 | 请求及确认时间；确认不得早于请求 |
| WalletLedger.WalletID（PK） | int，非空 | 钱包流水编号 |
| WalletLedger.MemberID（FK→Member.MemberID） | int，非空 | 余额所属会员 |
| WalletLedger.Kind | varchar(10)，非空 | `RECHARGE`本金充值、`BONUS`赠送、`SPEND`消费、`REFUND`退款、`ADJUST`调整 |
| WalletLedger.Delta | decimal(10,2)，非空 | 余额变化；充值/赠送/退款为正，消费为负，调整非0 |
| WalletLedger.OrderID（FK→SalesOrder.OrderID） | int，可空 | 消费或订单退款时必须填写；充值时为空 |
| WalletLedger.RechargeID（FK→RechargeRecord.RechargeID） | int，可空 | 本金充值或赠送时填写；订单消费/退款为空 |
| WalletLedger.FundingType | varchar(12)，非空，默认`PRINCIPAL` | `PRINCIPAL`本金或`BONUS`赠送余额，用于说明资金来源/去向 |
| WalletLedger.ReferenceNo（UK） | varchar(60)，非空 | 本次余额变动的幂等参考号，唯一 |
| WalletLedger.CreatedAt | datetime2(0)，非空，默认当前时间 | 流水发生时间 |

### 2.7 SalesOrder（订单）、OrderItem（订单明细）与OrderPromotionUsage（订单优惠使用）

| 表/字段 | 类型/空值/默认值 | 域与含义 |
| --- | --- | --- |
| SalesOrder.OrderID（PK） | int，非空 | 订单内部编号 |
| SalesOrder.OrderNo（UK） | varchar(30)，非空 | 订单业务号，全局唯一 |
| SalesOrder.MemberID（FK→Member.MemberID） | int，可空 | 关联会员；线上订单必须填写，柜台普通购买可为空 |
| SalesOrder.EmployeeID（FK→Employee.EmployeeID） | int，可空 | 收银/主要经办人；线上可在后续分配 |
| SalesOrder.Channel | varchar(10)，非空 | `ONLINE`线上、`COUNTER`柜台 |
| SalesOrder.Fulfillment | varchar(10)，非空 | `PICKUP`自提、`DELIVERY`配送 |
| SalesOrder.Status | varchar(16)，非空 | `PENDING`待支付、`PAID`已付款待制作、`MAKING`制作中、`READY`待取餐、`DELIVERING`配送中、`COMPLETED`完成、`CANCELLED`取消、`REFUNDED`已退款 |
| SalesOrder.CreatedAt | datetime2(0)，非空，默认当前时间 | 下单时间 |
| SalesOrder.CompletedAt | datetime2(0)，可空 | 实际完成时间；完成订单必须填写且不早于创建时间 |
| SalesOrder.GoodsAmount | decimal(10,2)，非空 | 商品原额，>0，应与明细金额合计核对 |
| SalesOrder.DiscountAmount | decimal(10,2)，非空，默认0 | 本单优惠额，0到GoodsAmount之间 |
| SalesOrder.DeliveryFee | decimal(10,2)，非空，默认0 | 配送费，≥0；自提必须为0 |
| SalesOrder.Payable | decimal(12,2)，计算列 | 应付金额=GoodsAmount−DiscountAmount+DeliveryFee |
| SalesOrder.MemberCouponID（FK→MemberCoupon.MemberCouponID，连同MemberID校验归属） | int，可空 | 本单使用的会员券；同一有效订单不可重复占用同一券 |
| OrderItem.OrderID（PK组成，FK→SalesOrder.OrderID） | int，非空 | 所属订单 |
| OrderItem.LineNumber（PK组成） | int，非空 | 明细行号，>0；同一订单内唯一 |
| OrderItem.ProductID（FK→Product.ProductID） | int，非空 | 下单时商品规格 |
| OrderItem.ProductName、CupSize | nvarchar(60)、nvarchar(10)，非空 | 历史商品名称和规格快照 |
| OrderItem.Quantity | int，非空 | 杯数，>0 |
| OrderItem.UnitPrice | decimal(10,2)，非空 | 成交单价；普通明细>0，赠品明细为0 |
| OrderItem.IsGift | bit，非空，默认0 | 0普通购买、1买一送一赠品；赠品必须单价0，仍照常预留和耗用原料 |
| OrderItem.Sugar | nvarchar(10)，非空 | `无糖`、`三分糖`、`半糖`、`全糖` |
| OrderItem.Temperature | nvarchar(10)，非空 | `热`、`常温`、`少冰`、`正常冰` |
| OrderItem.LineAmount | decimal(21,2)，计算列 | Quantity×UnitPrice |
| OrderPromotionUsage.OrderID（PK，FK→SalesOrder.OrderID） | int，非空 | 一单一条优惠使用快照，匹配本阶段不叠加建议 |
| OrderPromotionUsage.PromotionID（FK→Promotion.PromotionID） | int，可空 | 商品折扣或买赠活动来源 |
| OrderPromotionUsage.MemberCouponID（FK→MemberCoupon.MemberCouponID） | int，可空 | 满减券来源 |
| OrderPromotionUsage.SourceType | varchar(12)，非空 | `PROMOTION`或`COUPON`；两类来源二选一 |
| OrderPromotionUsage.PromotionNameSnapshot | nvarchar(60)，非空 | 本次实际活动/券名称快照 |
| OrderPromotionUsage.DiscountAmount | decimal(10,2)，非空 | 本单因此来源的减免，≥0 |
| OrderPromotionUsage.AppliedAt | datetime2(0)，非空，默认当前时间 | 占用/应用时间 |

### 2.8 Payment（支付退款）

| 字段 | 类型/空值/默认值 | 域与含义 |
| --- | --- | --- |
| PaymentID（PK） | int，非空 | 支付记录编号 |
| OrderID（FK→SalesOrder.OrderID） | int，非空 | 对应销售订单 |
| Kind | varchar(10)，非空 | `PAY`支付、`REFUND`退款 |
| Channel | varchar(10)，非空 | `CASH`现金、`EXTERNAL`外部支付、`BALANCE`钱包 |
| Amount | decimal(10,2)，非空 | 金额，≥0；应与订单应付或原支付核对 |
| Status | varchar(10)，非空 | `PENDING`请求中、`SUCCESS`成功、`FAILED`失败、`VERIFYING`结果不明待核对 |
| ReferenceNo（UK） | varchar(60)，非空 | 幂等参考号，全局唯一，防重复支付/退款 |
| OriginalPaymentID（FK→Payment.PaymentID） | int，可空 | 退款必须指向原支付，普通支付为空且不能指向自身 |
| CreatedAt | datetime2(0)，非空，默认当前时间 | 请求或结果记录时间 |

候选码为ReferenceNo；过滤唯一索引(OrderID,Kind)在Status=`SUCCESS`时限制每单最多一次成功支付和一次成功退款，符合整单、单渠道的简化方案。

### 2.9 PointExchange（积分兑换）与PointLedger（积分流水）

| 表/字段 | 类型/空值/默认值 | 域与含义 |
| --- | --- | --- |
| PointExchange.ExchangeID（PK） | int，非空 | 兑换内部编号 |
| PointExchange.ExchangeNo（UK） | varchar(30)，非空 | 兑换业务号，唯一，用于防重复 |
| PointExchange.MemberID（FK→Member.MemberID） | int，非空 | 兑换会员 |
| PointExchange.CouponID（FK→Coupon.CouponID） | int，非空 | 被兑换的券规则 |
| PointExchange.MemberCouponID（FK→MemberCoupon.MemberCouponID） | int，非空 | 本次发放给会员的券 |
| PointExchange.PointsCost | int，非空 | 兑换扣除积分，>0 |
| PointExchange.Status | varchar(12)，非空，默认`SUCCESS` | `SUCCESS`成功、`CANCELLED`取消；本阶段推荐兑换成功后不撤销 |
| PointExchange.ExchangedAt | datetime2(0)，非空，默认当前时间 | 兑换时间 |
| PointLedger.PointID（PK） | int，非空 | 积分流水编号 |
| PointLedger.MemberID（FK→Member.MemberID） | int，非空 | 积分所属会员 |
| PointLedger.OrderID（FK→SalesOrder.OrderID） | int，可空 | 发分或订单冲正时填写 |
| PointLedger.ExchangeID（FK→PointExchange.ExchangeID） | int，可空 | 兑换扣分时填写 |
| PointLedger.Kind | varchar(12)，非空 | `EARN`获得、`REDEEM`兑换扣除、`REVERSE`订单冲正、`ADJUST`调整 |
| PointLedger.Delta | int，非空 | 获得为正，兑换/冲正为负，调整非0 |

过滤唯一索引(OrderID,Kind)和(ExchangeID,Kind)分别防止同一订单重复发分/冲正、同一次兑换重复扣分。索引只在对应外码非空时生效，因此多个普通订单的ExchangeID为空、多个兑换的OrderID为空都不会冲突。

### 2.10 Delivery（配送）与StockReservation（库存预留）

| 表/字段 | 类型/空值/默认值 | 域与含义 |
| --- | --- | --- |
| Delivery.OrderID（PK，FK→SalesOrder.OrderID） | int，非空 | 配送订单；一单最多一条配送任务 |
| Delivery.Recipient、Phone、Address | nvarchar(40)、varchar(20)、nvarchar(200)，非空 | 本次配送收件信息快照，不随会员资料修改而改变 |
| Delivery.RiderID（FK→Employee.EmployeeID） | int，可空 | 指派骑手；已指派/配送中/送达时必须填写 |
| Delivery.Status | varchar(12)，非空 | `WAITING`待分配、`ASSIGNED`已指派、`IN_TRANSIT`配送中、`DELIVERED`送达、`FAILED`异常 |
| Delivery.PickedAt、DeliveredAt | datetime2(0)，可空 | 取餐、送达时间；送达时均须填写且送达不早于取餐 |
| Delivery.ExceptionNote | nvarchar(200)，可空 | 配送异常原因及处理备注 |
| StockReservation.ReservationID（PK） | int，非空 | 预留记录编号 |
| StockReservation.OrderID（FK→SalesOrder.OrderID） | int，非空 | 需要物料的订单 |
| StockReservation.IngredientID（FK→Ingredient.IngredientID） | int，非空 | 被预留的物料 |
| StockReservation.ReservedQuantity | decimal(12,3)，非空 | 预留数量，>0 |
| StockReservation.Status | varchar(12)，非空，默认`RESERVED` | `RESERVED`已预留、`CONSUMED`已转耗用、`RELEASED`已释放 |
| StockReservation.ReservedAt | datetime2(0)，非空，默认当前时间 | 预留时间 |
| StockReservation.ReleasedAt | datetime2(0)，可空 | 耗用或释放完成时间；未结束预留为空 |

StockReservation的候选码为(OrderID,IngredientID)，保证同一订单对同一物料只保留一行预留；这使取消时可以精确、且只释放一次。

## 3. 关系联系与关键设计解释

- Product与Ingredient通过Recipe构成多对多：一个商品使用多种物料，一种物料可用于多种商品。
- Member与SalesOrder、MemberCoupon、RechargeRecord、WalletLedger、PointExchange、PointLedger均是一对多。线下普通订单的MemberID可为空。
- SalesOrder与OrderItem、Payment、StockReservation、StockMovement均是一对多；与Delivery、OrderPromotionUsage是一对零或一。订单明细保存成交价、规格和制作要求快照。
- Coupon是券规则，MemberCoupon是券的归属实例；PointExchange把“扣积分”和“发券”关联起来，PointLedger留下不可重复的扣分记录。
- Promotion管理商品折扣、买一送一、充值赠送。OrderPromotionUsage保留饮品优惠结果；RechargeRecord保留储值本金和赠送，二者不混为销售优惠。
- WalletLedger用FundingType区分本金和赠送余额，用ReferenceNo识别同一回调或请求，避免重复入账或扣款。
- Stock保存余额，StockMovement解释现存量变化，StockReservation解释尚未制作订单的预留量；三者分别回答“有多少”“为什么变”“已经承诺给谁”。

所有外码默认不级联删除：已有订单、资金或库存历史的商品/会员/物料不应被直接删除，而应停用或保留历史。

## 4. 样例元组

在初始化的 v0.1 样例库运行[第 2 周样例脚本](../../sql/week2-samples.sql)，可按主键查看 20 张表各 2—3 条虚构元组。[实际输出](../../result/stage1/week2-samples.txt)包括补演的积分兑换。脚本同步检查积分余额与流水，展示后回滚。第一阶段自动验收执行该脚本并核对执行前后的基线快照。持久化种子见[初始化脚本](../../sql/02-seed.sql)。下表列出典型业务场景。

| 表 | 样例元组（节选） | 业务含义 |
| --- | --- | --- |
| Product | (1,`TEA-M`,原味奶茶,中杯,12.00,1)；(3,`MILK-M`,鲜奶茶,中杯,18.00,1) | 两个可售SKU |
| Ingredient/Recipe/Stock | (茶汤,毫升)；(商品1,茶汤,200)；(茶汤,8600,0) | 每杯中杯奶茶耗茶汤200毫升，库存可售 |
| Employee/Member | (`E002`,示例收银,`CASHIER`)；(`M001`,测试会员甲,余额88,积分45) | 经办员工和虚构会员 |
| Coupon/Promotion/MemberCoupon | (满20减3)；(`DISC-MILK`,鲜奶茶9折,`DISCOUNT`)；(会员2,积分兑换5元券,`AVAILABLE`) | 券规则、商品活动和会员券实例 |
| RechargeRecord/WalletLedger | (`TOPUP-001`,会员1,本金100,成功)；(会员1,`RECHARGE`,+100,`PRINCIPAL`) | 成功充值及其本金入账 |
| SalesOrder/OrderItem | (`DEMO-003`,线上自提,商品额18,优惠1.80)；(订单3,鲜奶茶中杯,1杯,18.00) | 历史成交商品与优惠结果 |
| OrderPromotionUsage/Payment | (订单3,鲜奶茶9折,1.80)；(订单3,`PAY`,`EXTERNAL`,16.20,成功) | 优惠快照与实际支付金额相对应 |
| PointExchange/PointLedger | (`EXCHANGE-001`,会员2,扣10分)；(会员2,`REDEEM`,-10) | 兑换券与扣积分同时留痕 |
| Delivery | (订单1,示例收件人,虚构地址,骑手5,`DELIVERED`) | 已送达订单的地址和骑手快照 |
| StockMovement/StockReservation | (茶汤,`INBOUND`,+10000)；(订单1,茶汤,400,`CONSUMED`) | 入库记录和已转耗用的订单预留 |

## 5. 本周人工核对清单

1. 小组应确认20张表是否都能在第一周业务中找到对应对象或关键记录。
2. 未确认规则没有被写成不可变更的数据库事实：积分比例、叠加策略、赠送余额使用顺序、券恢复和批次效期仍可调整。
3. 每位成员能区分主码、候选码和外码，并能解释为何订单明细用(OrderID,LineNumber)作联合主码。
4. 执行顺序为`sql/00-create.sql`→`sql/01-schema.sql`→`sql/constraint.sql`→`sql/02-seed.sql`；示例只面向空的课程数据库。

## 6. 第3—4周实现补充

充值外部参考号仅对非NULL值建立唯一索引，允许多笔尚未获得外部单号的请求。可空字段上的唯一索引不应直接称为关系理论中的候选码。MemberCoupon的(MemberCouponID,MemberID)是为联合外码设置的唯一超码，因MemberCouponID本身已唯一，不是最小候选码。

金额计算列由SQL Server推导精度：Payable为decimal(12,2)，LineAmount为decimal(21,2)；实际可空元数据以sys.columns为准。ProductID的正整数为编号约定，当前PK只强制非空与唯一，未额外设置正数CHECK。

基础样例为6单7杯、实收104.20元。会员甲余额88、积分45；会员乙余额0、积分24。积分按优惠后商品金额取整，不含配送费；成功兑换扣10分。18条预留记录覆盖6单的全部配方物料。固定样例时间以支持两个空库的完整数据哈希比较。

## 7. 第四周视图与授权实现

20张业务表保持不变。新增的订单详情、本人订单、本人钱包、本人配送与原有6个视图合计10个视图，不是新增业务表。角色共7类：顾客、收银、制作、店长、骑手、库存管理员、DBA。demo_customer_<MemberID>和demo_rider_<RiderID>通过USER_NAME()过滤只读视图，基表不直接授权；课程账号与实体ID的命名映射由管理连接维护。

SalesOrder到Member使用LEFT JOIN保留MemberID为空的线下非会员订单；OrderItem到Product使用INNER JOIN，因为非空外码保证每条明细引用存在的商品。商品统计的GrossSales表示明细商品原额，不是扣优惠及配送后的实收。
