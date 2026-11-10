# ER图册：物理事实与业务目标分开

范围为v0.1 dbo的全部20表。物理图的R01–R34与[联系清单](relationships.md)一一对应；完整属性和复合键见[实体页](entities.md)。Mermaid是本次默认可编辑格式，直接修改.mmd即可；SVG可直接浏览且可作为矢量编辑素材。

## 符号图例

| 符号 | 含义 |
| --- | --- |
| `||` / 1..1 | 恰好一个，必须参与 |
| `o|`（右端）或`|o`（左端） / 0..1 | 可选，至多一个 |
| `o{` / 0..N | 可选的一对多端 |
| `|{` / 1..N | 至少一个的一对多端；本次仅逻辑图的有效订单明细 |
| 实线 / `--` | 父外键组成子主键的识别联系 |
| 虚线 / `..` | 非识别联系；不表示证据不确定或可空 |
| PK / FK / UK | 主键/外键/单列唯一；复合唯一必须整体看实体清单 |
| required / nullable / computed | 非空/可空/计算属性；nullable可被CHECK按状态收紧 |
| R编号 | 声明外键对应编号；逻辑图保留编号便于对照 |

SVG采用逐联系展开视图，左框为父实体，右框为子实体，箭头表示父到子展开方向；线旁左数字是每子对应父数，右数字是每父对应子数。重复端点均为同一实体，不增加实体数。这样34条边不会互相遮挡；下方Mermaid采用共享实体节点，便于看整体连接拓扑。两种视图的联系完全相同。R26/27在Mermaid以一对多表示，并注明精确上限3/2；SVG与清单直接写0..3/0..2。条件参与、过滤唯一及互斥来源不能只看线型，必须结合规则表。

## 物理ER总览（实际DDL）

[查看SVG总览](../diagrams/physical-overview.svg) · [编辑Mermaid总览](../diagrams/physical-overview.mmd) · [编辑完整143属性图](../diagrams/physical-full.mmd)

总览只展示标识键，避免字段挤占空间；完整属性图含20表全部143列，Recipe.Quantity、会员券状态、优惠金额等业务属性均保留于完整图与实体清单。

```mermaid
erDiagram
    Product {
        int ProductID PK "required"
    }
    Ingredient {
        int IngredientID PK "required"
    }
    Recipe {
        int ProductID PK,FK "required"
        int IngredientID PK,FK "required"
    }
    Stock {
        int IngredientID PK,FK "required"
    }
    Employee {
        int EmployeeID PK "required"
    }
    Member {
        int MemberID PK "required"
    }
    Coupon {
        int CouponID PK "required"
    }
    Promotion {
        int PromotionID PK "required"
    }
    MemberCoupon {
        int MemberCouponID PK "required"
    }
    RechargeRecord {
        int RechargeID PK "required"
    }
    SalesOrder {
        int OrderID PK "required"
    }
    OrderItem {
        int OrderID PK,FK "required"
        int LineNumber PK "required"
    }
    OrderPromotionUsage {
        int OrderID PK,FK "required"
    }
    Payment {
        int PaymentID PK "required"
    }
    WalletLedger {
        int WalletID PK "required"
    }
    PointExchange {
        int ExchangeID PK "required"
    }
    PointLedger {
        int PointID PK "required"
    }
    Delivery {
        int OrderID PK,FK "required"
    }
    StockMovement {
        int MovementID PK "required"
    }
    StockReservation {
        int ReservationID PK "required"
    }
    Product ||--o{ Recipe : "R01 商品具有标准配方项"
    Ingredient ||--o{ Recipe : "R02 物料用于配方项"
    Ingredient ||--o| Stock : "R03 物料具有库存汇总"
    Product |o..o{ Promotion : "R04 商品适用营销活动"
    Member ||..o{ MemberCoupon : "R05 会员持有券实例"
    Coupon ||..o{ MemberCoupon : "R06 券规则实例化"
    Member ||..o{ RechargeRecord : "R07 会员发起充值"
    Promotion |o..o{ RechargeRecord : "R08 活动作为充值赠送来源"
    Member |o..o{ SalesOrder : "R09 会员关联销售订单"
    Employee |o..o{ SalesOrder : "R10 员工经办销售订单"
    MemberCoupon |o..o{ SalesOrder : "R11 订单选用归属会员的券"
    SalesOrder ||--o{ OrderItem : "R12 订单包含成交行"
    Product ||..o{ OrderItem : "R13 商品被成交行引用"
    SalesOrder ||--o| OrderPromotionUsage : "R14 订单记录本单优惠"
    Promotion |o..o{ OrderPromotionUsage : "R15 活动作为销售优惠来源"
    MemberCoupon |o..o{ OrderPromotionUsage : "R16 券实例作为销售优惠来源"
    SalesOrder ||..o{ Payment : "R17 订单发生支付/退款尝试"
    Payment |o..o{ Payment : "R18 退款追溯原支付记录"
    Member ||..o{ WalletLedger : "R19 会员拥有钱包变动"
    SalesOrder |o..o{ WalletLedger : "R20 订单引发钱包变动"
    RechargeRecord |o..o{ WalletLedger : "R21 充值引发钱包变动"
    Member ||..o{ PointExchange : "R22 会员发起兑换"
    Coupon ||..o{ PointExchange : "R23 券规则被兑换"
    MemberCoupon ||..o{ PointExchange : "R24 兑换关联所发会员券"
    Member ||..o{ PointLedger : "R25 会员拥有积分变动"
    SalesOrder |o..o{ PointLedger : "R26 订单引发积分变动 上限3条"
    PointExchange |o..o{ PointLedger : "R27 兑换引发积分变动 上限2条"
    SalesOrder ||--o| Delivery : "R28 订单具有配送任务"
    Employee |o..o{ Delivery : "R29 员工承接配送任务"
    Ingredient ||..o{ StockMovement : "R30 物料发生库存变动"
    SalesOrder |o..o{ StockMovement : "R31 订单关联库存耗用"
    Employee ||..o{ StockMovement : "R32 员工经办库存变动"
    SalesOrder ||..o{ StockReservation : "R33 订单预留物料"
    Ingredient ||..o{ StockReservation : "R34 物料被订单预留"
```

