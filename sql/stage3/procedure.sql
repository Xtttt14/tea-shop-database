CREATE OR ALTER PROCEDURE app.SalesStatistics @startDate date,@endDate date
AS
BEGIN
 SET NOCOUNT ON;
 IF @startDate IS NULL OR @endDate IS NULL OR @startDate>@endDate
  THROW 57301,'Start and end dates are required and must be in order',1;
 SELECT COUNT_BIG(*) AS OrderCount,COALESCE(SUM(o.GoodsAmount),0) AS GoodsTotal,
 COALESCE(SUM(o.DiscountAmount),0) AS DiscountTotal,COALESCE(SUM(o.Payable),0) AS ReceiptTotal,
 COALESCE((SELECT SUM(SalesQuantity) FROM app.ProductSalesSummary(@startDate,@endDate)),0) AS SalesQuantity
 FROM dbo.SalesOrder o WHERE o.Status='COMPLETED' AND o.CompletedAt>=@startDate AND CONVERT(date,o.CompletedAt)<=@endDate;
 SELECT CONVERT(date,CompletedAt) AS SalesDate,COUNT_BIG(*) AS OrderCount,SUM(GoodsAmount) AS GoodsTotal,
 SUM(DiscountAmount) AS DiscountTotal,SUM(Payable) AS ReceiptTotal
 FROM dbo.SalesOrder WHERE Status='COMPLETED' AND CompletedAt>=@startDate AND CONVERT(date,CompletedAt)<=@endDate
 GROUP BY CONVERT(date,CompletedAt) ORDER BY SalesDate;
 SELECT ProductID,ProductName,SalesQuantity,SalesAmount,OrderCount
 FROM app.ProductSalesSummary(@startDate,@endDate) ORDER BY SalesQuantity DESC,ProductID;
END;
GO
-- Internal primitive. The caller owns the transaction and locks in IngredientID order.
CREATE OR ALTER PROCEDURE app.ApplyStockDelta @ingredient int,@delta decimal(12,3),@reason nvarchar(200),
 @employee int,@kind varchar(12)='ADJUST'
AS
BEGIN
 SET NOCOUNT ON;
 IF @@TRANCOUNT=0 THROW 57302,'Stock changes require a transaction',1;
 IF @delta IS NULL OR @delta=0 OR NULLIF(LTRIM(RTRIM(@reason)),N'') IS NULL
  OR NOT EXISTS(SELECT 1 FROM dbo.Employee WHERE EmployeeID=@employee AND IsActive=1)
  THROW 57302,'Nonzero delta, reason and active employee required',1;
 IF NOT EXISTS(SELECT 1 FROM dbo.Stock WHERE IngredientID=@ingredient) THROW 57303,'Ingredient stock not found',1;
 DECLARE @previous sql_variant=SESSION_CONTEXT(N'tea_offline_employee');
 BEGIN TRY
  EXEC sys.sp_set_session_context @key=N'tea_offline_employee',@value=@employee;
  UPDATE dbo.Stock WITH(UPDLOCK,HOLDLOCK) SET OnHand=OnHand+@delta
   WHERE IngredientID=@ingredient AND OnHand+@delta>=Reserved;
  IF @@ROWCOUNT<>1 THROW 57304,'Insufficient available stock',1;
  INSERT dbo.StockMovement(MovementID,IngredientID,Kind,Delta,EmployeeID,Note)
   VALUES(NEXT VALUE FOR app.SeqStockMovement,@ingredient,@kind,@delta,@employee,@reason);
  EXEC sys.sp_set_session_context @key=N'tea_offline_employee',@value=@previous;
 END TRY
 BEGIN CATCH
  EXEC sys.sp_set_session_context @key=N'tea_offline_employee',@value=@previous;
  THROW;
 END CATCH;
END;
GO
-- Product adjustments use cup-equivalents, expanding to each recipe ingredient.
CREATE OR ALTER PROCEDURE app.AdjustProductStock @product int,@quantity int,@reason nvarchar(200),@employee int
AS
BEGIN
 SET NOCOUNT ON;
 SET XACT_ABORT ON;
 IF @quantity IS NULL OR @quantity=0 OR @quantity NOT BETWEEN -100000 AND 100000
  THROW 57302,'Nonzero adjustment in cup-equivalents required',1;
 DECLARE @own bit=CASE WHEN @@TRANCOUNT=0 THEN 1 ELSE 0 END;
 BEGIN TRY
  IF @own=1 BEGIN TRAN;
  ELSE SAVE TRANSACTION product_adjustment;
  IF NOT EXISTS(SELECT 1 FROM dbo.Recipe WITH(HOLDLOCK) WHERE ProductID=@product)
   THROW 57303,'Product missing or has no recipe',1;
  DECLARE @iid int,@delta decimal(12,3);
  DECLARE ingredients CURSOR LOCAL FAST_FORWARD FOR
   SELECT IngredientID,Quantity*@quantity FROM dbo.Recipe WITH(HOLDLOCK) WHERE ProductID=@product ORDER BY IngredientID;
  OPEN ingredients;
  FETCH NEXT FROM ingredients INTO @iid,@delta;
  WHILE @@FETCH_STATUS=0
  BEGIN
   EXEC app.ApplyStockDelta @iid,@delta,@reason,@employee;
   FETCH NEXT FROM ingredients INTO @iid,@delta;
  END;
  CLOSE ingredients;
  DEALLOCATE ingredients;
  IF @own=1 COMMIT;
  SELECT r.IngredientID,s.OnHand,s.Reserved FROM dbo.Recipe r JOIN dbo.Stock s ON s.IngredientID=r.IngredientID
   WHERE r.ProductID=@product ORDER BY r.IngredientID;
 END TRY
 BEGIN CATCH
  IF @own=1 AND XACT_STATE()<>0 ROLLBACK;
  ELSE IF @own=0 AND XACT_STATE()=1 ROLLBACK TRANSACTION product_adjustment;
  THROW;
 END CATCH;
END;
GO
