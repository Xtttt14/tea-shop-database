SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;
GO
USE TeaShopVerify_20261003_131319_B;
GO
SET XACT_ABORT ON;
SET NOCOUNT ON;
-- Reversible product INSERT / SELECT / UPDATE / DELETE.
BEGIN TRANSACTION;
SELECT 'PRODUCT BEFORE INSERT' AS Step,COUNT(*) AS DemoRows FROM dbo.Product WHERE ProductID=900;
INSERT dbo.Product VALUES (900,'DEMO-TEMP',N'演示商品',N'中杯',15,1);
SELECT * FROM dbo.Product WHERE ProductID=900;
UPDATE dbo.Product SET Price=16 WHERE ProductID=900;
IF (SELECT Price FROM dbo.Product WHERE ProductID=900) <> 16 THROW 51001,'CRUD update failed',1;
SELECT 'PRODUCT AFTER UPDATE' AS Step,ProductID,Price FROM dbo.Product WHERE ProductID=900;
DELETE dbo.Product WHERE ProductID=900;
IF EXISTS(SELECT 1 FROM dbo.Product WHERE ProductID=900) THROW 51002,'CRUD delete failed',1;
SELECT 'PRODUCT AFTER DELETE' AS Step,COUNT(*) AS DemoRows FROM dbo.Product WHERE ProductID=900;
ROLLBACK;
PRINT 'PASS: product CRUD';

-- Stock receipt and its movement must be written together.
BEGIN TRANSACTION;
UPDATE dbo.Stock SET OnHand=OnHand+500 WHERE IngredientID=1;
INSERT dbo.StockMovement(MovementID,IngredientID,Kind,Delta,EmployeeID,Note) VALUES(900,1,'INBOUND',500,4,N'补货演示');
SELECT * FROM dbo.v_StockAvailable WHERE IngredientID=1;
ROLLBACK;
PRINT 'PASS: stock receipt rollback';

-- Physical DELETE is demonstrated only on temporary, unused teaching records.
-- Real stock movements and paid orders must be retained for audit.
BEGIN TRY
 BEGIN TRANSACTION;
 INSERT dbo.Ingredient VALUES(990,N'临时CRUD物料',N'克');
 SELECT 'STOCK BEFORE INSERT' AS Step,COUNT(*) AS DemoRows FROM dbo.Stock WHERE IngredientID=990;
 INSERT dbo.Stock(IngredientID,OnHand) VALUES(990,0);
 SELECT 'STOCK AFTER INSERT' AS Step,IngredientID,OnHand,Reserved FROM dbo.Stock WHERE IngredientID=990;
 UPDATE dbo.Stock SET OnHand=100 WHERE IngredientID=990;
 INSERT dbo.StockMovement(MovementID,IngredientID,Kind,Delta,EmployeeID,Note)
 VALUES(990,990,'INBOUND',100,4,N'临时CRUD入库，实验后整体回滚');
 IF (SELECT OnHand FROM dbo.Stock WHERE IngredientID=990)<>100 THROW 51006,'Stock update failed',1;
 SELECT 'STOCK AFTER UPDATE' AS Step,IngredientID,OnHand,Reserved FROM dbo.Stock WHERE IngredientID=990;
 DELETE dbo.StockMovement WHERE MovementID=990;
 DELETE dbo.Stock WHERE IngredientID=990;
 IF EXISTS(SELECT 1 FROM dbo.Stock WHERE IngredientID=990) THROW 51007,'Stock delete failed',1;
 SELECT 'STOCK AFTER DELETE' AS Step,COUNT(*) AS DemoRows FROM dbo.Stock WHERE IngredientID=990;
 DELETE dbo.Ingredient WHERE IngredientID=990;
 ROLLBACK;
 PRINT 'PASS: stock INSERT SELECT UPDATE DELETE, rolled back';
END TRY
BEGIN CATCH
 IF @@TRANCOUNT>0 ROLLBACK;
 THROW;
END CATCH;