## 分模块物理图

以下每条联系只分配给一个模块；跨模块父/子实体作为上下文重复显示，仍指同一实体。三图联系数8+12+14=34，合并与总览一致。

### 商品、配方与库存（8条联系）

[SVG图](../diagrams/inventory.svg) · [可编辑Mermaid](../diagrams/inventory.mmd)

```mermaid
erDiagram
    Product {
        int ProductID PK "required"
    }
    Ingredient {
        int IngredientID PK "required"
    }
    Recipe {
        int ProductID PK,FK "required"
        int IngredientID PK,FK "required"
    }
    Stock {
        int IngredientID PK,FK "required"
    }
    Employee {
        int EmployeeID PK "required"
    }
    SalesOrder {
        int OrderID PK "required"
    }
    StockMovement {
        int MovementID PK "required"
    }
    StockReservation {
        int ReservationID PK "required"
    }
    Product ||--o{ Recipe : "R01 商品具有标准配方项"
    Ingredient ||--o{ Recipe : "R02 物料用于配方项"
    Ingredient ||--o| Stock : "R03 物料具有库存汇总"
    Ingredient ||..o{ StockMovement : "R30 物料发生库存变动"
    SalesOrder |o..o{ StockMovement : "R31 订单关联库存耗用"
    Employee ||..o{ StockMovement : "R32 员工经办库存变动"
    SalesOrder ||..o{ StockReservation : "R33 订单预留物料"
    Ingredient ||..o{ StockReservation : "R34 物料被订单预留"
```

### 订单、支付与履约（12条联系）

[SVG图](../diagrams/sales.svg) · [可编辑Mermaid](../diagrams/sales.mmd)

```mermaid
erDiagram
    Product {
        int ProductID PK "required"
    }
    Employee {
        int EmployeeID PK "required"
    }
    Member {
        int MemberID PK "required"
    }
    Promotion {
        int PromotionID PK "required"
    }
    MemberCoupon {
        int MemberCouponID PK "required"
    }
    SalesOrder {
        int OrderID PK "required"
    }
    OrderItem {
        int OrderID PK,FK "required"
        int LineNumber PK "required"
    }
    OrderPromotionUsage {
        int OrderID PK,FK "required"
    }
    Payment {
        int PaymentID PK "required"
    }
    Delivery {
        int OrderID PK,FK "required"
    }
    Member |o..o{ SalesOrder : "R09 会员关联销售订单"
    Employee |o..o{ SalesOrder : "R10 员工经办销售订单"
    MemberCoupon |o..o{ SalesOrder : "R11 订单选用归属会员的券"
    SalesOrder ||--o{ OrderItem : "R12 订单包含成交行"
    Product ||..o{ OrderItem : "R13 商品被成交行引用"
    SalesOrder ||--o| OrderPromotionUsage : "R14 订单记录本单优惠"
    Promotion |o..o{ OrderPromotionUsage : "R15 活动作为销售优惠来源"
    MemberCoupon |o..o{ OrderPromotionUsage : "R16 券实例作为销售优惠来源"
    SalesOrder ||..o{ Payment : "R17 订单发生支付/退款尝试"
    Payment |o..o{ Payment : "R18 退款追溯原支付记录"
    SalesOrder ||--o| Delivery : "R28 订单具有配送任务"
    Employee |o..o{ Delivery : "R29 员工承接配送任务"
```

