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
SET NOCOUNT ON;
-- Q1: order details, optional member and employee (includes anonymous customers).
SELECT o.OrderNo,COALESCE(m.DisplayName,N'非会员') AS Customer,e.EmployeeName,
 p.ProductCode,d.ProductName,d.CupSize,d.Quantity,d.UnitPrice,d.LineAmount,o.Payable
FROM dbo.SalesOrder o LEFT JOIN dbo.Member m ON o.MemberID=m.MemberID
LEFT JOIN dbo.Employee e ON o.EmployeeID=e.EmployeeID
JOIN dbo.OrderItem d ON o.OrderID=d.OrderID
JOIN dbo.Product p ON d.ProductID=p.ProductID ORDER BY o.OrderID,d.LineNumber;
-- Q2: delivery recipient / rider / delivery state.
SELECT o.OrderNo,r.EmployeeName AS Rider,d.Status,d.PickedAt,d.DeliveredAt
FROM dbo.Delivery d JOIN dbo.SalesOrder o ON d.OrderID=o.OrderID
LEFT JOIN dbo.Employee r ON d.RiderID=r.EmployeeID;
-- Q3: available coupons at a fixed reproducible demo time (expires exclusive).
DECLARE @asOf datetime2(0)='2026-09-09T09:00:00';
SELECT m.MemberCode,c.CouponName,c.MinimumAmount,c.DiscountAmount
FROM dbo.MemberCoupon mc JOIN dbo.Member m ON mc.MemberID=m.MemberID
JOIN dbo.Coupon c ON mc.CouponID=c.CouponID
WHERE mc.Status='AVAILABLE' AND @asOf>=c.StartsAt AND @asOf<c.ExpiresAt;
-- Q4: aggregate receipts once per order, never multiply totals by detail joins.
SELECT * FROM dbo.v_DailySales;
SELECT * FROM dbo.v_ProductSales ORDER BY ProductID;
-- Q5: ledger reconciliation; all differences must be zero.
SELECT m.MemberCode,m.Balance,COALESCE(w.Total,0) AS LedgerBalance,m.Balance-COALESCE(w.Total,0) AS Difference
FROM dbo.Member m LEFT JOIN (SELECT MemberID,SUM(Delta) Total FROM dbo.WalletLedger GROUP BY MemberID) w ON w.MemberID=m.MemberID;
SELECT s.IngredientID,s.OnHand,COALESCE(t.Total,0) AS LedgerStock,s.OnHand-COALESCE(t.Total,0) AS Difference
FROM dbo.Stock s LEFT JOIN(SELECT IngredientID,SUM(Delta) Total FROM dbo.StockMovement GROUP BY IngredientID)t ON t.IngredientID=s.IngredientID;
-- Q6: low-stock candidates, not automatic purchase orders.
SELECT * FROM dbo.v_StockAvailable WHERE Available < CASE WHEN Unit=N'套' THEN 100 ELSE 1000 END;
-- Q7: Which products sold at least two cups? INNER JOIN excludes never-sold products.
-- Expected: ProductID 1 = 4 cups / 48 yuan, ProductID 3 = 2 cups / 36 yuan.
SELECT p.ProductID,p.ProductCode,SUM(d.Quantity) AS Cups,SUM(d.LineAmount) AS GrossSales
FROM dbo.Product p INNER JOIN dbo.OrderItem d ON p.ProductID=d.ProductID
INNER JOIN dbo.SalesOrder o ON o.OrderID=d.OrderID
WHERE o.Status='COMPLETED'
GROUP BY p.ProductID,p.ProductCode
HAVING SUM(d.Quantity)>=2
ORDER BY Cups DESC,p.ProductID;
-- Q8: Which members spent at least 30 yuan on drinks (excluding delivery fees)?
-- Aggregate order headers, not an order-detail join: avoid counting headers twice.
-- Expected M001: 3 orders / 45 yuan; M002: 2 orders / 34.20 yuan.
SELECT m.MemberCode,COUNT(*) AS CompletedOrders,SUM(o.GoodsAmount-o.DiscountAmount) AS DrinkSpend
FROM dbo.Member m JOIN dbo.SalesOrder o ON m.MemberID=o.MemberID
WHERE o.Status='COMPLETED'
GROUP BY m.MemberCode HAVING SUM(o.GoodsAmount-o.DiscountAmount)>=30
ORDER BY m.MemberCode;
-- Q9: Which completed orders exceed the average receipt? Scalar subquery.
-- Average=104.20/6; expected DEMO-001 (24) and DEMO-006 (21).
SELECT OrderNo,Payable FROM dbo.SalesOrder
WHERE Status='COMPLETED' AND Payable>(SELECT AVG(Payable) FROM dbo.SalesOrder WHERE Status='COMPLETED')
ORDER BY OrderID;
-- Q10: Which members have no successful recharge? Correlated NOT EXISTS.
-- Expected M002: FAILED and VERIFYING requests do not count as successful recharge.
SELECT m.MemberCode FROM dbo.Member m
WHERE NOT EXISTS(SELECT 1 FROM dbo.RechargeRecord r WHERE r.MemberID=m.MemberID AND r.Status='SUCCESS')
ORDER BY m.MemberID;
-- Q11: Show why LEFT JOIN is necessary to retain anonymous counter orders.
SELECT 'LEFT JOIN retains anonymous orders' AS Meaning,COUNT(*) AS OrderCount
FROM dbo.SalesOrder o LEFT JOIN dbo.Member m ON o.MemberID=m.MemberID;
SELECT 'INNER JOIN includes members only' AS Meaning,COUNT(*) AS OrderCount
FROM dbo.SalesOrder o INNER JOIN dbo.Member m ON o.MemberID=m.MemberID;
IF (SELECT COUNT(*) FROM dbo.SalesOrder o LEFT JOIN dbo.Member m ON o.MemberID=m.MemberID)<>6
 THROW 51500,'LEFT JOIN count mismatch',1;
IF (SELECT COUNT(*) FROM dbo.SalesOrder o INNER JOIN dbo.Member m ON o.MemberID=m.MemberID)<>5
 THROW 51501,'INNER JOIN count mismatch',1;
IF (SELECT COUNT(*) FROM (SELECT d.ProductID FROM dbo.OrderItem d JOIN dbo.SalesOrder o ON o.OrderID=d.OrderID
 WHERE o.Status='COMPLETED' GROUP BY d.ProductID HAVING SUM(d.Quantity)>=2)x)<>2
 THROW 51502,'HAVING result mismatch',1;
IF (SELECT COUNT(*) FROM dbo.SalesOrder WHERE Status='COMPLETED' AND Payable>
 (SELECT AVG(Payable) FROM dbo.SalesOrder WHERE Status='COMPLETED'))<>2
 THROW 51503,'Scalar subquery result mismatch',1;
IF NOT EXISTS(SELECT 1 FROM dbo.Member m WHERE MemberID=2 AND NOT EXISTS
 (SELECT 1 FROM dbo.RechargeRecord r WHERE r.MemberID=m.MemberID AND r.Status='SUCCESS'))
 THROW 51504,'Correlated subquery result mismatch',1;
PRINT 'PASS: business queries / INNER LEFT JOIN / GROUP BY HAVING / subqueries';
GO


