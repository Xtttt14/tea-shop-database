SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;
GO
USE TeaShopWeek6_20261014_Aligned_v01;
GO
-- PK, candidate keys and FK are defined next to their columns in 01-schema.sql.
SET XACT_ABORT ON;
BEGIN TRANSACTION;
ALTER TABLE dbo.Product ADD CONSTRAINT CK_Product_Price CHECK(Price > 0);
ALTER TABLE dbo.Recipe ADD CONSTRAINT CK_Recipe_Quantity CHECK(Quantity > 0);
ALTER TABLE dbo.Stock ADD CONSTRAINT CK_Stock_Balance CHECK(OnHand >= 0 AND Reserved >= 0 AND Reserved <= OnHand);
ALTER TABLE dbo.Member ADD CONSTRAINT CK_Member_Assets CHECK(Balance >= 0 AND Points >= 0);
ALTER TABLE dbo.Employee ADD CONSTRAINT CK_Employee_Job CHECK(Job IN ('MANAGER','CASHIER','MAKER','STOCK','RIDER'));
ALTER TABLE dbo.Coupon ADD CONSTRAINT CK_Coupon_Rule CHECK(MinimumAmount >= DiscountAmount AND DiscountAmount > 0 AND StartsAt < ExpiresAt);
ALTER TABLE dbo.Promotion ADD CONSTRAINT CK_Promotion_Rule CHECK(PromotionType IN ('DISCOUNT','BUY_ONE_GET_ONE','RECHARGE_BONUS') AND StartsAt < ExpiresAt AND
 (PromotionType='DISCOUNT' AND ProductID IS NOT NULL AND DiscountRate IS NOT NULL AND DiscountRate > 0 AND DiscountRate < 1 OR
  PromotionType='BUY_ONE_GET_ONE' AND ProductID IS NOT NULL AND DiscountRate IS NULL OR
  PromotionType='RECHARGE_BONUS' AND ProductID IS NULL AND DiscountRate IS NULL));
ALTER TABLE dbo.MemberCoupon ADD CONSTRAINT CK_MemberCoupon_Status CHECK(Status IN ('AVAILABLE','RESERVED','USED','EXPIRED'));
ALTER TABLE dbo.RechargeRecord ADD CONSTRAINT CK_Recharge_Values CHECK(PrincipalAmount > 0 AND BonusAmount >= 0 AND
 Status IN ('PENDING','SUCCESS','FAILED','VERIFYING') AND
 (Status <> 'SUCCESS' OR ConfirmedAt IS NOT NULL) AND (ConfirmedAt IS NULL OR ConfirmedAt >= RequestedAt));
ALTER TABLE dbo.SalesOrder ADD CONSTRAINT CK_Order_Channel CHECK(Channel IN ('ONLINE','COUNTER')),
 CONSTRAINT CK_Order_Fulfillment CHECK(Fulfillment IN ('PICKUP','DELIVERY')),
 CONSTRAINT CK_Order_Status CHECK(Status IN ('PENDING','PAID','MAKING','READY','DELIVERING','COMPLETED','CANCELLED','REFUNDED')),
 CONSTRAINT CK_Order_Amount CHECK(GoodsAmount > 0 AND DiscountAmount >= 0 AND DiscountAmount <= GoodsAmount AND DeliveryFee >= 0),
 CONSTRAINT CK_Order_Member CHECK((Channel <> 'ONLINE' OR MemberID IS NOT NULL) AND (MemberCouponID IS NULL OR MemberID IS NOT NULL)),
 CONSTRAINT CK_Order_PickupFee CHECK(Fulfillment <> 'PICKUP' OR DeliveryFee = 0),
 CONSTRAINT CK_Order_Completion CHECK((Status <> 'COMPLETED' OR CompletedAt IS NOT NULL) AND (CompletedAt IS NULL OR CompletedAt >= CreatedAt));
