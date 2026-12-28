WITH Dates AS (
    SELECT CAST('2026-09-09' AS date) AS SaleDate
    UNION ALL
    SELECT DATEADD(day, 1, SaleDate)
    FROM Dates
    WHERE SaleDate < CAST('2026-09-11' AS date)
), DailySales AS (
    SELECT CAST(o.CompletedAt AS date) AS SaleDate, oi.ProductID, SUM(CAST(oi.Quantity AS bigint)) AS Cups
    FROM dbo.SalesOrder AS o
    JOIN dbo.OrderItem AS oi ON oi.OrderID = o.OrderID
    WHERE o.Status = 'COMPLETED'
      AND o.CompletedAt >= CAST('2026-09-09' AS datetime2(0))
      AND o.CompletedAt < CAST('2026-09-12' AS datetime2(0))
    GROUP BY CAST(o.CompletedAt AS date), oi.ProductID
), ProductDates AS (
    SELECT p.ProductID, d.SaleDate
    FROM dbo.Product AS p
    CROSS JOIN Dates AS d
    WHERE p.IsActive = 1
)
SELECT pd.ProductID, pd.SaleDate, COALESCE(ds.Cups, 0) AS DailyCups,
       SUM(COALESCE(ds.Cups, 0)) OVER (PARTITION BY pd.ProductID ORDER BY pd.SaleDate ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS CumulativeCups
FROM ProductDates AS pd
LEFT JOIN DailySales AS ds ON ds.ProductID = pd.ProductID AND ds.SaleDate = pd.SaleDate
ORDER BY pd.ProductID ASC, pd.SaleDate ASC;