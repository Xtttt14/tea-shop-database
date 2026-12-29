# 实体清单与完整属性（20表）

PK为选定主键；下列候选键均按完整字段组理解，主键也属于候选键。可空过滤唯一不是全关系候选键；超码不是最小候选键。所有编号int主键只保证非空唯一，不普遍保证正数。计算列的空值元数据与一般NOT NULL声明分开记录。

| 表 | 业务含义 | 标识/边界 |
| --- | --- | --- |
| Product | 商品规格SKU | 独立实体；名称/规格组合未声明唯一 |
| Ingredient | 原料及包装物 | 独立实体；单位没有枚举域 |
| Recipe | 每杯标准配方 | 识别依赖的M:N关联实体；Quantity不得省略 |
| Stock | 物料汇总库存 | 共享父主键依赖实体；Available为视图表达式 |
| Employee | 员工识别与主要岗位 | 独立实体；Job不是多岗位关联 |
| Member | 会员及资产汇总 | 独立实体；匿名柜台顾客不建独立表 |
| Coupon | 优惠券规则 | 独立规则实体；不是发给某人的券 |
| Promotion | 商品或充值活动 | 独立规则实体；商品关联按类型有条件 |
| MemberCoupon | 持有人的会员券实例 | 关联实体；独立主键，保留Status |
| RechargeRecord | 充值请求与结果 | 事件实体；与销售订单分开 |
| SalesOrder | 整笔销售订单 | 交易聚合；积分意愿属性缺失 |
| OrderItem | 成交行与制作要求 | 弱实体；局部标识LineNumber；一行可多杯 |
| OrderPromotionUsage | 本单销售优惠使用快照 | 共享订单主键依赖实体；两种来源互斥 |
| Payment | 支付或退款尝试 | 事件实体；自关联OriginalPaymentID |
| WalletLedger | 钱包资金变动 | 事件实体；FundingType区分本金/赠送 |
| PointExchange | 积分兑换发券事件 | 事件实体；重复存会员和券规则存在一致性债务 |
| PointLedger | 积分获得/扣除/冲正/调整 | 事件实体；没有时间与原因字段 |
| Delivery | 本单配送任务及地址快照 | 共享订单主键依赖实体；骑手可未指派 |
| StockMovement | 物料一次实际增减 | 事件实体；保留物料、员工、可选订单联合上下文 |
| StockReservation | 订单按物料的预留 | M:N关联实体；代理PK及复合候选键，保留数量/状态/时间 |

## Product：商品规格SKU

