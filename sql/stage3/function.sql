-- Invalid scalar requests return NULL. Invalid ranges return an empty TVF result.
CREATE OR ALTER FUNCTION app.ReorderQuantity(@product int,@targetCups int)
RETURNS int
AS
BEGIN
 DECLARE @available decimal(38,0);
 IF @targetCups IS NULL OR @targetCups<0 RETURN NULL;
 SELECT @available=MIN(FLOOR((s.OnHand-s.Reserved)/r.Quantity))
 FROM dbo.Recipe r JOIN dbo.Stock s ON s.IngredientID=r.IngredientID
 WHERE r.ProductID=@product;
 IF @available IS NULL OR EXISTS(SELECT 1 FROM dbo.Recipe r LEFT JOIN dbo.Stock s ON s.IngredientID=r.IngredientID
  WHERE r.ProductID=@product AND s.IngredientID IS NULL) RETURN NULL;
 RETURN CASE WHEN @available>=@targetCups THEN 0 ELSE @targetCups-@available END;
END;
GO
CREATE OR ALTER FUNCTION app.IngredientReorder(@ingredient int)
RETURNS decimal(12,3)
AS
BEGIN
 RETURN (SELECT CASE WHEN p.Target>s.OnHand-s.Reserved THEN p.Target-(s.OnHand-s.Reserved) ELSE 0 END
 FROM dbo.Stock s JOIN app.IngredientPolicy p ON p.IngredientID=s.IngredientID WHERE s.IngredientID=@ingredient);
END;
GO
CREATE OR ALTER FUNCTION app.MemberDiscount(@member int,@subtotal decimal(10,2))
RETURNS TABLE AS RETURN
(
 SELECT rates.Rate AS DiscountRate,CONVERT(decimal(10,2),ROUND(@subtotal*rates.Rate,2)) AS DiscountAmount
 FROM (SELECT CASE
 WHEN @subtotal>=60 AND m.Points>=100 THEN CONVERT(decimal(5,4),0.10)
 WHEN @subtotal>=60 AND m.MemberID IS NOT NULL THEN CONVERT(decimal(5,4),0.05)
 ELSE CONVERT(decimal(5,4),0) END Rate
 FROM (VALUES (1)) v(n) LEFT JOIN dbo.Member m ON m.MemberID=@member
 WHERE @subtotal>=0 AND (@member IS NULL OR m.MemberID IS NOT NULL)) rates
);
GO
-- End date is inclusive. Dates use the local store completion date.
CREATE OR ALTER FUNCTION app.ProductSalesSummary(@startDate date,@endDate date)
RETURNS TABLE AS RETURN
(
 SELECT i.ProductID,p.ProductName,SUM(CONVERT(bigint,i.Quantity)) AS SalesQuantity,
 SUM(i.LineAmount) AS SalesAmount,COUNT_BIG(DISTINCT o.OrderID) AS OrderCount
 FROM dbo.SalesOrder o JOIN dbo.OrderItem i ON i.OrderID=o.OrderID JOIN dbo.Product p ON p.ProductID=i.ProductID
 WHERE @startDate<=@endDate AND o.Status='COMPLETED' AND o.CompletedAt>=@startDate
 AND CONVERT(date,o.CompletedAt)<=@endDate
 GROUP BY i.ProductID,p.ProductName
);
GO
CREATE OR ALTER FUNCTION app.CategoryDescendants(@root int)
RETURNS TABLE AS RETURN
(
 WITH tree AS (
  SELECT CategoryID,ParentID,CategoryName,0 AS Depth,
   CAST(CategoryName AS nvarchar(4000)) AS CategoryPath,
   CAST(CONCAT('/',CategoryID,'/') AS varchar(4000)) AS Visited
  FROM dbo.ProductCategory WHERE CategoryID=@root
  UNION ALL
  SELECT c.CategoryID,c.ParentID,c.CategoryName,t.Depth+1,
   CAST(CONCAT(t.CategoryPath,N' / ',c.CategoryName) AS nvarchar(4000)),
   CAST(CONCAT(t.Visited,c.CategoryID,'/') AS varchar(4000))
  FROM dbo.ProductCategory c JOIN tree t ON c.ParentID=t.CategoryID
  WHERE t.Depth<30 AND CHARINDEX(CONCAT('/',c.CategoryID,'/'),t.Visited)=0
 )
 SELECT CategoryID,ParentID,CategoryName,Depth,CategoryPath FROM tree
);
GO
