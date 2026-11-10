# ER 模型、参与约束与业务规则

第五周基准以重做后的[图册](design/diagrams.md)、[实体清单](design/entities.md)、[联系清单](design/relationships.md)为准，本页提供第六周目标图及历史对照，详见[原问题清单](design/issues.md)。每版均为20个活跃实体，归档和evidence元数据不作为业务实体。联合候选码须整体理解。Mermaid乌鸦脚不能表达精确有限上限，积分联系另标max3/max2，与第五周R26/R27一致。

## 可查看和编辑的图

| 版本 | 静态总图 | 可编辑文件 | 精确基数/外码对照 |
| --- | --- | --- | --- |
| v0.1（迁移前） | [SVG总图](diagrams/er-v01.svg) | [draw.io](diagrams/er-v01.drawio) / [Mermaid源文件](diagrams/er-v01.mmd) | [逐联系基数](diagrams/er-v01-relations.md) |
| v1.0（迁移后） | [SVG总图](diagrams/er-v1.svg) | [draw.io](diagrams/er-v1.drawio) / [Mermaid源文件](diagrams/er-v1.mmd) | [逐联系基数](diagrams/er-v1-relations.md) |

静态图用边编号对应联系表，避免长标签遮住字段；Mermaid版直接显示基数。draw.io 可导入本地文件调整连线路径。总图较大，查看时放大；下方嵌入完整Mermaid，支持它的Markdown查看器可直接渲染。

## 业务规则、基数与参与约束

1. Product与Ingredient通过Recipe构成M:N；每条配方必须关联一个商品及一个物料。父实体可暂时没有配方；“可售商品必须有完整配方”是业务校验，不是现有FK已强制的全参与。
2. Ingredient到Stock为1:0..1；Stock.IngredientID同时是PK/FK。业务要求销售时存在库存行，但数据库允许先建物料再建库存。
3. SalesOrder到OrderItem为1:0..N的DDL模型；业务要求有效订单至少一条明细，但普通FK不能阻止零明细订单。每条明细必须属于一个订单与一个商品。
4. 柜台订单可无会员；线上订单必须有会员（CHECK）。EmployeeID可空，订单无需强制收银员；Employee到Delivery的骑手关联可暂空，已指派/配送中/送达必须有骑手（CHECK）。
5. SalesOrder到Delivery和OrderPromotionUsage均为1:0..1；仅配送订单需要Delivery。当前没有跨表CHECK强制“履约方式与是否存在任务”双向一致，需事务入口校验。
6. Member到MemberCoupon与Coupon到MemberCoupon均为1:0..N，每个会员券实例必须有一个会员与一个规则。现有UNIQUE(MemberID,CouponID)限制同会员同规则一张券；这不是无限次领券模型。
7. SalesOrder使用MemberCoupon时通过联合外码(MemberCouponID,MemberID)核验归属；参与是可选。活动/券优惠二选一，由OrderPromotionUsage.CHECK保证两种来源的空值组合；优惠快照不随当前规则改动。
8. Payment原支付自关联可空：PAY必须为空，REFUND必须非空且不能指自身（CHECK）；每单最多一次成功支付/退款由过滤唯一索引保证，图中的1:N仍涵盖失败和待核对尝试。
9. StockReservation每个订单/物料仅一条（联合候选码），父订单可暂时没有预留；制作后CONSUMED，取消RELEASED。库存流水可不关联订单（入库/盘点），但物料与经办员工非空。
10. WalletLedger可关联订单或充值，PointLedger可关联订单或兑换，ADJUST允许更宽来源组合。结合Kind和过滤唯一索引，每订单最多3条积分流水、每兑换最多2条；不保证必有扣分或归属一致。跨表一致性缺口见I07。
11. v0.1的PointExchange直接关联会员、券规则和会员券，后三者可各自存在却互相矛盾。v1.0事件仅关联MemberCoupon，MemberID/CouponID通过其确定，PointLedger外码改指新事件。
12. 兑换与会员券是N:1的实际DDL模型，MemberCouponID在事件表不唯一。当前样例只有一次兑换不能证明1:1。已关联兑换的券归属/规则在v1.0不可改；发行身份与可变券状态分开理解。

