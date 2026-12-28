-- 独立核对用。每题在相同测试样本上运行，不传给模型。
SELECT ProductID,ProductName,CupSize,Price FROM dbo.Product
WHERE IsActive=1 AND Price>=16 ORDER BY Price DESC,ProductID
GO
SELECT TOP (2) MemberID,DisplayName,Points FROM dbo.Member ORDER BY Points DESC,MemberID
GO
SELECT i.IngredientID,i.IngredientName,i.Unit,s.OnHand-s.Reserved
FROM dbo.Ingredient i JOIN dbo.Stock s ON i.IngredientID=s.IngredientID ORDER BY 1
GO
SELECT p.ProductID,COALESCE(SUM(CASE WHEN i.IngredientName=N'牛奶' THEN r.Quantity*10 END),0)
FROM dbo.Product p LEFT JOIN dbo.Recipe r ON r.ProductID=p.ProductID
LEFT JOIN dbo.Ingredient i ON i.IngredientID=r.IngredientID
WHERE p.IsActive=1 GROUP BY p.ProductID ORDER BY 1
GO
SELECT CAST(CompletedAt AS date),COUNT(*),SUM(Payable) FROM dbo.SalesOrder
WHERE Status='COMPLETED' AND CompletedAt>='20260909' AND CompletedAt<'20260911'
GROUP BY CAST(CompletedAt AS date) ORDER BY 1
GO
SELECT Channel,ROUND(AVG(Payable),2) FROM dbo.SalesOrder
WHERE Status='COMPLETED' AND CompletedAt>='20260909' AND CompletedAt<'20260911'
GROUP BY Channel ORDER BY 1
GO
SELECT i.ProductID,SUM(i.Quantity),COUNT(DISTINCT i.OrderID)
FROM dbo.OrderItem i JOIN dbo.SalesOrder o ON o.OrderID=i.OrderID
WHERE o.Status='COMPLETED' AND o.CompletedAt>='20260909' AND o.CompletedAt<'20260911'
GROUP BY i.ProductID ORDER BY 1
GO
SELECT p.ProductID,p.ProductName FROM dbo.Product p WHERE p.IsActive=1 AND NOT EXISTS
(SELECT 1 FROM dbo.OrderItem i JOIN dbo.SalesOrder o ON o.OrderID=i.OrderID
 WHERE i.ProductID=p.ProductID AND o.Status='COMPLETED' AND o.CompletedAt>='20260909' AND o.CompletedAt<'20260911')
ORDER BY 1
GO
SELECT m.MemberID,COUNT(o.OrderID),COALESCE(SUM(o.Payable),0)
FROM dbo.Member m LEFT JOIN dbo.SalesOrder o ON m.MemberID=o.MemberID
AND o.Status='COMPLETED' AND o.CompletedAt>='20260909' AND o.CompletedAt<'20260911'
GROUP BY m.MemberID ORDER BY 1
GO
WITH t AS (SELECT OrderID,Payable,AVG(Payable) OVER() AS MeanValue FROM dbo.SalesOrder
WHERE Status='COMPLETED' AND CompletedAt>='20260909' AND CompletedAt<'20260911')
SELECT OrderID,Payable FROM t WHERE Payable>MeanValue ORDER BY 1
GO
SELECT SUM(o.Payable) FROM dbo.SalesOrder o
WHERE Status='COMPLETED' AND CompletedAt>='20260909' AND CompletedAt<'20260911'
AND EXISTS (SELECT 1 FROM dbo.OrderItem i WHERE i.OrderID=o.OrderID AND i.ProductID=1)
GO
SELECT r.IngredientID,g.Unit,SUM(r.Quantity*i.Quantity) FROM dbo.SalesOrder o
JOIN dbo.OrderItem i ON i.OrderID=o.OrderID JOIN dbo.Recipe r ON r.ProductID=i.ProductID
JOIN dbo.Ingredient g ON g.IngredientID=r.IngredientID
WHERE o.Status='COMPLETED' AND o.CompletedAt>='20260909' AND o.CompletedAt<'20260911'
GROUP BY r.IngredientID,g.Unit ORDER BY 1
GO
SELECT m.MemberID,t.OrderID FROM dbo.Member m CROSS APPLY
(SELECT TOP(1) o.OrderID FROM dbo.SalesOrder o WHERE o.MemberID=m.MemberID
AND o.Status='COMPLETED' AND o.CompletedAt>='20260909' AND o.CompletedAt<'20260911'
ORDER BY o.CompletedAt DESC,o.OrderID DESC) t ORDER BY 1
GO
WITH t AS (SELECT CAST(o.CompletedAt AS date) AS d,i.ProductID,SUM(i.Quantity) AS cups
FROM dbo.SalesOrder o JOIN dbo.OrderItem i ON o.OrderID=i.OrderID
WHERE o.Status='COMPLETED' AND o.CompletedAt>='20260909' AND o.CompletedAt<'20260911'
GROUP BY CAST(o.CompletedAt AS date),i.ProductID)
SELECT d,ProductID,cups FROM t a WHERE cups=(SELECT MAX(cups) FROM t b WHERE b.d=a.d) ORDER BY 1,2
GO
WITH t AS (SELECT CAST(o.CompletedAt AS date) AS d,i.ProductID,SUM(i.Quantity) AS cups
FROM dbo.SalesOrder o JOIN dbo.OrderItem i ON o.OrderID=i.OrderID
WHERE o.Status='COMPLETED' AND o.CompletedAt>='20260909' AND o.CompletedAt<'20260912'
GROUP BY CAST(o.CompletedAt AS date),i.ProductID)
SELECT p.ProductID,c.d,COALESCE(t.cups,0),SUM(COALESCE(t.cups,0)) OVER(PARTITION BY p.ProductID ORDER BY c.d)
FROM dbo.Product p CROSS JOIN (VALUES (CAST('20260909' AS date)),(CAST('20260910' AS date)),(CAST('20260911' AS date))) c(d)
LEFT JOIN t ON t.ProductID=p.ProductID AND t.d=c.d WHERE p.IsActive=1 ORDER BY 1,2
