SELECT COALESCE(SUM(o.Payable), 0) AS TotalRevenue
FROM dbo.SalesOrder AS o
WHERE o.Status = 'COMPLETED'
  AND o.CompletedAt >= CAST('2026-09-09' AS datetime2(0))
  AND o.CompletedAt < CAST('2026-09-11' AS datetime2(0))
  AND EXISTS (
      SELECT 1
      FROM dbo.OrderItem AS oi
      WHERE oi.OrderID = o.OrderID
        AND oi.ProductID = 1
  );