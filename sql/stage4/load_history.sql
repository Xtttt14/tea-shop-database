-- For a newly initialized TeaShopTest_W15_* only. Caller owns the transaction.
SET NOCOUNT ON;
SET XACT_ABORT ON;
IF DB_NAME() NOT LIKE 'TeaShopTest[_]W15[_]%' OR @@TRANCOUNT=0
 THROW 57500,'Week 15 requires a dedicated test database and transaction',1;
IF EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE CreatedAt>='20260929')
 THROW 57501,'Unexpected sales in simulation period',1;

CREATE TABLE app.SalesCalendar(
 SalesDate date PRIMARY KEY, DayOfWeek tinyint NOT NULL CHECK(DayOfWeek BETWEEN 1 AND 7),
 IsWeekend bit NOT NULL, IsHoliday bit NOT NULL, IsMakeupWorkday bit NOT NULL,
 Split varchar(5) NOT NULL CHECK(Split IN ('train','test'))
);
INSERT app.SalesCalendar
SELECT * FROM OPENJSON(?) WITH (
 d date, dow tinyint, weekend bit, holiday bit, makeup bit, part varchar(5)
);

-- Resolve business identifiers using the existing sequences, not the row numbers in JSON.
SELECT NEXT VALUE FOR app.SeqSalesOrder OVER(ORDER BY CONVERT(int,j.[key])) AS OrderID,
 CONVERT(datetime2(0),JSON_VALUE(j.value,'$.time')) AS CreatedAt,
 CONVERT(bit,JSON_VALUE(j.value,'$.cancel')) AS Cancelled,
 JSON_QUERY(j.value,'$.items') AS Items
INTO #orders FROM OPENJSON(?) j;
CREATE UNIQUE CLUSTERED INDEX IX_orders ON #orders(OrderID);
SELECT o.OrderID,CONVERT(int,j.[key])+1 AS LineNumber,p.ProductID,p.ProductName,p.CupSize,
 CONVERT(int,JSON_VALUE(j.value,'$[1]')) AS Qty,p.Price
INTO #lines FROM #orders o CROSS APPLY OPENJSON(o.Items) j
JOIN dbo.Product p ON p.ProductID=CONVERT(int,JSON_VALUE(j.value,'$[0]'));

INSERT dbo.SalesOrder(OrderID,OrderNo,EmployeeID,Channel,Fulfillment,Status,CreatedAt,GoodsAmount)
SELECT o.OrderID,CONCAT('W15-',o.OrderID),2,'COUNTER','PICKUP',
 IIF(o.Cancelled=1,'CANCELLED','READY'),o.CreatedAt,SUM(l.Qty*l.Price)
FROM #orders o JOIN #lines l ON l.OrderID=o.OrderID GROUP BY o.OrderID,o.Cancelled,o.CreatedAt;
INSERT dbo.OrderItem(OrderID,LineNumber,ProductID,ProductName,CupSize,Quantity,UnitPrice,Sugar,Temperature)
SELECT OrderID,LineNumber,ProductID,ProductName,CupSize,Qty,Price,N'半糖',N'常温' FROM #lines;
INSERT dbo.Payment(PaymentID,OrderID,Kind,Channel,Amount,Status,ReferenceNo,CreatedAt)
SELECT NEXT VALUE FOR app.SeqPayment,o.OrderID,'PAY','CASH',o.Payable,'SUCCESS',
 CONCAT('W15-CASH-',o.OrderID),DATEADD(minute,1,o.CreatedAt)
FROM dbo.SalesOrder o JOIN #orders t ON t.OrderID=o.OrderID WHERE t.Cancelled=0;

SELECT o.OrderID,r.IngredientID,SUM(l.Qty*r.Quantity) AS Used,o.CreatedAt
INTO #usage FROM #orders o JOIN #lines l ON l.OrderID=o.OrderID
JOIN dbo.Recipe r ON r.ProductID=l.ProductID WHERE o.Cancelled=0
GROUP BY o.OrderID,r.IngredientID,o.CreatedAt;
INSERT dbo.StockReservation(ReservationID,OrderID,IngredientID,ReservedQuantity,Status,ReservedAt,ReleasedAt)
SELECT NEXT VALUE FOR app.SeqStockReservation,OrderID,IngredientID,Used,'CONSUMED',
 DATEADD(minute,1,CreatedAt),DATEADD(minute,3,CreatedAt) FROM #usage;
INSERT dbo.StockMovement(MovementID,IngredientID,Kind,Delta,OrderID,EmployeeID,Note,CreatedAt)
SELECT NEXT VALUE FOR app.SeqStockMovement,IngredientID,'SALE',-Used,OrderID,3,N'历史模拟耗料',
 DATEADD(minute,3,CreatedAt) FROM #usage;

-- Historical inventory is simulated separately from any future prediction.
CREATE TABLE app.DailyStock(
 StockDate date REFERENCES app.SalesCalendar, IngredientID int REFERENCES dbo.Ingredient,
 Opening decimal(12,3) NOT NULL, Inbound decimal(12,3) NOT NULL, Used decimal(12,3) NOT NULL,
 Closing decimal(12,3) NOT NULL CHECK(Closing>=0), PRIMARY KEY(StockDate,IngredientID),
 CHECK(Opening+Inbound-Used=Closing)
);
SELECT CAST(CreatedAt AS date) AS d,IngredientID,SUM(Used) AS Used
INTO #daily FROM #usage GROUP BY CAST(CreatedAt AS date),IngredientID;
DECLARE @d date=(SELECT MIN(SalesDate) FROM app.SalesCalendar);
WHILE @d<=(SELECT MAX(SalesDate) FROM app.SalesCalendar)
BEGIN
 INSERT app.DailyStock
 SELECT @d,s.IngredientID,s.OnHand,x.Inbound,x.Used,s.OnHand+x.Inbound-x.Used
 FROM dbo.Stock s JOIN app.IngredientPolicy p ON p.IngredientID=s.IngredientID
 LEFT JOIN #daily u ON u.d=@d AND u.IngredientID=s.IngredientID
 CROSS APPLY (SELECT COALESCE(u.Used,0) AS Used,
   CASE WHEN s.OnHand<COALESCE(u.Used,0) THEN CEILING((u.Used-s.OnHand)/p.Target)*p.Target ELSE 0 END AS Inbound) x;
 INSERT dbo.StockMovement(MovementID,IngredientID,Kind,Delta,EmployeeID,Note,CreatedAt)
 SELECT NEXT VALUE FOR app.SeqStockMovement,IngredientID,'INBOUND',Inbound,4,N'历史模拟入库',
 DATEADD(hour,7,CAST(@d AS datetime2)) FROM app.DailyStock WHERE StockDate=@d AND Inbound>0;
 UPDATE s SET OnHand=d.Closing FROM dbo.Stock s JOIN app.DailyStock d
 ON s.IngredientID=d.IngredientID WHERE d.StockDate=@d;
 SET @d=DATEADD(day,1,@d);
END;
-- Keep TR_OrderCompletion active: items, payment, reservation and SALE must agree.
UPDATE o SET Status='COMPLETED',CompletedAt=DATEADD(minute,6,o.CreatedAt)
FROM dbo.SalesOrder o JOIN #orders t ON t.OrderID=o.OrderID WHERE t.Cancelled=0;
