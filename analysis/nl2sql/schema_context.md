# 茶序门店查询模式

SQL Server 2025 Express (17.0.1000.7)，dbo 架构。以下为 sql/01-schema.sql 的查询字段子集。PK 主键，FK 外键，? 可空。编号为 int，金额为 decimal(10,2) 元，库存及配方为 decimal(12,3)，时间为门店本地 datetime2(0)。文字列为 nvarchar，状态和渠道为 varchar。仅使用以下字段。

- Product(ProductID PK, ProductName 菜单品名, CupSize 规格如中杯或大杯, Price 现价, IsActive bit 1在售0停售)。同名不同规格是不同商品。
- Ingredient(IngredientID PK, IngredientName 原料名, Unit 计量单位如毫升、套)。
- Stock(IngredientID PK FK→Ingredient, OnHand 账面量, Reserved 已预留量)。可用量为账面量减预留量，0≤预留量≤账面量。
- Recipe(ProductID FK→Product, IngredientID FK→Ingredient, Quantity 每杯标准用量>0)，前两列联合主键。
- Member(MemberID PK, DisplayName 会员昵称, Points 当前积分非负整数)。
- SalesOrder(OrderID PK, MemberID? FK→Member 空表示散客, Channel 下单渠道 ONLINE/COUNTER, Status 状态 PENDING/PAID/MAKING/READY/DELIVERING/COMPLETED/CANCELLED/REFUNDED, CreatedAt 创建时间, CompletedAt? 完成时间, GoodsAmount 商品总额, DiscountAmount 优惠额, DeliveryFee 配送费, Payable 计算列应付=商品总额−优惠额+配送费)。
- OrderItem(OrderID FK→SalesOrder, LineNumber int 行号, ProductID FK→Product, Quantity int 正杯数, UnitPrice 成交单价, IsGift bit 1赠品0正价行, LineAmount 计算列=杯数×成交单价)。前两列联合主键。赠品单价为零。同一订单同款可出现多行。

沿用 app.ProductSalesSummary 和 app.SalesStatistics 的口径。销售只计 COMPLETED，按 CompletedAt 归日。销量按明细杯数含赠品，营业额按整单 Payable，商品销售额按 LineAmount。日期区间含首尾整天。
