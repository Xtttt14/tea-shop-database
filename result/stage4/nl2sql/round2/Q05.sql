WITH Dates AS (
    SELECT CAST('2026-09-09' AS date) AS OrderDate
    UNION ALL
    SELECT DATEADD(day, 1, OrderDate)
    FROM Dates
    WHERE OrderDate < CAST('2026-09-10' AS date)
)
SELECT d.OrderDate, COUNT(o.OrderID) AS OrderCount, COALESCE(SUM(o.Payable), 0) AS Revenue
FROM Dates AS d
LEFT JOIN dbo.SalesOrder AS o
    ON o.Status = 'COMPLETED'
    AND o.CompletedAt >= CAST(d.OrderDate AS datetime2(0))
    AND o.CompletedAt < DATEADD(day, 1, CAST(d.OrderDate AS datetime2(0)))
GROUP BY d.OrderDate
ORDER BY d.OrderDate ASC;