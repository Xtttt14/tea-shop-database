WITH CompletedOrders AS (
    SELECT OrderID, Payable
    FROM dbo.SalesOrder
    WHERE Status = 'COMPLETED'
      AND CompletedAt >= CAST('2026-09-09' AS datetime2(0))
      AND CompletedAt < CAST('2026-09-11' AS datetime2(0))
), AvgPayable AS (
    SELECT AVG(Payable) AS AvgValue
    FROM CompletedOrders
)
SELECT c.OrderID, c.Payable
FROM CompletedOrders AS c
CROSS JOIN AvgPayable AS a
WHERE c.Payable > a.AvgValue
ORDER BY c.OrderID ASC;