-- Deploy as its own batch. Do not join individual recipe lines to sales:
-- doing so would count each cup once per ingredient.
CREATE OR ALTER VIEW app.FeatureDataset AS
WITH Sales AS (
 SELECT CONVERT(date,o.CompletedAt) AS SalesDate,i.ProductID,
        SUM(CONVERT(bigint,i.Quantity)) AS SalesQuantity
 FROM dbo.SalesOrder o JOIN dbo.OrderItem i ON i.OrderID=o.OrderID
 WHERE o.Status='COMPLETED'
   AND o.CompletedAt >= (SELECT MIN(SalesDate) FROM app.SalesCalendar)
   AND o.CompletedAt < DATEADD(day,1,(SELECT MAX(SalesDate) FROM app.SalesCalendar))
 GROUP BY CONVERT(date,o.CompletedAt),i.ProductID
), Products AS (
 SELECT p.ProductID,p.ProductCode,p.ProductName,p.CupSize
 FROM dbo.Product p
 WHERE p.IsActive=1 AND EXISTS(SELECT 1 FROM dbo.Recipe r WHERE r.ProductID=p.ProductID)
 AND NOT EXISTS(SELECT 1 FROM dbo.Recipe r LEFT JOIN dbo.Stock s ON r.IngredientID=s.IngredientID
                WHERE r.ProductID=p.ProductID AND s.IngredientID IS NULL)
)
SELECT c.SalesDate,p.ProductID,p.ProductCode,p.ProductName,p.CupSize,c.DayOfWeek,
 CONVERT(int,c.IsWeekend) AS IsWeekend, CONVERT(int,c.IsHoliday) AS IsHoliday,
 CONVERT(int,c.IsMakeupWorkday) AS IsMakeupWorkday,
 COALESCE(s.SalesQuantity,0) AS SalesQuantity,c.Split
FROM app.SalesCalendar c CROSS JOIN Products p
LEFT JOIN Sales s ON s.SalesDate=c.SalesDate AND s.ProductID=p.ProductID;