依据：[Product建表](../../../sql/01-schema.sql#L14)。主键 `(ProductID)`。
其他最小候选键：`(ProductCode)`。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| ProductID | int | NOT NULL | PK  | — |
| ProductCode | varchar(20) | NOT NULL | 单列UK | — |
| ProductName | nvarchar(60) | NOT NULL | — | — |
| CupSize | nvarchar(10) | NOT NULL | — | — |
| Price | decimal(10,2) | NOT NULL | — | — |
| IsActive | bit | NOT NULL | — | `1` |

### 表内业务约束原式

```sql
ALTER TABLE dbo.Product ADD CONSTRAINT CK_Product_Price CHECK(Price > 0);
```

联系索引：R01, R04, R13；外键详细字段和参与条件见[联系表](relationships.md)。

## Ingredient：原料及包装物

依据：[Ingredient建表](../../../sql/01-schema.sql#L19)。主键 `(IngredientID)`。
其他最小候选键：`(IngredientName)`。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| IngredientID | int | NOT NULL | PK  | — |
| IngredientName | nvarchar(60) | NOT NULL | 单列UK | — |
| Unit | nvarchar(10) | NOT NULL | — | — |

### 表内业务约束原式

无额外命名CHECK；类型/非空/键约束见属性和建表。

联系索引：R02, R03, R30, R34；外键详细字段和参与条件见[联系表](relationships.md)。

## Recipe：每杯标准配方

依据：[Recipe建表](../../../sql/01-schema.sql#L23)。主键 `(ProductID,IngredientID)`。
其他最小候选键：无其他声明。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| ProductID | int | NOT NULL | PK FK  | — |
| IngredientID | int | NOT NULL | PK FK  | — |
| Quantity | decimal(12,3) | NOT NULL | — | — |

### 表内业务约束原式

```sql
ALTER TABLE dbo.Recipe ADD CONSTRAINT CK_Recipe_Quantity CHECK(Quantity > 0);
```

联系索引：R01, R02；外键详细字段和参与条件见[联系表](relationships.md)。

## Stock：物料汇总库存

依据：[Stock建表](../../../sql/01-schema.sql#L28)。主键 `(IngredientID)`。
其他最小候选键：无其他声明。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| IngredientID | int | NOT NULL | PK FK  | — |
| OnHand | decimal(12,3) | NOT NULL | — | — |
| Reserved | decimal(12,3) | NOT NULL | — | `0` |

### 表内业务约束原式

```sql
ALTER TABLE dbo.Stock ADD CONSTRAINT CK_Stock_Balance CHECK(OnHand >= 0 AND Reserved >= 0 AND Reserved <= OnHand);
```

联系索引：R03；外键详细字段和参与条件见[联系表](relationships.md)。

## Employee：员工识别与主要岗位

依据：[Employee建表](../../../sql/01-schema.sql#L32)。主键 `(EmployeeID)`。
其他最小候选键：`(EmployeeCode)`。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| EmployeeID | int | NOT NULL | PK  | — |
| EmployeeCode | varchar(20) | NOT NULL | 单列UK | — |
| EmployeeName | nvarchar(40) | NOT NULL | — | — |
| Job | varchar(20) | NOT NULL | — | — |
| IsActive | bit | NOT NULL | — | `1` |

### 表内业务约束原式

```sql
ALTER TABLE dbo.Employee ADD CONSTRAINT CK_Employee_Job CHECK(Job IN ('MANAGER','CASHIER','MAKER','STOCK','RIDER'));
```

联系索引：R10, R29, R32；外键详细字段和参与条件见[联系表](relationships.md)。

## Member：会员及资产汇总

依据：[Member建表](../../../sql/01-schema.sql#L36)。主键 `(MemberID)`。
其他最小候选键：`(MemberCode)`；`(Phone)`。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| MemberID | int | NOT NULL | PK  | — |
| MemberCode | varchar(20) | NOT NULL | 单列UK | — |
| DisplayName | nvarchar(40) | NOT NULL | — | — |
| Phone | varchar(20) | NOT NULL | 单列UK | — |
| Balance | decimal(10,2) | NOT NULL | — | `0` |
| Points | int | NOT NULL | — | `0` |

### 表内业务约束原式

```sql
ALTER TABLE dbo.Member ADD CONSTRAINT CK_Member_Assets CHECK(Balance >= 0 AND Points >= 0);
```

联系索引：R05, R07, R09, R19, R22, R25；外键详细字段和参与条件见[联系表](relationships.md)。

## Coupon：优惠券规则

依据：[Coupon建表](../../../sql/01-schema.sql#L41)。主键 `(CouponID)`。
其他最小候选键：无其他声明。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| CouponID | int | NOT NULL | PK  | — |
| CouponName | nvarchar(60) | NOT NULL | — | — |
| MinimumAmount | decimal(10,2) | NOT NULL | — | — |
| DiscountAmount | decimal(10,2) | NOT NULL | — | — |
| StartsAt | datetime2(0) | NOT NULL | — | — |
| ExpiresAt | datetime2(0) | NOT NULL | — | — |

### 表内业务约束原式

```sql
ALTER TABLE dbo.Coupon ADD CONSTRAINT CK_Coupon_Rule CHECK(MinimumAmount >= DiscountAmount AND DiscountAmount > 0 AND StartsAt < ExpiresAt);
```

联系索引：R06, R23；外键详细字段和参与条件见[联系表](relationships.md)。

## Promotion：商品或充值活动

依据：[Promotion建表](../../../sql/01-schema.sql#L46)。主键 `(PromotionID)`。
其他最小候选键：`(PromotionCode)`。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| PromotionID | int | NOT NULL | PK  | — |
| PromotionCode | varchar(20) | NOT NULL | 单列UK | — |
| PromotionName | nvarchar(60) | NOT NULL | — | — |
| PromotionType | varchar(20) | NOT NULL | — | — |
| ProductID | int | NULL | FK  | — |
| DiscountRate | decimal(5,4) | NULL | — | — |
| StartsAt | datetime2(0) | NOT NULL | — | — |
| ExpiresAt | datetime2(0) | NOT NULL | — | — |
| IsActive | bit | NOT NULL | — | `1` |

### 表内业务约束原式

```sql
ALTER TABLE dbo.Promotion ADD CONSTRAINT CK_Promotion_Rule CHECK(PromotionType IN ('DISCOUNT','BUY_ONE_GET_ONE','RECHARGE_BONUS') AND StartsAt < ExpiresAt AND
 (PromotionType='DISCOUNT' AND ProductID IS NOT NULL AND DiscountRate IS NOT NULL AND DiscountRate > 0 AND DiscountRate < 1 OR
  PromotionType='BUY_ONE_GET_ONE' AND ProductID IS NOT NULL AND DiscountRate IS NULL OR
  PromotionType='RECHARGE_BONUS' AND ProductID IS NULL AND DiscountRate IS NULL));
```

联系索引：R04, R08, R15；外键详细字段和参与条件见[联系表](relationships.md)。

## MemberCoupon：持有人的会员券实例

依据：[MemberCoupon建表](../../../sql/01-schema.sql#L52)。主键 `(MemberCouponID)`。
其他最小候选键：`(MemberID,CouponID)`。
`(MemberCouponID,MemberID)` 是支持复合外键的唯一超码，非最小候选键。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| MemberCouponID | int | NOT NULL | PK  | — |
| MemberID | int | NOT NULL | FK  | — |
| CouponID | int | NOT NULL | FK  | — |
| Status | varchar(12) | NOT NULL | — | `'AVAILABLE'` |

### 表内业务约束原式

```sql
ALTER TABLE dbo.MemberCoupon ADD CONSTRAINT CK_MemberCoupon_Status CHECK(Status IN ('AVAILABLE','RESERVED','USED','EXPIRED'));
```

联系索引：R05, R06, R11, R16, R24；外键详细字段和参与条件见[联系表](relationships.md)。

## RechargeRecord：充值请求与结果

依据：[RechargeRecord建表](../../../sql/01-schema.sql#L57)。主键 `(RechargeID)`。
其他最小候选键：`(RechargeNo)`。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| RechargeID | int | NOT NULL | PK  | — |
| RechargeNo | varchar(30) | NOT NULL | 单列UK | — |
| MemberID | int | NOT NULL | FK  | — |
| PromotionID | int | NULL | FK  | — |
| PrincipalAmount | decimal(10,2) | NOT NULL | — | — |
| BonusAmount | decimal(10,2) | NOT NULL | — | `0` |
| Status | varchar(12) | NOT NULL | — | `'PENDING'` |
| ExternalReferenceNo | varchar(60) | NULL | — | — |
| RequestedAt | datetime2(0) | NOT NULL | — | `SYSDATETIME()` |
| ConfirmedAt | datetime2(0) | NULL | — | — |

### 表内业务约束原式

```sql
ALTER TABLE dbo.RechargeRecord ADD CONSTRAINT CK_Recharge_Values CHECK(PrincipalAmount > 0 AND BonusAmount >= 0 AND
 Status IN ('PENDING','SUCCESS','FAILED','VERIFYING') AND
 (Status <> 'SUCCESS' OR ConfirmedAt IS NOT NULL) AND (ConfirmedAt IS NULL OR ConfirmedAt >= RequestedAt));
```

过滤唯一索引（只保证过滤子集）：
```sql
CREATE UNIQUE INDEX UX_Recharge_ExternalReference ON dbo.RechargeRecord(ExternalReferenceNo) WHERE ExternalReferenceNo IS NOT NULL;
```

联系索引：R07, R08, R21；外键详细字段和参与条件见[联系表](relationships.md)。

## SalesOrder：整笔销售订单

依据：[SalesOrder建表](../../../sql/01-schema.sql#L65)。主键 `(OrderID)`。
其他最小候选键：`(OrderNo)`。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| OrderID | int | NOT NULL | PK  | — |
| OrderNo | varchar(30) | NOT NULL | 单列UK | — |
| MemberID | int | NULL | FK  | — |
| EmployeeID | int | NULL | FK  | — |
| Channel | varchar(10) | NOT NULL | — | — |
| Fulfillment | varchar(10) | NOT NULL | — | — |
| Status | varchar(16) | NOT NULL | — | — |
| CreatedAt | datetime2(0) | NOT NULL | — | `SYSDATETIME()` |
| CompletedAt | datetime2(0) | NULL | — | — |
| GoodsAmount | decimal(10,2) | NOT NULL | — | — |
| DiscountAmount | decimal(10,2) | NOT NULL | — | `0` |
| DeliveryFee | decimal(10,2) | NOT NULL | — | `0` |
| Payable | decimal(12,2) | 计算列，未声明NOT NULL | — | — |
| MemberCouponID | int | NULL | FK  | — |

计算：`Payable = GoodsAmount - DiscountAmount + DeliveryFee`，PERSISTED；SQL Server历史元数据精度decimal(12,2)。

### 表内业务约束原式

```sql
ALTER TABLE dbo.SalesOrder ADD CONSTRAINT CK_Order_Channel CHECK(Channel IN ('ONLINE','COUNTER')),
 CONSTRAINT CK_Order_Fulfillment CHECK(Fulfillment IN ('PICKUP','DELIVERY')),
 CONSTRAINT CK_Order_Status CHECK(Status IN ('PENDING','PAID','MAKING','READY','DELIVERING','COMPLETED','CANCELLED','REFUNDED')),
 CONSTRAINT CK_Order_Amount CHECK(GoodsAmount > 0 AND DiscountAmount >= 0 AND DiscountAmount <= GoodsAmount AND DeliveryFee >= 0),
 CONSTRAINT CK_Order_Member CHECK((Channel <> 'ONLINE' OR MemberID IS NOT NULL) AND (MemberCouponID IS NULL OR MemberID IS NOT NULL)),
 CONSTRAINT CK_Order_PickupFee CHECK(Fulfillment <> 'PICKUP' OR DeliveryFee = 0),
 CONSTRAINT CK_Order_Completion CHECK((Status <> 'COMPLETED' OR CompletedAt IS NOT NULL) AND (CompletedAt IS NULL OR CompletedAt >= CreatedAt));
```

过滤唯一索引（只保证过滤子集）：
```sql
CREATE UNIQUE INDEX UX_Order_ActiveCoupon ON dbo.SalesOrder(MemberCouponID)
 WHERE MemberCouponID IS NOT NULL AND Status <> 'CANCELLED' AND Status <> 'REFUNDED';
```

联系索引：R09, R10, R11, R12, R14, R17, R20, R26, R28, R31, R33；外键详细字段和参与条件见[联系表](relationships.md)。

## OrderItem：成交行与制作要求

依据：[OrderItem建表](../../../sql/01-schema.sql#L79)。主键 `(OrderID,LineNumber)`。
其他最小候选键：无其他声明。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| OrderID | int | NOT NULL | PK FK  | — |
| LineNumber | int | NOT NULL | PK  | — |
| ProductID | int | NOT NULL | FK  | — |
| ProductName | nvarchar(60) | NOT NULL | — | — |
| CupSize | nvarchar(10) | NOT NULL | — | — |
| Quantity | int | NOT NULL | — | — |
| UnitPrice | decimal(10,2) | NOT NULL | — | — |
| IsGift | bit | NOT NULL | — | `0` |
| Sugar | nvarchar(10) | NOT NULL | — | — |
| Temperature | nvarchar(10) | NOT NULL | — | — |
| LineAmount | decimal(21,2) | 计算列，未声明NOT NULL | — | — |

计算：`LineAmount = Quantity * UnitPrice`，PERSISTED；SQL Server历史元数据精度decimal(21,2)。

### 表内业务约束原式

```sql
ALTER TABLE dbo.OrderItem ADD CONSTRAINT CK_Item_Values CHECK(LineNumber > 0 AND Quantity > 0 AND UnitPrice >= 0 AND
 ((IsGift=0 AND UnitPrice > 0) OR (IsGift=1 AND UnitPrice = 0))),
 CONSTRAINT CK_Item_Options CHECK(Sugar IN (N'无糖',N'三分糖',N'半糖',N'全糖') AND Temperature IN (N'热',N'常温',N'少冰',N'正常冰'));
```

联系索引：R12, R13；外键详细字段和参与条件见[联系表](relationships.md)。

## OrderPromotionUsage：本单销售优惠使用快照

依据：[OrderPromotionUsage建表](../../../sql/01-schema.sql#L86)。主键 `(OrderID)`。
其他最小候选键：无其他声明。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| OrderID | int | NOT NULL | PK FK  | — |
| PromotionID | int | NULL | FK  | — |
| MemberCouponID | int | NULL | FK  | — |
| SourceType | varchar(12) | NOT NULL | — | — |
| PromotionNameSnapshot | nvarchar(60) | NOT NULL | — | — |
| DiscountAmount | decimal(10,2) | NOT NULL | — | — |
| AppliedAt | datetime2(0) | NOT NULL | — | `SYSDATETIME()` |

### 表内业务约束原式

```sql
ALTER TABLE dbo.OrderPromotionUsage ADD CONSTRAINT CK_OrderPromotion_Values CHECK(SourceType IN ('PROMOTION','COUPON') AND DiscountAmount >= 0 AND
 (SourceType='PROMOTION' AND PromotionID IS NOT NULL AND MemberCouponID IS NULL OR
  SourceType='COUPON' AND PromotionID IS NULL AND MemberCouponID IS NOT NULL));
```

联系索引：R14, R15, R16；外键详细字段和参与条件见[联系表](relationships.md)。

## Payment：支付或退款尝试

依据：[Payment建表](../../../sql/01-schema.sql#L92)。主键 `(PaymentID)`。
其他最小候选键：`(ReferenceNo)`。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| PaymentID | int | NOT NULL | PK  | — |
| OrderID | int | NOT NULL | FK  | — |
| Kind | varchar(10) | NOT NULL | — | — |
| Channel | varchar(10) | NOT NULL | — | — |
| Amount | decimal(10,2) | NOT NULL | — | — |
| Status | varchar(10) | NOT NULL | — | — |
| ReferenceNo | varchar(60) | NOT NULL | 单列UK | — |
| OriginalPaymentID | int | NULL | FK  | — |
| CreatedAt | datetime2(0) | NOT NULL | — | `SYSDATETIME()` |

### 表内业务约束原式

```sql
ALTER TABLE dbo.Payment ADD CONSTRAINT CK_Payment_Values CHECK(Amount >= 0 AND Kind IN ('PAY','REFUND') AND Channel IN ('CASH','EXTERNAL','BALANCE') AND Status IN ('PENDING','SUCCESS','FAILED','VERIFYING')),
 CONSTRAINT CK_Payment_Original CHECK((Kind = 'PAY' AND OriginalPaymentID IS NULL) OR (Kind = 'REFUND' AND OriginalPaymentID IS NOT NULL AND OriginalPaymentID <> PaymentID));
```

过滤唯一索引（只保证过滤子集）：
```sql
CREATE UNIQUE INDEX UX_Payment_OneSuccess ON dbo.Payment(OrderID, Kind) WHERE Status = 'SUCCESS';
```

联系索引：R17, R18；外键详细字段和参与条件见[联系表](relationships.md)。

## WalletLedger：钱包资金变动

依据：[WalletLedger建表](../../../sql/01-schema.sql#L100)。主键 `(WalletID)`。
其他最小候选键：`(ReferenceNo)`。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| WalletID | int | NOT NULL | PK  | — |
| MemberID | int | NOT NULL | FK  | — |
| Kind | varchar(10) | NOT NULL | — | — |
| Delta | decimal(10,2) | NOT NULL | — | — |
| OrderID | int | NULL | FK  | — |
| RechargeID | int | NULL | FK  | — |
| FundingType | varchar(12) | NOT NULL | — | `'PRINCIPAL'` |
| ReferenceNo | varchar(60) | NOT NULL | 单列UK | — |
| CreatedAt | datetime2(0) | NOT NULL | — | `SYSDATETIME()` |

### 表内业务约束原式

```sql
ALTER TABLE dbo.WalletLedger ADD CONSTRAINT CK_Wallet_Sign CHECK(FundingType IN ('PRINCIPAL','BONUS') AND
 ((Kind = 'RECHARGE' AND Delta > 0 AND OrderID IS NULL AND RechargeID IS NOT NULL) OR
  (Kind = 'BONUS' AND Delta > 0 AND OrderID IS NULL AND RechargeID IS NOT NULL) OR
  (Kind = 'SPEND' AND Delta < 0 AND OrderID IS NOT NULL AND RechargeID IS NULL) OR
  (Kind = 'REFUND' AND Delta > 0 AND OrderID IS NOT NULL AND RechargeID IS NULL) OR
  (Kind = 'ADJUST' AND Delta <> 0)));
```

联系索引：R19, R20, R21；外键详细字段和参与条件见[联系表](relationships.md)。

## PointExchange：积分兑换发券事件

依据：[PointExchange建表](../../../sql/01-schema.sql#L107)。主键 `(ExchangeID)`。
其他最小候选键：`(ExchangeNo)`。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| ExchangeID | int | NOT NULL | PK  | — |
| ExchangeNo | varchar(30) | NOT NULL | 单列UK | — |
| MemberID | int | NOT NULL | FK  | — |
| CouponID | int | NOT NULL | FK  | — |
| MemberCouponID | int | NOT NULL | FK  | — |
| PointsCost | int | NOT NULL | — | — |
| Status | varchar(12) | NOT NULL | — | `'SUCCESS'` |
| ExchangedAt | datetime2(0) | NOT NULL | — | `SYSDATETIME()` |

### 表内业务约束原式

```sql
ALTER TABLE dbo.PointExchange ADD CONSTRAINT CK_PointExchange_Values CHECK(PointsCost > 0 AND Status IN ('SUCCESS','CANCELLED'));
```

联系索引：R22, R23, R24, R27；外键详细字段和参与条件见[联系表](relationships.md)。

## PointLedger：积分获得/扣除/冲正/调整

依据：[PointLedger建表](../../../sql/01-schema.sql#L113)。主键 `(PointID)`。
其他最小候选键：无其他声明。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| PointID | int | NOT NULL | PK  | — |
| MemberID | int | NOT NULL | FK  | — |
| OrderID | int | NULL | FK  | — |
| ExchangeID | int | NULL | FK  | — |
| Kind | varchar(12) | NOT NULL | — | — |
| Delta | int | NOT NULL | — | — |

### 表内业务约束原式

```sql
ALTER TABLE dbo.PointLedger ADD CONSTRAINT CK_Point_Sign CHECK((Kind = 'EARN' AND Delta > 0 AND OrderID IS NOT NULL AND ExchangeID IS NULL) OR
 (Kind = 'REVERSE' AND Delta < 0 AND OrderID IS NOT NULL AND ExchangeID IS NULL) OR
 (Kind = 'REDEEM' AND Delta < 0 AND OrderID IS NULL AND ExchangeID IS NOT NULL) OR
 (Kind = 'ADJUST' AND Delta <> 0));
```

过滤唯一索引（只保证过滤子集）：
```sql
CREATE UNIQUE INDEX UX_PointLedger_OrderKind ON dbo.PointLedger(OrderID, Kind) WHERE OrderID IS NOT NULL;
CREATE UNIQUE INDEX UX_PointLedger_ExchangeKind ON dbo.PointLedger(ExchangeID, Kind) WHERE ExchangeID IS NOT NULL;
```

联系索引：R25, R26, R27；外键详细字段和参与条件见[联系表](relationships.md)。

## Delivery：本单配送任务及地址快照

依据：[Delivery建表](../../../sql/01-schema.sql#L121)。主键 `(OrderID)`。
其他最小候选键：无其他声明。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| OrderID | int | NOT NULL | PK FK  | — |
| Recipient | nvarchar(40) | NOT NULL | — | — |
| Phone | varchar(20) | NOT NULL | — | — |
| Address | nvarchar(200) | NOT NULL | — | — |
| RiderID | int | NULL | FK  | — |
| Status | varchar(12) | NOT NULL | — | — |
| PickedAt | datetime2(0) | NULL | — | — |
| DeliveredAt | datetime2(0) | NULL | — | — |
| ExceptionNote | nvarchar(200) | NULL | — | — |

### 表内业务约束原式

```sql
ALTER TABLE dbo.Delivery ADD CONSTRAINT CK_Delivery_Status CHECK(Status IN ('WAITING','ASSIGNED','IN_TRANSIT','DELIVERED','FAILED')),
 CONSTRAINT CK_Delivery_Time CHECK((Status <> 'DELIVERED' OR (PickedAt IS NOT NULL AND DeliveredAt IS NOT NULL)) AND (DeliveredAt IS NULL OR (PickedAt IS NOT NULL AND DeliveredAt >= PickedAt))),
 CONSTRAINT CK_Delivery_Rider CHECK(Status NOT IN ('ASSIGNED','IN_TRANSIT','DELIVERED') OR RiderID IS NOT NULL);
```

联系索引：R28, R29；外键详细字段和参与条件见[联系表](relationships.md)。

## StockMovement：物料一次实际增减

依据：[StockMovement建表](../../../sql/01-schema.sql#L127)。主键 `(MovementID)`。
其他最小候选键：无其他声明。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| MovementID | int | NOT NULL | PK  | — |
| IngredientID | int | NOT NULL | FK  | — |
| Kind | varchar(12) | NOT NULL | — | — |
| Delta | decimal(12,3) | NOT NULL | — | — |
| OrderID | int | NULL | FK  | — |
| EmployeeID | int | NOT NULL | FK  | — |
| Note | nvarchar(200) | NOT NULL | — | — |
| CreatedAt | datetime2(0) | NOT NULL | — | `SYSDATETIME()` |

### 表内业务约束原式

```sql
ALTER TABLE dbo.StockMovement ADD CONSTRAINT CK_Movement_Sign CHECK((Kind IN ('INBOUND','RETURN') AND Delta > 0) OR (Kind IN ('SALE','LOSS') AND Delta < 0) OR (Kind = 'ADJUST' AND Delta <> 0));
```

联系索引：R30, R31, R32；外键详细字段和参与条件见[联系表](relationships.md)。

## StockReservation：订单按物料的预留

依据：[StockReservation建表](../../../sql/01-schema.sql#L134)。主键 `(ReservationID)`。
其他最小候选键：`(OrderID,IngredientID)`。

| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |
| --- | --- | --- | --- | --- |
| ReservationID | int | NOT NULL | PK  | — |
| OrderID | int | NOT NULL | FK  | — |
| IngredientID | int | NOT NULL | FK  | — |
| ReservedQuantity | decimal(12,3) | NOT NULL | — | — |
| Status | varchar(12) | NOT NULL | — | `'RESERVED'` |
| ReservedAt | datetime2(0) | NOT NULL | — | `SYSDATETIME()` |
| ReleasedAt | datetime2(0) | NULL | — | — |

### 表内业务约束原式

```sql
ALTER TABLE dbo.StockReservation ADD CONSTRAINT CK_Reservation_Values CHECK(ReservedQuantity > 0 AND Status IN ('RESERVED','CONSUMED','RELEASED') AND
 ((Status='RESERVED' AND ReleasedAt IS NULL) OR (Status IN ('CONSUMED','RELEASED') AND ReleasedAt IS NOT NULL AND ReleasedAt >= ReservedAt)));
```

联系索引：R33, R34；外键详细字段和参与条件见[联系表](relationships.md)。