### 会员、营销、资金与积分（14条联系）

[SVG图](../diagrams/membership.svg) · [可编辑Mermaid](../diagrams/membership.mmd)

```mermaid
erDiagram
    Product {
        int ProductID PK "required"
    }
    Member {
        int MemberID PK "required"
    }
    Coupon {
        int CouponID PK "required"
    }
    Promotion {
        int PromotionID PK "required"
    }
    MemberCoupon {
        int MemberCouponID PK "required"
    }
    RechargeRecord {
        int RechargeID PK "required"
    }
    SalesOrder {
        int OrderID PK "required"
    }
    WalletLedger {
        int WalletID PK "required"
    }
    PointExchange {
        int ExchangeID PK "required"
    }
    PointLedger {
        int PointID PK "required"
    }
    Product |o..o{ Promotion : "R04 商品适用营销活动"
    Member ||..o{ MemberCoupon : "R05 会员持有券实例"
    Coupon ||..o{ MemberCoupon : "R06 券规则实例化"
    Member ||..o{ RechargeRecord : "R07 会员发起充值"
    Promotion |o..o{ RechargeRecord : "R08 活动作为充值赠送来源"
    Member ||..o{ WalletLedger : "R19 会员拥有钱包变动"
    SalesOrder |o..o{ WalletLedger : "R20 订单引发钱包变动"
    RechargeRecord |o..o{ WalletLedger : "R21 充值引发钱包变动"
    Member ||..o{ PointExchange : "R22 会员发起兑换"
    Coupon ||..o{ PointExchange : "R23 券规则被兑换"
    MemberCoupon ||..o{ PointExchange : "R24 兑换关联所发会员券"
    Member ||..o{ PointLedger : "R25 会员拥有积分变动"
    SalesOrder |o..o{ PointLedger : "R26 订单引发积分变动 上限3条"
    PointExchange |o..o{ PointLedger : "R27 兑换引发积分变动 上限2条"
```

## 逻辑ER：业务目标，不代表数据库已强制

[逻辑SVG](../diagrams/logical.svg) · [逻辑Mermaid图源](../diagrams/logical.mmd)

仍保留20个业务实体，使用原名便于追溯。R22/23的会员/券规则归属从已发会员券推导，不再作为相互独立的直接关系；兑换事件保留，不消失。图中SalesOrder在R12的1..N范围特指已生效的完整订单；组装中的草稿可以暂时零行。其余条件参与必须与下表一起理解，不能用一条全局线表达互斥业务子集。

| 逻辑目标/条件参与 | 实际差异与编号 |
| --- | --- |
| 可售SKU：完整配方1..N，配方所需物料须恰有库存1..1；主数据草稿仍允许0 | BR07 / I01，物理图不保证父端必有子 |
| 有效订单明细1..N，匿名柜台会员0..1，线上会员1..1 | BR04/05/08；只有线上会员条件已由CHECK保证 |
| 配送有效订单任务1..1，自提订单任务0；已指派后的任务骑手1..1且有资格 | BR35/36 / I01/I09，跨表履约和资格未强制 |
| 有销售优惠时使用记录1..1；活动/券来源恰选一个并与订单一致 | BR13/14 / I04，表内互斥已保证，订单整体未保证 |
| 成功充值产生本金入账，赠送为0时可无赠送流水；付款/退款及完成计分与来源保持同会员 | BR19–23/37–40 / I02/I07，数量、金额及原子维护需统一事务入口 |
| 成功兑换的发券与扣分同时存在；是否允许同规则重复领券及同券多兑换需确认 | BR16/39/40 / I05，故不擅将R24改成已保证1:1 |
| 顾客取消、制作、配送、商家异常与退款遵守状态转换；保留历史与审批事件 | BR25–44 / I06/I08–10，不能由状态枚举证明 |

