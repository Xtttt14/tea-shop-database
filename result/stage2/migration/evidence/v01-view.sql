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
CREATE OR ALTER VIEW dbo.v_Menu AS
 SELECT ProductID, ProductCode, ProductName, CupSize, Price FROM dbo.Product WHERE IsActive=1;
GO
CREATE OR ALTER VIEW dbo.v_StockAvailable AS
 SELECT i.IngredientID,i.IngredientName,i.Unit,s.OnHand,s.Reserved,s.OnHand-s.Reserved AS Available
 FROM dbo.Ingredient i JOIN dbo.Stock s ON i.IngredientID=s.IngredientID;
GO
CREATE OR ALTER VIEW dbo.v_MakingQueue AS
 SELECT o.OrderID,o.OrderNo,o.Status,o.Fulfillment,d.LineNumber,d.ProductName,d.CupSize,d.Quantity,d.Sugar,d.Temperature
 FROM dbo.SalesOrder o JOIN dbo.OrderItem d ON o.OrderID=d.OrderID
 WHERE o.Status IN ('PAID','MAKING','READY');
GO
CREATE OR ALTER VIEW dbo.v_DailySales AS
 SELECT CONVERT(date,CompletedAt) AS SalesDate,COUNT_BIG(*) AS OrderCount,
 SUM(GoodsAmount) AS GoodsTotal,SUM(DiscountAmount) AS DiscountTotal,
 SUM(DeliveryFee) AS DeliveryTotal,SUM(Payable) AS ReceiptTotal
 FROM dbo.SalesOrder WHERE Status='COMPLETED' GROUP BY CONVERT(date,CompletedAt);
GO
CREATE OR ALTER VIEW dbo.v_ProductSales AS
 SELECT p.ProductID,p.ProductName,p.CupSize,SUM(d.Quantity) AS Cups,SUM(d.LineAmount) AS GrossSales
 FROM dbo.Product p JOIN dbo.OrderItem d ON p.ProductID=d.ProductID
 JOIN dbo.SalesOrder o ON d.OrderID=o.OrderID WHERE o.Status='COMPLETED'
 GROUP BY p.ProductID,p.ProductName,p.CupSize;
GO
CREATE OR ALTER VIEW dbo.v_OrderSummary AS
 SELECT o.OrderID,o.OrderNo,o.Channel,o.Fulfillment,o.Status,o.GoodsAmount,o.DiscountAmount,o.DeliveryFee,o.Payable
 FROM dbo.SalesOrder o;
GO
-- One row per order line; names/prices are historical snapshots, SKU is current identity.
CREATE OR ALTER VIEW dbo.v_OrderDetail AS
 SELECT o.OrderID,o.OrderNo,d.LineNumber,p.ProductCode,d.ProductName,d.CupSize,
 d.Quantity,d.UnitPrice,d.LineAmount,COALESCE(m.DisplayName,N'非会员') AS Customer,
 o.Status,o.Payable
 FROM dbo.SalesOrder o JOIN dbo.OrderItem d ON o.OrderID=d.OrderID
 JOIN dbo.Product p ON p.ProductID=d.ProductID
 LEFT JOIN dbo.Member m ON m.MemberID=o.MemberID;
GO
-- Course identity mapping: demo_customer_<MemberID>, demo_rider_<EmployeeID>.
-- Ordinary users cannot impersonate another user or rename themselves.
CREATE OR ALTER VIEW dbo.v_MyOrders AS
 SELECT OrderID,OrderNo,MemberID,Channel,Fulfillment,Status,Payable
 FROM dbo.SalesOrder WHERE USER_NAME()=CONCAT(N'demo_customer_',MemberID) AND MemberID IS NOT NULL;
GO
CREATE OR ALTER VIEW dbo.v_MyWallet AS
 SELECT MemberID,DisplayName,Balance,Points FROM dbo.Member
 WHERE USER_NAME()=CONCAT(N'demo_customer_',MemberID);
GO
CREATE OR ALTER VIEW dbo.v_MyDelivery AS
 SELECT OrderID,RiderID,Recipient,Phone,Address,Status,PickedAt,DeliveredAt
 FROM dbo.Delivery WHERE RiderID IS NOT NULL AND USER_NAME()=CONCAT(N'demo_rider_',RiderID);
GO
SET NOCOUNT ON;
SELECT * FROM dbo.v_OrderDetail ORDER BY OrderID,LineNumber;
SELECT * FROM dbo.v_DailySales ORDER BY SalesDate;
SELECT * FROM dbo.v_ProductSales ORDER BY ProductID;
SELECT * FROM dbo.v_StockAvailable ORDER BY IngredientID;
IF (SELECT COUNT(*) FROM dbo.v_OrderDetail)<>(SELECT COUNT(*) FROM dbo.OrderItem)
 THROW 51510,'Order detail view row count mismatch',1;
IF COALESCE((SELECT SUM(ReceiptTotal) FROM dbo.v_DailySales),-1)<>104.20
 THROW 51511,'Sales view total mismatch',1;
IF COALESCE((SELECT SUM(Cups) FROM dbo.v_ProductSales),-1)<>7
 THROW 51512,'Product sales view mismatch',1;
IF EXISTS(SELECT 1 FROM dbo.v_StockAvailable WHERE Available<>OnHand-Reserved OR Available<0)
 THROW 51513,'Stock view mismatch',1;
PRINT 'PASS: order detail / daily sales / product sales / stock views';
GO


