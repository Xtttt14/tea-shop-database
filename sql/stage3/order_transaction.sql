-- Shared deduction for production and direct READY-to-COMPLETED fulfilment.
-- The caller holds the order lock and owns the transaction.
CREATE OR ALTER PROCEDURE app.ConsumeOrderStock @order int,@employee int,@allowUnreserved bit=0
AS
BEGIN
 SET NOCOUNT ON;
 IF @@TRANCOUNT=0 THROW 57302,'Stock consumption requires a transaction',1;
 DECLARE @reserved bit=CASE WHEN EXISTS(SELECT 1 FROM dbo.StockReservation WHERE OrderID=@order) THEN 1 ELSE 0 END;
 IF (@reserved=0 AND @allowUnreserved=0)
  OR EXISTS(SELECT 1 FROM dbo.StockReservation WHERE OrderID=@order AND Status<>'RESERVED')
  OR EXISTS(SELECT 1 FROM dbo.StockMovement WHERE OrderID=@order AND Kind='SALE')
  THROW 57204,'Invalid or already consumed reservation',1;
 IF NOT EXISTS(SELECT 1 FROM dbo.OrderItem WHERE OrderID=@order)
  OR EXISTS(SELECT 1 FROM dbo.OrderItem i WHERE i.OrderID=@order AND
   NOT EXISTS(SELECT 1 FROM dbo.Recipe r WITH(HOLDLOCK) WHERE r.ProductID=i.ProductID))
  THROW 57204,'Order has no items or a product lacks a recipe',1;
 DECLARE @required TABLE(IngredientID int PRIMARY KEY, Quantity decimal(12,3));
 INSERT @required SELECT r.IngredientID,SUM(i.Quantity*r.Quantity)
 FROM dbo.OrderItem i JOIN dbo.Recipe r WITH(HOLDLOCK) ON r.ProductID=i.ProductID
 WHERE i.OrderID=@order GROUP BY r.IngredientID;
 IF @reserved=1 AND (
  EXISTS(SELECT IngredientID,Quantity FROM @required EXCEPT SELECT IngredientID,ReservedQuantity FROM dbo.StockReservation WHERE OrderID=@order)
  OR EXISTS(SELECT IngredientID,ReservedQuantity FROM dbo.StockReservation WHERE OrderID=@order EXCEPT SELECT IngredientID,Quantity FROM @required))
  THROW 57204,'Reserved stock does not match aggregated recipe quantities',1;
 DECLARE @iid int,@qty decimal(12,3),@released decimal(12,3);
 DECLARE ingredients CURSOR LOCAL FAST_FORWARD FOR SELECT IngredientID,Quantity FROM @required ORDER BY IngredientID;
 OPEN ingredients;
 FETCH NEXT FROM ingredients INTO @iid,@qty;
 WHILE @@FETCH_STATUS=0
 BEGIN
  SET @released=CASE WHEN @reserved=1 THEN @qty ELSE 0 END;
  UPDATE dbo.Stock WITH(UPDLOCK,HOLDLOCK)
  SET OnHand=OnHand-@qty,Reserved=Reserved-@released
  WHERE IngredientID=@iid AND Reserved>=@released AND OnHand-@qty>=Reserved-@released;
  IF @@ROWCOUNT<>1 THROW 57304,'Insufficient available stock for order',1;
  INSERT dbo.StockMovement(MovementID,IngredientID,Kind,Delta,OrderID,EmployeeID,Note)
   VALUES(NEXT VALUE FOR app.SeqStockMovement,@iid,'SALE',-@qty,@order,@employee,N'订单按配方耗料');
  FETCH NEXT FROM ingredients INTO @iid,@qty;
 END;
 CLOSE ingredients;
 DEALLOCATE ingredients;
 IF @reserved=1
  UPDATE dbo.StockReservation SET Status='CONSUMED',ReleasedAt=SYSDATETIME() WHERE OrderID=@order;
 ELSE
  INSERT dbo.StockReservation(ReservationID,OrderID,IngredientID,ReservedQuantity,Status,ReleasedAt)
   SELECT NEXT VALUE FOR app.SeqStockReservation,@order,IngredientID,Quantity,'CONSUMED',SYSDATETIME() FROM @required;
