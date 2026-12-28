WITH DailySales AS (
    SELECT CAST(o.CompletedAt AS date) AS SaleDate, oi.ProductID, SUM(CAST(oi.Quantity AS bigint)) AS Cups
    FROM dbo.SalesOrder AS o
    JOIN dbo.OrderItem AS oi ON oi.OrderID = o.OrderID
    WHERE o.Status = 'COMPLETED'
      AND o.CompletedAt >= CAST('2026-09-09' AS datetime2(0))
      AND o.CompletedAt < CAST('2026-09-11' AS datetime2(0))
    GROUP BY CAST(o.CompletedAt AS date), oi.ProductID
), Ranked AS (
    SELECT SaleDate, ProductID, Cups,
           RANK() OVER (PARTITION BY SaleDate ORDER BY Cups DESC) AS rnk
    FROM DailySales
)
SELECT SaleDate, ProductID, Cups
FROM Ranked
WHERE rnk = 1
ORDER BY SaleDate ASC, ProductID ASC;