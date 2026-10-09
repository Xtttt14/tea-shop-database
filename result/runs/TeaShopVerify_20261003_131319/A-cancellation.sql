SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;
GO
USE TeaShopVerify_20261003_131319_A;
GO
SET NOCOUNT ON;
SET XACT_ABORT ON;
-- A serialized teaching transaction. No production API or payment call is made.
BEGIN TRY
 BEGIN TRANSACTION;
 DECLARE @before decimal(12,3)=(SELECT OnHand FROM dbo.Stock WHERE IngredientID=1);
 INSERT dbo.SalesOrder(OrderID,OrderNo,MemberID,Channel,Fulfillment,Status,GoodsAmount)
 VALUES(970,'DEMO-CANCEL',2,'ONLINE','PICKUP','PAID',12);
 INSERT dbo.OrderItem(OrderID,LineNumber,ProductID,ProductName,CupSize,Quantity,UnitPrice,Sugar,Temperature)
 VALUES(970,1,1,N'原味奶茶',N'中杯',1,12,N'半糖',N'热');
 INSERT dbo.Payment(PaymentID,OrderID,Kind,Channel,Amount,Status,ReferenceNo)
 VALUES(970,970,'PAY','EXTERNAL',12,'SUCCESS','DEMO-CANCEL-PAY');
 INSERT dbo.StockReservation(ReservationID,OrderID,IngredientID,ReservedQuantity)
 SELECT 970+IngredientID,970,IngredientID,Quantity FROM dbo.Recipe WHERE ProductID=1;
 UPDATE s SET Reserved=s.Reserved+r.ReservedQuantity FROM dbo.Stock s
 JOIN dbo.StockReservation r ON s.IngredientID=r.IngredientID WHERE r.OrderID=970;
 SELECT 'BEFORE CUSTOMER CANCEL' AS Step,OrderID,Status FROM dbo.SalesOrder WHERE OrderID=970;
 IF NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WITH(UPDLOCK,HOLDLOCK) WHERE OrderID=970 AND Status IN ('PENDING','PAID'))
 THROW 51300,'Customer cancellation forbidden after making begins',1;
 INSERT dbo.Payment(PaymentID,OrderID,Kind,Channel,Amount,Status,ReferenceNo,OriginalPaymentID)
 SELECT 971,OrderID,'REFUND',Channel,Amount,'SUCCESS','DEMO-CANCEL-REFUND',PaymentID FROM dbo.Payment WHERE PaymentID=970;
 UPDATE s SET Reserved=s.Reserved-r.ReservedQuantity FROM dbo.Stock s
 JOIN dbo.StockReservation r ON s.IngredientID=r.IngredientID WHERE r.OrderID=970 AND r.Status='RESERVED';
 UPDATE dbo.StockReservation SET Status='RELEASED',ReleasedAt=SYSDATETIME() WHERE OrderID=970 AND Status='RESERVED';
 UPDATE dbo.SalesOrder SET Status='CANCELLED' WHERE OrderID=970;
 IF (SELECT OnHand FROM dbo.Stock WHERE IngredientID=1)<>@before THROW 51301,'Cancel must not consume ingredients',1;
 IF EXISTS(SELECT 1 FROM dbo.Stock WHERE Reserved<>0) THROW 51302,'Reservations not released',1;
 IF EXISTS(SELECT 1 FROM dbo.PointLedger WHERE OrderID=970) THROW 51303,'Cancelled order earned points',1;
 SELECT 'AFTER CUSTOMER CANCEL' AS Step,OrderID,Status FROM dbo.SalesOrder WHERE OrderID=970;
 SELECT IngredientID,ReservedQuantity,Status FROM dbo.StockReservation WHERE OrderID=970;
 PRINT 'PASS: paid cancellation before making / refund / release / no points';
 -- A second independent order has started production; the same guard must reject it.
 INSERT dbo.SalesOrder(OrderID,OrderNo,MemberID,Channel,Fulfillment,Status,GoodsAmount)
 VALUES(980,'DEMO-CANCEL-DENIED',2,'ONLINE','PICKUP','MAKING',12);
 DECLARE @caught int=0;
 BEGIN TRY
  IF NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WITH(UPDLOCK,HOLDLOCK) WHERE OrderID=980 AND Status IN ('PENDING','PAID'))
  THROW 51300,'Customer cancellation forbidden after making begins',1;
 END TRY
 BEGIN CATCH
  SET @caught=ERROR_NUMBER();
 END CATCH;
 IF @caught<>51300 THROW 51304,'Making cancellation guard failed',1;
 IF (SELECT Status FROM dbo.SalesOrder WHERE OrderID=980)<>'MAKING' THROW 51305,'Making order changed',1;
 PRINT 'PASS: customer cancellation during MAKING rejected (51300)';
 ROLLBACK;
END TRY
BEGIN CATCH
 IF @@TRANCOUNT>0 ROLLBACK;
 THROW;
END CATCH;
GO
