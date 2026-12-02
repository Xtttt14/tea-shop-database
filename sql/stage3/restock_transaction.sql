CREATE OR ALTER PROCEDURE app.CreateRestock @employee int,@note nvarchar(200),@items nvarchar(max)
AS
BEGIN
 SET NOCOUNT ON;
 SET XACT_ABORT ON;
 IF @@TRANCOUNT=0 THROW 57302,'Draft creation requires a transaction',1;
 DECLARE @jsonWhitespace nvarchar(4)=NCHAR(9)+NCHAR(10)+NCHAR(13)+N' ';
 IF NOT EXISTS(SELECT 1 FROM dbo.Employee WHERE EmployeeID=@employee AND IsActive=1)
  OR NULLIF(LTRIM(RTRIM(@note)),N'') IS NULL OR ISNULL(ISJSON(@items),0)<>1
  OR LEFT(TRIM(@jsonWhitespace FROM @items),1)<>N'['
  THROW 57302,'Active employee, note and restock lines required',1;
 DECLARE @lines TABLE(IngredientID int,Quantity decimal(12,3));
 INSERT @lines SELECT IngredientID,Quantity FROM OPENJSON(@items)
  WITH(IngredientID int '$.ingredient_id',Quantity decimal(12,3) '$.quantity');
 IF (SELECT COUNT(*) FROM @lines) NOT BETWEEN 1 AND 50
  OR EXISTS(SELECT 1 FROM @lines l LEFT JOIN dbo.Stock s ON s.IngredientID=l.IngredientID
      WHERE l.Quantity IS NULL OR l.Quantity<=0 OR s.IngredientID IS NULL)
  OR EXISTS(SELECT IngredientID FROM @lines GROUP BY IngredientID HAVING COUNT(*)>1)
  THROW 57302,'Provide distinct stock ingredients and positive quantities',1;
 INSERT app.Restock(EmployeeID,Note) VALUES(@employee,@note);
 DECLARE @doc int=CONVERT(int,SCOPE_IDENTITY());
 INSERT app.RestockLine SELECT @doc,IngredientID,Quantity FROM @lines;
 SELECT @doc AS RestockID,'PENDING' AS Status;
END;
GO
CREATE OR ALTER PROCEDURE app.ReceiveRestock @doc int,@employee int,@simulateFailure bit=0
AS
BEGIN
 SET NOCOUNT ON;
 SET XACT_ABORT ON;
 DECLARE @own bit=CASE WHEN @@TRANCOUNT=0 THEN 1 ELSE 0 END;
 IF @own=1 BEGIN TRAN;
 ELSE SAVE TRANSACTION restock_receipt;
 BEGIN TRY
  DECLARE @status varchar(12),@note nvarchar(200);
  SELECT @status=Status,@note=CONCAT(N'补货单 ',RestockID,N' ',LEFT(Note,170))
   FROM app.Restock WITH(UPDLOCK,HOLDLOCK) WHERE RestockID=@doc;
  IF @status IS NULL THROW 57303,'Restock document not found',1;
  IF @status='RECEIVED'
  BEGIN
   IF @own=1 COMMIT;
   SELECT @doc AS RestockID,'RECEIVED' AS Status,CONVERT(bit,0) AS Changed;
   RETURN;
  END;
  IF NOT EXISTS(SELECT 1 FROM app.RestockLine WHERE RestockID=@doc)
   THROW 57302,'Restock document has no lines',1;
  DECLARE @iid int,@qty decimal(12,3);
  DECLARE ingredients CURSOR LOCAL FAST_FORWARD FOR
   SELECT IngredientID,Quantity FROM app.RestockLine WITH(HOLDLOCK) WHERE RestockID=@doc ORDER BY IngredientID;
  OPEN ingredients;
  FETCH NEXT FROM ingredients INTO @iid,@qty;
  WHILE @@FETCH_STATUS=0
  BEGIN
   EXEC app.ApplyStockDelta @iid,@qty,@note,@employee,'INBOUND';
   FETCH NEXT FROM ingredients INTO @iid,@qty;
  END;
  CLOSE ingredients;
  DEALLOCATE ingredients;
  IF @simulateFailure=1 THROW 57309,'Simulated failure after stock write, before receipt',1;
  UPDATE app.Restock SET Status='RECEIVED',ReceivedAt=SYSDATETIME() WHERE RestockID=@doc;
  IF @own=1 COMMIT;
  SELECT @doc AS RestockID,'RECEIVED' AS Status,CONVERT(bit,1) AS Changed;
 END TRY
 BEGIN CATCH
  IF @own=1 AND XACT_STATE()<>0 ROLLBACK;
  ELSE IF @own=0 AND XACT_STATE()=1 ROLLBACK TRANSACTION restock_receipt;
  THROW;
 END CATCH;
END;
GO
