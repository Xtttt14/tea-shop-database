SELECT oi.ProductID, SUM(CAST(oi.Quantity AS bigint)) AS SalesQuantity, COUNT(DISTINCT o.OrderID) AS OrderCount
FROM dbo.SalesOrder AS o
JOIN dbo.OrderItem AS oi ON oi.OrderID = o.OrderID
WHERE o.Status = 'COMPLETED'
  AND o.CompletedAt >= CAST('2026-09-09' AS datetime2(0))
  AND o.CompletedAt < CAST('2026-09-11' AS datetime2(0))
GROUP BY oi.ProductID
ORDER BY oi.ProductID ASC;