图中的1或0..1表示每个子元组能关联多少个父元组；另一端0..N/0..1表示父元组能被多少子元组引用。可空联合外码按整体参与说明；约束可能再根据状态收紧空值，不在图中伪造全局NOT NULL。

## v0.1 问题清单与第六周处置

| 问题 | 处置 |
| --- | --- |
| 第五周已重做模型与清单 | 使用design目录为权威基准，本页迁移前图只作历史对照；I01—I12来源见design/issues.md，当前处置范围见stage2_report.md |
| PointExchange重复券归属/规则，单列FK允许矛盾 | 分解为事件+已有会员券；旧表归档，联接视图兼容读取 |
| 计算列、历史快照、跨表汇总被笼统视为同种冗余 | 分别说明时间语义、计算FD与事务维护成本 |
| WalletLedger/PointLedger等保留持有人冗余 | 明确为约束债务，后续统一事务入口校验；不冒称完全3NF |
| 订单至少一行、配送任务匹配等跨表参与约束未强制 | 区分DDL基数和业务规则，列入后续接口校验 |
| 原报告含旧编号链接 | 同步修正文档链接，并增加v1.0执行与结果入口 |

## 迁移前：v0.1

```mermaid
erDiagram
    Product {
        int ProductID PK
        varchar(20) ProductCode UK
        nvarchar(60) ProductName
        nvarchar(10) CupSize
        decimal(10_2) Price
        bit IsActive
    }
    Ingredient {
        int IngredientID PK
        nvarchar(60) IngredientName UK
        nvarchar(10) Unit
    }
    Recipe {
        int ProductID PK,FK
        int IngredientID PK,FK
        decimal(12_3) Quantity
    }
    Stock {
        int IngredientID PK,FK
        decimal(12_3) OnHand
        decimal(12_3) Reserved
    }
    Employee {
        int EmployeeID PK
        varchar(20) EmployeeCode UK
        nvarchar(40) EmployeeName
        varchar(20) Job
        bit IsActive
    }
    Member {
        int MemberID PK
        varchar(20) MemberCode UK
        nvarchar(40) DisplayName
        varchar(20) Phone UK
        decimal(10_2) Balance
        int Points
    }
    Coupon {
        int CouponID PK
        nvarchar(60) CouponName
        decimal(10_2) MinimumAmount
        decimal(10_2) DiscountAmount
        datetime2(0) StartsAt
        datetime2(0) ExpiresAt
    }
    Promotion {
        int PromotionID PK
        varchar(20) PromotionCode UK
        nvarchar(60) PromotionName
        varchar(20) PromotionType
        int ProductID FK
        decimal(5_4) DiscountRate
        datetime2(0) StartsAt
        datetime2(0) ExpiresAt
        bit IsActive
    }
    MemberCoupon {
        int MemberCouponID PK
        int MemberID FK
        int CouponID FK
        varchar(12) Status
    }
    RechargeRecord {
        int RechargeID PK
        varchar(30) RechargeNo UK
        int MemberID FK
        int PromotionID FK
        decimal(10_2) PrincipalAmount
        decimal(10_2) BonusAmount
        varchar(12) Status
        varchar(60) ExternalReferenceNo
        datetime2(0) RequestedAt
        datetime2(0) ConfirmedAt
    }
    SalesOrder {
        int OrderID PK
        varchar(30) OrderNo UK
        int MemberID FK
        int EmployeeID FK
        varchar(10) Channel
        varchar(10) Fulfillment
        varchar(16) Status
        datetime2(0) CreatedAt
        datetime2(0) CompletedAt
        decimal(10_2) GoodsAmount
        decimal(10_2) DiscountAmount
        decimal(10_2) DeliveryFee
        decimal(12_2) Payable
        int MemberCouponID FK
    }
    OrderItem {
        int OrderID PK,FK
        int LineNumber PK
        int ProductID FK
        nvarchar(60) ProductName
        nvarchar(10) CupSize
        int Quantity
        decimal(10_2) UnitPrice
        bit IsGift
        nvarchar(10) Sugar
        nvarchar(10) Temperature
        decimal(21_2) LineAmount
    }
    OrderPromotionUsage {
        int OrderID PK,FK
        int PromotionID FK
        int MemberCouponID FK
        varchar(12) SourceType
        nvarchar(60) PromotionNameSnapshot
        decimal(10_2) DiscountAmount
        datetime2(0) AppliedAt
    }
    Payment {
        int PaymentID PK
        int OrderID FK
        varchar(10) Kind
        varchar(10) Channel
        decimal(10_2) Amount
        varchar(10) Status
        varchar(60) ReferenceNo UK
        int OriginalPaymentID FK
        datetime2(0) CreatedAt
    }
    WalletLedger {
        int WalletID PK
        int MemberID FK
        varchar(10) Kind
        decimal(10_2) Delta
        int OrderID FK
        int RechargeID FK
        varchar(12) FundingType
        varchar(60) ReferenceNo UK
        datetime2(0) CreatedAt
    }
    PointExchange {
        int ExchangeID PK
        varchar(30) ExchangeNo UK
        int MemberID FK
        int CouponID FK
        int MemberCouponID FK
        int PointsCost
        varchar(12) Status
        datetime2(0) ExchangedAt
    }
    PointLedger {
        int PointID PK
        int MemberID FK
        int OrderID FK
        int ExchangeID FK
        varchar(12) Kind
        int Delta
    }
    Delivery {
        int OrderID PK,FK
        nvarchar(40) Recipient
        varchar(20) Phone
        nvarchar(200) Address
        int RiderID FK
        varchar(12) Status
        datetime2(0) PickedAt
        datetime2(0) DeliveredAt
        nvarchar(200) ExceptionNote
    }
    StockMovement {
        int MovementID PK
        int IngredientID FK
        varchar(12) Kind
        decimal(12_3) Delta
        int OrderID FK
        int EmployeeID FK
        nvarchar(200) Note
        datetime2(0) CreatedAt
    }
    StockReservation {
        int ReservationID PK
        int OrderID FK
        int IngredientID FK
        decimal(12_3) ReservedQuantity
        varchar(12) Status
        datetime2(0) ReservedAt
        datetime2(0) ReleasedAt
    }
    Product ||--o{ Recipe : "ProductID"
    Ingredient ||--o{ Recipe : "IngredientID"
    Ingredient ||--o| Stock : "IngredientID"
    Product |o--o{ Promotion : "ProductID"
    Member ||--o{ MemberCoupon : "MemberID"
    Coupon ||--o{ MemberCoupon : "CouponID"
    Member ||--o{ RechargeRecord : "MemberID"
    Promotion |o--o{ RechargeRecord : "PromotionID"
    Member |o--o{ SalesOrder : "MemberID"
    Employee |o--o{ SalesOrder : "EmployeeID"
    MemberCoupon |o--o{ SalesOrder : "MemberCouponID,MemberID"
    SalesOrder ||--o{ OrderItem : "OrderID"
    Product ||--o{ OrderItem : "ProductID"
    SalesOrder ||--o| OrderPromotionUsage : "OrderID"
    Promotion |o--o{ OrderPromotionUsage : "PromotionID"
    MemberCoupon |o--o{ OrderPromotionUsage : "MemberCouponID"
    SalesOrder ||--o{ Payment : "OrderID"
    Payment |o--o{ Payment : "OriginalPaymentID"
    Member ||--o{ WalletLedger : "MemberID"
    SalesOrder |o--o{ WalletLedger : "OrderID"
    RechargeRecord |o--o{ WalletLedger : "RechargeID"
    Member ||--o{ PointExchange : "MemberID"
    Coupon ||--o{ PointExchange : "CouponID"
    MemberCoupon ||--o{ PointExchange : "MemberCouponID"
    Member ||--o{ PointLedger : "MemberID"
    SalesOrder |o--o{ PointLedger : "OrderID max3"
    PointExchange |o--o{ PointLedger : "ExchangeID max2"
    SalesOrder ||--o| Delivery : "OrderID"
    Employee |o--o{ Delivery : "RiderID"
    Ingredient ||--o{ StockMovement : "IngredientID"
    SalesOrder |o--o{ StockMovement : "OrderID"
    Employee ||--o{ StockMovement : "EmployeeID"
    SalesOrder ||--o{ StockReservation : "OrderID"
    Ingredient ||--o{ StockReservation : "IngredientID"
```

