SELECT i.IngredientID, i.Unit, SUM(CAST(oi.Quantity AS bigint) * r.Quantity) AS TheoreticalConsumption
FROM dbo.SalesOrder AS o
JOIN dbo.OrderItem AS oi ON oi.OrderID = o.OrderID
JOIN dbo.Recipe AS r ON r.ProductID = oi.ProductID
JOIN dbo.Ingredient AS i ON i.IngredientID = r.IngredientID
WHERE o.Status = 'COMPLETED'
  AND o.CompletedAt >= CAST('2026-09-09' AS datetime2(0))
  AND o.CompletedAt < CAST('2026-09-11' AS datetime2(0))
GROUP BY i.IngredientID, i.Unit
ORDER BY i.IngredientID ASC;