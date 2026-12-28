SELECT s.IngredientID, i.IngredientName, i.Unit, s.OnHand - s.Reserved AS AvailableQuantity
FROM dbo.Stock AS s
JOIN dbo.Ingredient AS i ON i.IngredientID = s.IngredientID
ORDER BY s.IngredientID ASC;