BEGIN TRY
 BEGIN TRANSACTION;
 SELECT 'ORDER BEFORE INSERT' AS Step,COUNT(*) AS DemoRows FROM dbo.SalesOrder WHERE OrderID=990;
 INSERT dbo.SalesOrder(OrderID,OrderNo,Channel,Fulfillment,Status,GoodsAmount)
 VALUES(990,'DEMO-DELETE-ORDER','COUNTER','PICKUP','PENDING',12);
 INSERT dbo.OrderItem(OrderID,LineNumber,ProductID,ProductName,CupSize,Quantity,UnitPrice,Sugar,Temperature)
 VALUES(990,1,1,N'原味奶茶',N'中杯',1,12,N'半糖',N'热');
 SELECT 'ORDER AFTER INSERT' AS Step,o.OrderID,o.Status,d.Quantity,d.LineAmount,o.Payable
 FROM dbo.SalesOrder o JOIN dbo.OrderItem d ON o.OrderID=d.OrderID WHERE o.OrderID=990;
 UPDATE dbo.OrderItem SET Quantity=2 WHERE OrderID=990;
 UPDATE dbo.SalesOrder SET GoodsAmount=24 WHERE OrderID=990;
 IF (SELECT Payable FROM dbo.SalesOrder WHERE OrderID=990)<>24 THROW 51008,'Order update failed',1;
 SELECT 'ORDER AFTER UPDATE' AS Step,o.OrderID,d.Quantity,d.LineAmount,o.Payable
 FROM dbo.SalesOrder o JOIN dbo.OrderItem d ON o.OrderID=d.OrderID WHERE o.OrderID=990;
 -- Child first, parent second; rollback alone is not a DELETE demonstration.
 DELETE dbo.OrderItem WHERE OrderID=990;
 DELETE dbo.SalesOrder WHERE OrderID=990;
 IF EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=990) OR EXISTS(SELECT 1 FROM dbo.OrderItem WHERE OrderID=990)
 THROW 51009,'Order delete failed',1;
 SELECT 'ORDER AFTER DELETE' AS Step,COUNT(*) AS DemoRows FROM dbo.SalesOrder WHERE OrderID=990;
 ROLLBACK;
 PRINT 'PASS: order and detail INSERT SELECT UPDATE DELETE, rolled back';
END TRY
BEGIN CATCH
 IF @@TRANCOUNT>0 ROLLBACK;
 THROW;
END CATCH;

-- One fully worked, serialized course demonstration: member 2 purchases milk tea,
-- self-pickup, external payment, no coupon. Not a production payment API.
BEGIN TRY
 BEGIN TRANSACTION;
 INSERT dbo.SalesOrder(OrderID,OrderNo,MemberID,EmployeeID,Channel,Fulfillment,Status,GoodsAmount)
 VALUES(900,'DEMO-CRUD-ORDER',2,2,'ONLINE','PICKUP','PENDING',18);
 INSERT dbo.OrderItem(OrderID,LineNumber,ProductID,ProductName,CupSize,Quantity,UnitPrice,Sugar,Temperature)
 SELECT 900,1,ProductID,ProductName,CupSize,1,Price,N'半糖',N'热' FROM dbo.Product WHERE ProductID=3 AND IsActive=1;
 DECLARE @need TABLE(IngredientID int PRIMARY KEY,Quantity decimal(12,3));
 INSERT @need SELECT IngredientID,Quantity FROM dbo.Recipe WHERE ProductID=3;
 DECLARE @expected int=(SELECT COUNT(*) FROM @need);
 IF @expected=0 THROW 51003,'Missing recipe',1;
 UPDATE s WITH (UPDLOCK,HOLDLOCK) SET Reserved=Reserved+n.Quantity
 FROM dbo.Stock s JOIN @need n ON s.IngredientID=n.IngredientID
 WHERE s.OnHand-s.Reserved>=n.Quantity;
 IF @@ROWCOUNT<>@expected THROW 51004,'Insufficient stock',1;
 INSERT dbo.StockReservation(ReservationID,OrderID,IngredientID,ReservedQuantity)
 SELECT 900+IngredientID,900,IngredientID,Quantity FROM @need;
 -- Simulated successful external payment.
 INSERT dbo.Payment(PaymentID,OrderID,Kind,Channel,Amount,Status,ReferenceNo)
 VALUES(900,900,'PAY','EXTERNAL',18,'SUCCESS','DEMO-CRUD-PAY');
 UPDATE s SET OnHand=OnHand-n.Quantity,Reserved=Reserved-n.Quantity
 FROM dbo.Stock s JOIN @need n ON s.IngredientID=n.IngredientID;
 INSERT dbo.StockMovement(MovementID,IngredientID,Kind,Delta,OrderID,EmployeeID,Note)
 SELECT 900+IngredientID,IngredientID,'SALE',-Quantity,900,2,N'交易演示标准耗料' FROM @need;
 UPDATE dbo.StockReservation SET Status='CONSUMED',ReleasedAt=SYSDATETIME() WHERE OrderID=900;
 UPDATE dbo.SalesOrder SET Status='MAKING' WHERE OrderID=900;
 UPDATE dbo.SalesOrder SET Status='READY' WHERE OrderID=900;
 UPDATE dbo.SalesOrder SET Status='COMPLETED',CompletedAt=SYSDATETIME() WHERE OrderID=900;
 UPDATE dbo.Member SET Points=Points+18 WHERE MemberID=2;
 INSERT dbo.PointLedger(PointID,MemberID,OrderID,ExchangeID,Kind,Delta) VALUES(900,2,900,NULL,'EARN',18);
 IF (SELECT Payable FROM dbo.SalesOrder WHERE OrderID=900)<>18 THROW 51005,'Order total mismatch',1;
 SELECT * FROM dbo.v_OrderSummary WHERE OrderID=900;
 ROLLBACK;
 PRINT 'PASS: complete order / stock / payment / points flow, rolled back';
END TRY
BEGIN CATCH
 IF @@TRANCOUNT>0 ROLLBACK;
 THROW;
END CATCH;
GO


