-- Run in the Week 15 experiment database. Read only.
DECLARE @target date='20261228', @run int;
SELECT RunID,StartedAt,FinishedAt,ForecastDate,Status,ErrorMessage,ModelName,DataVersion
FROM app.prediction_run ORDER BY RunID DESC;
SELECT TOP(1) @run=RunID FROM app.prediction_run
WHERE Status='SUCCESS' AND ForecastDate=@target ORDER BY FinishedAt DESC,RunID DESC;
IF @run IS NULL THROW 57602,'No successful forecast for this date',1;

SELECT * FROM app.FeatureDataset ORDER BY SalesDate,ProductID;
SELECT t.SalesDate,p.ProductCode,t.Actual,t.RawPrediction,t.Predicted,
       ABS(t.Predicted-t.Actual) AS AbsoluteError
FROM app.prediction_test t JOIN dbo.Product p ON t.ProductID=p.ProductID
WHERE t.RunID=@run ORDER BY t.SalesDate,t.ProductID;
SELECT p.ProductName,p.CupSize,r.* FROM app.prediction_result r
JOIN dbo.Product p ON p.ProductID=r.ProductID WHERE RunID=@run ORDER BY r.ProductID;
SELECT m.RunID,m.ProductID,p.ProductCode,i.IngredientName,i.Unit,r.PlannedCups,m.PerCup,m.RequiredQty
FROM app.prediction_material m JOIN app.prediction_result r ON r.RunID=m.RunID AND r.ProductID=m.ProductID
JOIN dbo.Ingredient i ON m.IngredientID=i.IngredientID JOIN dbo.Product p ON p.ProductID=m.ProductID
WHERE m.RunID=@run ORDER BY m.IngredientID,m.ProductID;
SELECT s.RunID,i.IngredientName,i.Unit,s.Demand,s.OnHand,s.Reserved,
       s.OnHand-s.Reserved AS Available,s.SafetyStock,s.SuggestedQty
FROM app.restock_suggestion s JOIN dbo.Ingredient i ON i.IngredientID=s.IngredientID
WHERE s.RunID=@run ORDER BY s.IngredientID;
