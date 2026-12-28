-- Read-only evidence in the experiment database. Quantities are per ingredient.
SELECT RunID,ForecastDate,Status,FinishedAt,ErrorMessage FROM app.prediction_run ORDER BY RunID;
SELECT a.AttemptID,a.BusinessDate,a.RunID,a.RestockID,a.Status,a.ExecutedAt,a.Reason
FROM app.restock_attempt a ORDER BY a.AttemptID;
SELECT * FROM app.ForecastTrace ORDER BY AttemptID,IngredientID;
-- An ingredient can serve multiple products. Aggregate actual receipts only from the previous result set.
SELECT a.RunID,a.RestockID,p.ProductName,p.CupSize,r.RawPrediction,r.PlannedCups,
 i.IngredientName,i.Unit,m.PerCup,m.RequiredQty
FROM app.restock_attempt a JOIN app.prediction_material m ON m.RunID=a.RunID
JOIN app.prediction_result r ON r.RunID=m.RunID AND r.ProductID=m.ProductID
JOIN dbo.Product p ON p.ProductID=m.ProductID JOIN dbo.Ingredient i ON i.IngredientID=m.IngredientID
WHERE a.Status='RECEIVED' ORDER BY a.AttemptID,m.IngredientID,m.ProductID;
SELECT d.RestockID,d.Status,d.ReceivedAt,l.IngredientID,l.Quantity,m.MovementID,m.Delta,m.CreatedAt
FROM app.restock_attempt a JOIN app.Restock d ON d.RestockID=a.RestockID
JOIN app.RestockLine l ON l.RestockID=d.RestockID JOIN dbo.StockMovement m ON m.IngredientID=l.IngredientID
AND m.Kind='INBOUND' AND m.Note=CONCAT(N'补货单 ',d.RestockID,N' ',d.Note)
ORDER BY d.RestockID,l.IngredientID;
