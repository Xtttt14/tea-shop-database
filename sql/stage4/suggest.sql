-- Preserve each product's recipe before aggregating demand for shared ingredients.
SET NOCOUNT ON;
DECLARE @run int=?;
INSERT app.prediction_material(RunID,ProductID,IngredientID,PerCup,RequiredQty)
SELECT p.RunID,p.ProductID,r.IngredientID,r.Quantity,p.PlannedCups*r.Quantity
FROM app.prediction_result p JOIN dbo.Recipe r ON r.ProductID=p.ProductID
WHERE p.RunID=@run;

WITH demand AS (
 SELECT IngredientID,CAST(SUM(RequiredQty) AS decimal(18,3)) AS Qty
 FROM app.prediction_material WHERE RunID=@run GROUP BY IngredientID
)
INSERT app.restock_suggestion(RunID,IngredientID,Demand,OnHand,Reserved,SafetyStock,SuggestedQty)
SELECT @run,d.IngredientID,d.Qty,s.OnHand,s.Reserved,v.Safety,
 CASE WHEN d.Qty+v.Safety>s.OnHand-s.Reserved
 THEN CEILING(d.Qty+v.Safety-s.OnHand+s.Reserved) ELSE 0 END
FROM demand d JOIN dbo.Stock s ON s.IngredientID=d.IngredientID
JOIN app.IngredientPolicy p ON p.IngredientID=d.IngredientID
CROSS APPLY (SELECT CAST(CEILING(p.Target*0.20) AS decimal(12,3)) Safety) v;

IF (SELECT COUNT(*) FROM app.prediction_result WHERE RunID=@run)<>9
 OR (SELECT COUNT(*) FROM app.prediction_test WHERE RunID=@run)<>162
 OR (SELECT COUNT(*) FROM app.restock_suggestion WHERE RunID=@run)<>9
 OR EXISTS (SELECT 1 FROM app.prediction_material m LEFT JOIN app.restock_suggestion s
  ON s.RunID=m.RunID AND s.IngredientID=m.IngredientID
  WHERE m.RunID=@run AND s.IngredientID IS NULL)
 THROW 57601,'Incomplete prediction or material coverage',1;