## 迁移后：v1.0

```mermaid
erDiagram
    Product {
        int ProductID PK
        varchar(20) ProductCode UK
        nvarchar(60) ProductName
        nvarchar(10) CupSize
        decimal(10_2) Price
        bit IsActive
    }
    Ingredient {
        int IngredientID PK
        nvarchar(60) IngredientName UK
        nvarchar(10) Unit
    }
    Recipe {
        int ProductID PK,FK
        int IngredientID PK,FK
        decimal(12_3) Quantity
    }
    Stock {
        int IngredientID PK,FK
        decimal(12_3) OnHand
        decimal(12_3) Reserved
    }
    Employee {
        int EmployeeID PK
        varchar(20) EmployeeCode UK
        nvarchar(40) EmployeeName
        varchar(20) Job
        bit IsActive
    }
    Member {
        int MemberID PK
        varchar(20) MemberCode UK
        nvarchar(40) DisplayName
        varchar(20) Phone UK
        decimal(10_2) Balance
        int Points
    }
    Coupon {
        int CouponID PK
        nvarchar(60) CouponName
        decimal(10_2) MinimumAmount
        decimal(10_2) DiscountAmount
        datetime2(0) StartsAt
        datetime2(0) ExpiresAt
    }
    Promotion {
        int PromotionID PK
        varchar(20) PromotionCode UK
        nvarchar(60) PromotionName
        varchar(20) PromotionType
        int ProductID FK
        decimal(5_4) DiscountRate
        datetime2(0) StartsAt
        datetime2(0) ExpiresAt
        bit IsActive
    }
    MemberCoupon {
        int MemberCouponID PK
        int MemberID FK
        int CouponID FK
        varchar(12) Status
    }
    RechargeRecord {
        int RechargeID PK
        varchar(30) RechargeNo UK
        int MemberID FK
        int PromotionID FK
        decimal(10_2) PrincipalAmount
        decimal(10_2) BonusAmount
        varchar(12) Status
        varchar(60) ExternalReferenceNo
        datetime2(0) RequestedAt
        datetime2(0) ConfirmedAt
    }
    SalesOrder {
        int OrderID PK
        varchar(30) OrderNo UK
        int MemberID FK
        int EmployeeID FK
        varchar(10) Channel
        varchar(10) Fulfillment
        varchar(16) Status
        datetime2(0) CreatedAt
        datetime2(0) CompletedAt
        decimal(10_2) GoodsAmount
        decimal(10_2) DiscountAmount
        decimal(10_2) DeliveryFee
        decimal(12_2) Payable
        int MemberCouponID FK
    }
    OrderItem {
        int OrderID PK,FK
        int LineNumber PK
        int ProductID FK
        nvarchar(60) ProductName
        nvarchar(10) CupSize
        int Quantity
        decimal(10_2) UnitPrice
        bit IsGift
        nvarchar(10) Sugar
        nvarchar(10) Temperature
        decimal(21_2) LineAmount
    }
    OrderPromotionUsage {
        int OrderID PK,FK
        int PromotionID FK
        int MemberCouponID FK
        varchar(12) SourceType
        nvarchar(60) PromotionNameSnapshot
        decimal(10_2) DiscountAmount
        datetime2(0) AppliedAt
    }
    Payment {
        int PaymentID PK
        int OrderID FK
        varchar(10) Kind
        varchar(10) Channel
        decimal(10_2) Amount
        varchar(10) Status
        varchar(60) ReferenceNo UK
        int OriginalPaymentID FK
        datetime2(0) CreatedAt
    }
    WalletLedger {
        int WalletID PK
        int MemberID FK
        varchar(10) Kind
        decimal(10_2) Delta
        int OrderID FK
        int RechargeID FK
        varchar(12) FundingType
        varchar(60) ReferenceNo UK
        datetime2(0) CreatedAt
    }
    PointLedger {
        int PointID PK
        int MemberID FK
        int OrderID FK
        int ExchangeID FK
        varchar(12) Kind
        int Delta
    }
    Delivery {
        int OrderID PK,FK
        nvarchar(40) Recipient
        varchar(20) Phone
        nvarchar(200) Address
        int RiderID FK
        varchar(12) Status
        datetime2(0) PickedAt
        datetime2(0) DeliveredAt
        nvarchar(200) ExceptionNote
    }
    StockMovement {
        int MovementID PK
        int IngredientID FK
        varchar(12) Kind
        decimal(12_3) Delta
        int OrderID FK
        int EmployeeID FK
        nvarchar(200) Note
        datetime2(0) CreatedAt
    }
    StockReservation {
        int ReservationID PK
        int OrderID FK
        int IngredientID FK
        decimal(12_3) ReservedQuantity
        varchar(12) Status
        datetime2(0) ReservedAt
        datetime2(0) ReleasedAt
    }
    PointExchangeEvent {
        int ExchangeID PK
        varchar(30) ExchangeNo UK
        int MemberCouponID FK
        int PointsCost
        varchar(12) Status
        datetime2(0) ExchangedAt
    }
    Product ||--o{ Recipe : "ProductID"
    Ingredient ||--o{ Recipe : "IngredientID"
    Ingredient ||--o| Stock : "IngredientID"
    Product |o--o{ Promotion : "ProductID"
    Member ||--o{ MemberCoupon : "MemberID"
    Coupon ||--o{ MemberCoupon : "CouponID"
    Member ||--o{ RechargeRecord : "MemberID"
    Promotion |o--o{ RechargeRecord : "PromotionID"
    Member |o--o{ SalesOrder : "MemberID"
    Employee |o--o{ SalesOrder : "EmployeeID"
    MemberCoupon |o--o{ SalesOrder : "MemberCouponID,MemberID"
    SalesOrder ||--o{ OrderItem : "OrderID"
    Product ||--o{ OrderItem : "ProductID"
    SalesOrder ||--o| OrderPromotionUsage : "OrderID"
    Promotion |o--o{ OrderPromotionUsage : "PromotionID"
    MemberCoupon |o--o{ OrderPromotionUsage : "MemberCouponID"
    SalesOrder ||--o{ Payment : "OrderID"
    Payment |o--o{ Payment : "OriginalPaymentID"
    Member ||--o{ WalletLedger : "MemberID"
    SalesOrder |o--o{ WalletLedger : "OrderID"
    RechargeRecord |o--o{ WalletLedger : "RechargeID"
    MemberCoupon ||--o{ PointExchangeEvent : "MemberCouponID"
    Member ||--o{ PointLedger : "MemberID"
    SalesOrder |o--o{ PointLedger : "OrderID max3"
    PointExchangeEvent |o--o{ PointLedger : "ExchangeID max2"
    SalesOrder ||--o| Delivery : "OrderID"
    Employee |o--o{ Delivery : "RiderID"
    Ingredient ||--o{ StockMovement : "IngredientID"
    SalesOrder |o--o{ StockMovement : "OrderID"
    Employee ||--o{ StockMovement : "EmployeeID"
    SalesOrder ||--o{ StockReservation : "OrderID"
    Ingredient ||--o{ StockReservation : "IngredientID"
```

完整规范化证明见[第六周报告](../result/stage2/design/normalization.md)，字段变更见[v1.0字典](data-dictionary-v1.md)。图形可由`python sql/tools/build-er.py`离线重建。
