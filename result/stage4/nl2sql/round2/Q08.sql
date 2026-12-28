SELECT p.ProductID, p.ProductName
FROM dbo.Product AS p
WHERE p.IsActive = 1
  AND NOT EXISTS (
      SELECT 1
      FROM dbo.OrderItem AS oi
      JOIN dbo.SalesOrder AS o ON o.OrderID = oi.OrderID
      WHERE oi.ProductID = p.ProductID
        AND o.Status = 'COMPLETED'
        AND o.CompletedAt >= CAST('2026-09-09' AS datetime2(0))
        AND o.CompletedAt < CAST('2026-09-11' AS datetime2(0))
  )
ORDER BY p.ProductID ASC;