待确认的本金/赠送顺序、积分比例/有效期、券恢复及优惠叠加另见BR47–56，不把推荐方案虚构为结构。新增积分意愿、操作事件、岗位关系等建议见问题清单，不作为现存实体混入物理图。

```mermaid
erDiagram
    Product {
        int ProductID PK "required"
    }
    Ingredient {
        int IngredientID PK "required"
    }
    Recipe {
        int ProductID PK,FK "required"
        int IngredientID PK,FK "required"
    }
    Stock {
        int IngredientID PK,FK "required"
    }
    Employee {
        int EmployeeID PK "required"
    }
    Member {
        int MemberID PK "required"
    }
    Coupon {
        int CouponID PK "required"
    }
    Promotion {
        int PromotionID PK "required"
    }
    MemberCoupon {
        int MemberCouponID PK "required"
    }
    RechargeRecord {
        int RechargeID PK "required"
    }
    SalesOrder {
        int OrderID PK "required"
    }
    OrderItem {
        int OrderID PK,FK "required"
        int LineNumber PK "required"
    }
    OrderPromotionUsage {
        int OrderID PK,FK "required"
    }
    Payment {
        int PaymentID PK "required"
    }
    WalletLedger {
        int WalletID PK "required"
    }
    PointExchange {
        int ExchangeID PK "required"
    }
    PointLedger {
        int PointID PK "required"
    }
    Delivery {
        int OrderID PK,FK "required"
    }
    StockMovement {
        int MovementID PK "required"
    }
    StockReservation {
        int ReservationID PK "required"
    }
    Product ||--o{ Recipe : "R01 商品具有标准配方项"
    Ingredient ||--o{ Recipe : "R02 物料用于配方项"
    Ingredient ||--o| Stock : "R03 物料具有库存汇总"
    Product |o..o{ Promotion : "R04 商品适用营销活动"
    Member ||..o{ MemberCoupon : "R05 会员持有券实例"
    Coupon ||..o{ MemberCoupon : "R06 券规则实例化"
    Member ||..o{ RechargeRecord : "R07 会员发起充值"
    Promotion |o..o{ RechargeRecord : "R08 活动作为充值赠送来源"
    Member |o..o{ SalesOrder : "R09 会员关联销售订单"
    Employee |o..o{ SalesOrder : "R10 员工经办销售订单"
    MemberCoupon |o..o{ SalesOrder : "R11 订单选用归属会员的券"
    SalesOrder ||--|{ OrderItem : "R12 订单包含成交行"
    Product ||..o{ OrderItem : "R13 商品被成交行引用"
    SalesOrder ||--o| OrderPromotionUsage : "R14 订单记录本单优惠"
    Promotion |o..o{ OrderPromotionUsage : "R15 活动作为销售优惠来源"
    MemberCoupon |o..o{ OrderPromotionUsage : "R16 券实例作为销售优惠来源"
    SalesOrder ||..o{ Payment : "R17 订单发生支付/退款尝试"
    Payment |o..o{ Payment : "R18 退款追溯原支付记录"
    Member ||..o{ WalletLedger : "R19 会员拥有钱包变动"
    SalesOrder |o..o{ WalletLedger : "R20 订单引发钱包变动"
    RechargeRecord |o..o{ WalletLedger : "R21 充值引发钱包变动"
    MemberCoupon ||..o{ PointExchange : "R24 兑换关联所发会员券"
    Member ||..o{ PointLedger : "R25 会员拥有积分变动"
    SalesOrder |o..o{ PointLedger : "R26 订单引发积分变动 上限3条"
    PointExchange |o..o{ PointLedger : "R27 兑换引发积分变动 上限2条"
    SalesOrder ||--o| Delivery : "R28 订单具有配送任务"
    Employee |o..o{ Delivery : "R29 员工承接配送任务"
    Ingredient ||..o{ StockMovement : "R30 物料发生库存变动"
    SalesOrder |o..o{ StockMovement : "R31 订单关联库存耗用"
    Employee ||..o{ StockMovement : "R32 员工经办库存变动"
    SalesOrder ||..o{ StockReservation : "R33 订单预留物料"
    Ingredient ||..o{ StockReservation : "R34 物料被订单预留"
```

## 如何解释这套模型

按[设计思路与答辩](README.md)讲解，从SKU与配方、多对多关联实体、弱实体、最小/最大参与，到复合外键、自关联、条件来源、快照与汇总，最后对照问题清单说明未实现规则。