ALTER TABLE dbo.OrderItem ADD CONSTRAINT CK_Item_Values CHECK(LineNumber > 0 AND Quantity > 0 AND UnitPrice >= 0 AND
 ((IsGift=0 AND UnitPrice > 0) OR (IsGift=1 AND UnitPrice = 0))),
 CONSTRAINT CK_Item_Options CHECK(Sugar IN (N'无糖',N'三分糖',N'半糖',N'全糖') AND Temperature IN (N'热',N'常温',N'少冰',N'正常冰'));
ALTER TABLE dbo.OrderPromotionUsage ADD CONSTRAINT CK_OrderPromotion_Values CHECK(SourceType IN ('PROMOTION','COUPON') AND DiscountAmount >= 0 AND
 (SourceType='PROMOTION' AND PromotionID IS NOT NULL AND MemberCouponID IS NULL OR
  SourceType='COUPON' AND PromotionID IS NULL AND MemberCouponID IS NOT NULL));
ALTER TABLE dbo.Payment ADD CONSTRAINT CK_Payment_Values CHECK(Amount >= 0 AND Kind IN ('PAY','REFUND') AND Channel IN ('CASH','EXTERNAL','BALANCE') AND Status IN ('PENDING','SUCCESS','FAILED','VERIFYING')),
 CONSTRAINT CK_Payment_Original CHECK((Kind = 'PAY' AND OriginalPaymentID IS NULL) OR (Kind = 'REFUND' AND OriginalPaymentID IS NOT NULL AND OriginalPaymentID <> PaymentID));
ALTER TABLE dbo.WalletLedger ADD CONSTRAINT CK_Wallet_Sign CHECK(FundingType IN ('PRINCIPAL','BONUS') AND
 ((Kind = 'RECHARGE' AND Delta > 0 AND OrderID IS NULL AND RechargeID IS NOT NULL) OR
  (Kind = 'BONUS' AND Delta > 0 AND OrderID IS NULL AND RechargeID IS NOT NULL) OR
  (Kind = 'SPEND' AND Delta < 0 AND OrderID IS NOT NULL AND RechargeID IS NULL) OR
  (Kind = 'REFUND' AND Delta > 0 AND OrderID IS NOT NULL AND RechargeID IS NULL) OR
  (Kind = 'ADJUST' AND Delta <> 0)));
ALTER TABLE dbo.PointExchange ADD CONSTRAINT CK_PointExchange_Values CHECK(PointsCost > 0 AND Status IN ('SUCCESS','CANCELLED'));
ALTER TABLE dbo.PointLedger ADD CONSTRAINT CK_Point_Sign CHECK((Kind = 'EARN' AND Delta > 0 AND OrderID IS NOT NULL AND ExchangeID IS NULL) OR
 (Kind = 'REVERSE' AND Delta < 0 AND OrderID IS NOT NULL AND ExchangeID IS NULL) OR
 (Kind = 'REDEEM' AND Delta < 0 AND OrderID IS NULL AND ExchangeID IS NOT NULL) OR
 (Kind = 'ADJUST' AND Delta <> 0));
ALTER TABLE dbo.Delivery ADD CONSTRAINT CK_Delivery_Status CHECK(Status IN ('WAITING','ASSIGNED','IN_TRANSIT','DELIVERED','FAILED')),
 CONSTRAINT CK_Delivery_Time CHECK((Status <> 'DELIVERED' OR (PickedAt IS NOT NULL AND DeliveredAt IS NOT NULL)) AND (DeliveredAt IS NULL OR (PickedAt IS NOT NULL AND DeliveredAt >= PickedAt))),
 CONSTRAINT CK_Delivery_Rider CHECK(Status NOT IN ('ASSIGNED','IN_TRANSIT','DELIVERED') OR RiderID IS NOT NULL);
