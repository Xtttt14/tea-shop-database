SELECT p.ProductID, COALESCE(SUM(CASE WHEN i.IngredientName = N'牛奶' THEN r.Quantity * 10 ELSE 0 END), 0) AS MilkQuantity
FROM dbo.Product AS p
LEFT JOIN dbo.Recipe AS r ON r.ProductID = p.ProductID
LEFT JOIN dbo.Ingredient AS i ON i.IngredientID = r.IngredientID
WHERE p.IsActive = 1
GROUP BY p.ProductID
ORDER BY p.ProductID ASC;