END;
GO
CREATE OR ALTER PROCEDURE app.CompleteOrder @order int,@employee int,@simulateFailure bit=0,@allowUnreserved bit=0
AS
BEGIN
 SET NOCOUNT ON;
 SET XACT_ABORT ON;
 DECLARE @own bit=CASE WHEN @@TRANCOUNT=0 THEN 1 ELSE 0 END;
 DECLARE @previous sql_variant=SESSION_CONTEXT(N'tea_offline_employee');
 IF @own=1 BEGIN TRAN;
 ELSE SAVE TRANSACTION complete_order;
 BEGIN TRY
  DECLARE @status varchar(16),@member int,@goods decimal(10,2),@payable decimal(12,2),@award int;
  SELECT @status=Status,@member=MemberID,@goods=GoodsAmount,@payable=Payable FROM dbo.SalesOrder WITH(UPDLOCK,HOLDLOCK) WHERE OrderID=@order;
  IF @status IS NULL THROW 57205,'Order not found',1;
  IF @status='COMPLETED'
  BEGIN
   IF @own=1 COMMIT;
   SELECT @order AS OrderID,'COMPLETED' AS Status,CONVERT(bit,0) AS Changed;
   RETURN;
  END;
  IF @status<>'READY' OR NOT EXISTS(SELECT 1 FROM app.OrderContext WHERE OrderID=@order)
   OR NOT EXISTS(SELECT 1 FROM dbo.Employee WHERE EmployeeID=@employee AND IsActive=1)
   THROW 57204,'An application order must be ready and an active employee must complete it',1;
  IF NOT EXISTS(SELECT 1 FROM dbo.OrderItem WHERE OrderID=@order)
   OR @goods<>(SELECT SUM(LineAmount) FROM dbo.OrderItem WHERE OrderID=@order)
   THROW 57204,'Order detail and subtotal do not agree',1;
  IF NOT EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@order AND Kind='PAY' AND Status='SUCCESS' AND Amount=@payable)
   OR EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@order AND (Status IN('PENDING','VERIFYING') OR (Kind='REFUND' AND Status='SUCCESS')))
   THROW 57204,'A settled successful payment is required',1;
  EXEC sys.sp_set_session_context @key=N'tea_offline_employee',@value=@employee;
  IF NOT EXISTS(SELECT 1 FROM dbo.StockReservation WHERE OrderID=@order AND Status='CONSUMED')
   EXEC app.ConsumeOrderStock @order,@employee,@allowUnreserved;
  UPDATE dbo.SalesOrder SET Status='COMPLETED',CompletedAt=SYSDATETIME() WHERE OrderID=@order;
  SELECT @award=PointsAwardSnapshot FROM app.OrderContext WHERE OrderID=@order AND PointsOptIn=1;
  IF @member IS NOT NULL AND @award>0
  BEGIN
   UPDATE dbo.Member SET Points=Points+@award WHERE MemberID=@member;
   INSERT dbo.PointLedger(PointID,MemberID,OrderID,Kind,Delta)
    VALUES(NEXT VALUE FOR app.SeqPointLedger,@member,@order,'EARN',@award);
  END;
  IF @simulateFailure=1 THROW 57309,'Simulated order failure after stock/status/points',1;
  EXEC sys.sp_set_session_context @key=N'tea_offline_employee',@value=@previous;
  IF @own=1 COMMIT;
  SELECT @order AS OrderID,'COMPLETED' AS Status,CONVERT(bit,1) AS Changed;
 END TRY
 BEGIN CATCH
  IF @own=1 AND XACT_STATE()<>0 ROLLBACK;
  ELSE IF @own=0 AND XACT_STATE()=1 ROLLBACK TRANSACTION complete_order;
  EXEC sys.sp_set_session_context @key=N'tea_offline_employee',@value=@previous;
  THROW;
 END CATCH;
END;
GO