ALTER TABLE dbo.StockMovement ADD CONSTRAINT CK_Movement_Sign CHECK((Kind IN ('INBOUND','RETURN') AND Delta > 0) OR (Kind IN ('SALE','LOSS') AND Delta < 0) OR (Kind = 'ADJUST' AND Delta <> 0));
ALTER TABLE dbo.StockReservation ADD CONSTRAINT CK_Reservation_Values CHECK(ReservedQuantity > 0 AND Status IN ('RESERVED','CONSUMED','RELEASED') AND
 ((Status='RESERVED' AND ReleasedAt IS NULL) OR (Status IN ('CONSUMED','RELEASED') AND ReleasedAt IS NOT NULL AND ReleasedAt >= ReservedAt)));
COMMIT;
GO
-- Self-contained cases run before seed. All demonstration rows are rolled back.
SET NOCOUNT ON;
SET XACT_ABORT OFF;
BEGIN TRY
 BEGIN TRANSACTION;
 INSERT dbo.Product(ProductID,ProductCode,ProductName,CupSize,Price)
 VALUES(990,'CONSTRAINT-OK',N'约束合法样例',N'中杯',10);
 INSERT dbo.Ingredient VALUES(990,N'约束测试物料',N'克');
 INSERT dbo.Stock(IngredientID,OnHand) VALUES(990,100);
 INSERT dbo.Recipe VALUES(990,990,1);
 IF (SELECT IsActive FROM dbo.Product WHERE ProductID=990)<>1 OR
    (SELECT Reserved FROM dbo.Stock WHERE IngredientID=990)<>0
  THROW 51600,'DEFAULT values mismatch',1;
 SELECT 'LEGAL + DEFAULT + FK' AS Evidence,p.ProductID,p.IsActive,s.OnHand,s.Reserved
 FROM dbo.Product p JOIN dbo.Recipe r ON r.ProductID=p.ProductID
 JOIN dbo.Stock s ON s.IngredientID=r.IngredientID WHERE p.ProductID=990;
 DECLARE @checks TABLE(ID int PRIMARY KEY,Label varchar(40),Statement nvarchar(max),Expected int);
 INSERT @checks VALUES
 (1,'PRIMARY KEY',N'INSERT dbo.Product VALUES(990,''OTHER-CODE'',N''x'',N''中杯'',10,1)',2627),
 (2,'UNIQUE SKU',N'INSERT dbo.Product VALUES(991,''CONSTRAINT-OK'',N''x'',N''中杯'',10,1)',2627),
 (3,'CHECK price',N'UPDATE dbo.Product SET Price=-1 WHERE ProductID=990',547),
 (4,'NOT NULL',N'UPDATE dbo.Product SET ProductName=NULL WHERE ProductID=990',515),
 (5,'FOREIGN KEY',N'INSERT dbo.Recipe VALUES(990,999,1)',547),
 (6,'CHECK stock',N'UPDATE dbo.Stock SET Reserved=101 WHERE IngredientID=990',547);
 DECLARE @id int=1,@sql nvarchar(max),@label varchar(40),@expected int,@actual int;
 WHILE @id<=6
 BEGIN
  SELECT @sql=Statement,@label=Label,@expected=Expected FROM @checks WHERE ID=@id;
  SET @actual=0;
  BEGIN TRY
   EXEC sys.sp_executesql @sql;
  END TRY
  BEGIN CATCH
   SET @actual=ERROR_NUMBER();
  END CATCH;
  IF @actual<>@expected
  BEGIN
   DECLARE @message nvarchar(2048)=CONCAT('Constraint case failed: ',@label,' expected ',@expected,' actual ',@actual);
   THROW 51601,@message,1;
  END;
  SELECT @label AS RejectedCase,@actual AS ActualError,@expected AS ExpectedError;
  SET @id+=1;
 END;
 ROLLBACK;
 PRINT 'PASS: constraint.sql legal / defaults / six illegal cases; all test rows rolled back';
END TRY
BEGIN CATCH
 IF @@TRANCOUNT>0 ROLLBACK;
 THROW;
END CATCH;
SET XACT_ABORT ON;
GO


