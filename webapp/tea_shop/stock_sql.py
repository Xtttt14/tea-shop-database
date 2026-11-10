"""Atomic inventory actions; quantities for orders come from stored business rows."""

RETIRED = ('reserve', 'reservation_insert', 'reservation_delete', 'reservation_end',
           'stock_consume', 'movement', 'stock_receipt', 'stock_adjust')


def atomic(sql):
    # Own a transaction for direct/autocommit callers; preserve the service's outer one.
    return """SET XACT_ABORT ON;
    DECLARE @own_transaction bit=CASE WHEN @@TRANCOUNT=0 THEN 1 ELSE 0 END;
    IF @own_transaction=1 BEGIN TRANSACTION;
    ELSE SAVE TRANSACTION inventory_action;
    BEGIN TRY
    """ + sql + """
    IF @own_transaction=1 COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
      IF @own_transaction=1 AND XACT_STATE()<>0 ROLLBACK TRANSACTION;
      ELSE IF @own_transaction=0 AND XACT_STATE()=1 ROLLBACK TRANSACTION inventory_action;
      THROW;
    END CATCH
    """


ORDER_LOCK = """
DECLARE @state varchar(16),@channel varchar(10),@amount decimal(10,2);
SELECT @state=Status,@channel=Channel,@amount=Payable
FROM dbo.SalesOrder WITH(UPDLOCK,HOLDLOCK) WHERE OrderID=@order;
IF @state IS NULL OR NOT EXISTS(SELECT 1 FROM app.OrderContext WHERE OrderID=@order)
 THROW 57205,'Application order not found',1;
IF USER_NAME()='tea_app_member' AND @channel<>'ONLINE'
 THROW 57203,'Customer cannot alter counter inventory',1;
"""

SYNC = atomic(ORDER_LOCK + """
IF @state<>'PENDING' OR EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@order
 AND Status IN('PENDING','VERIFYING','SUCCESS'))
 THROW 57204,'Order cannot change reservations',1;
IF NOT EXISTS(SELECT 1 FROM dbo.OrderItem WHERE OrderID=@order)
 OR EXISTS(SELECT 1 FROM dbo.OrderItem i JOIN dbo.Product p WITH(HOLDLOCK) ON p.ProductID=i.ProductID
 WHERE i.OrderID=@order AND (p.IsActive=0 OR NOT EXISTS(SELECT 1 FROM dbo.Recipe r WITH(HOLDLOCK) WHERE r.ProductID=i.ProductID)))
 THROW 57204,'Order must have available products and recipes',1;
IF EXISTS(SELECT 1 FROM dbo.StockReservation WHERE OrderID=@order AND Status<>'RESERVED')
 THROW 57204,'Reservation state mismatch',1;
DECLARE @need TABLE(IngredientID int PRIMARY KEY,Quantity decimal(12,3));
INSERT @need SELECT r.IngredientID,SUM(r.Quantity*i.Quantity)
 FROM dbo.OrderItem i JOIN dbo.Recipe r WITH(HOLDLOCK) ON r.ProductID=i.ProductID
 WHERE i.OrderID=@order GROUP BY r.IngredientID;
DECLARE @changes TABLE(IngredientID int PRIMARY KEY,Delta decimal(12,3));
INSERT @changes SELECT COALESCE(n.IngredientID,r.IngredientID),
 COALESCE(n.Quantity,0)-COALESCE(r.ReservedQuantity,0)
 FROM @need n FULL JOIN (SELECT IngredientID,ReservedQuantity FROM dbo.StockReservation
 WITH(UPDLOCK,HOLDLOCK) WHERE OrderID=@order AND Status='RESERVED') r ON r.IngredientID=n.IngredientID;
DECLARE @iid int,@delta decimal(12,3);
DECLARE ingredients CURSOR LOCAL FAST_FORWARD FOR SELECT IngredientID,Delta FROM @changes ORDER BY IngredientID;
OPEN ingredients; FETCH NEXT FROM ingredients INTO @iid,@delta;
WHILE @@FETCH_STATUS=0
BEGIN
 UPDATE dbo.Stock WITH(UPDLOCK,HOLDLOCK) SET Reserved=Reserved+@delta
 WHERE IngredientID=@iid AND Reserved+@delta>=0 AND Reserved+@delta<=OnHand;
 IF @@ROWCOUNT<>1 THROW 57204,'Insufficient available stock',1;
 FETCH NEXT FROM ingredients INTO @iid,@delta;
END;
CLOSE ingredients; DEALLOCATE ingredients;
DELETE dbo.StockReservation WHERE OrderID=@order AND Status='RESERVED';
INSERT dbo.StockReservation(ReservationID,OrderID,IngredientID,ReservedQuantity)
 SELECT NEXT VALUE FOR app.SeqStockReservation,@order,IngredientID,Quantity FROM @need;
SELECT 1 AS Affected;
""")

RELEASE = atomic(ORDER_LOCK + """
IF @state NOT IN('PENDING','PAID') OR EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@order AND Status IN('PENDING','VERIFYING'))
 THROW 57204,'Order cannot release reservations',1;
IF @state='PENDING' AND EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@order AND Status='SUCCESS')
 THROW 57204,'Payment state mismatch',1;
IF @state='PAID' AND NOT EXISTS(SELECT 1 FROM dbo.Payment r JOIN dbo.Payment p ON p.PaymentID=r.OriginalPaymentID
 WHERE r.OrderID=@order AND r.Kind='REFUND' AND r.Status='SUCCESS' AND r.Amount=@amount
 AND p.OrderID=@order AND p.Kind='PAY' AND p.Status='SUCCESS' AND p.Amount=r.Amount AND p.Channel=r.Channel)
 THROW 57204,'Successful refund required',1;
IF NOT EXISTS(SELECT 1 FROM dbo.StockReservation WHERE OrderID=@order)
 OR EXISTS(SELECT 1 FROM dbo.StockReservation WHERE OrderID=@order AND Status<>'RESERVED')
 THROW 57204,'Reservation state mismatch',1;
DECLARE @iid int,@qty decimal(12,3);
DECLARE ingredients CURSOR LOCAL FAST_FORWARD FOR SELECT IngredientID,ReservedQuantity
 FROM dbo.StockReservation WITH(UPDLOCK,HOLDLOCK) WHERE OrderID=@order ORDER BY IngredientID;
OPEN ingredients; FETCH NEXT FROM ingredients INTO @iid,@qty;
WHILE @@FETCH_STATUS=0
BEGIN
 UPDATE dbo.Stock WITH(UPDLOCK,HOLDLOCK) SET Reserved=Reserved-@qty WHERE IngredientID=@iid AND Reserved>=@qty;
 IF @@ROWCOUNT<>1 THROW 57204,'Reservation total mismatch',1;
 FETCH NEXT FROM ingredients INTO @iid,@qty;
END;
CLOSE ingredients; DEALLOCATE ingredients;
UPDATE dbo.StockReservation SET Status='RELEASED',ReleasedAt=SYSDATETIME() WHERE OrderID=@order AND Status='RESERVED';
UPDATE dbo.SalesOrder SET Status='CANCELLED' WHERE OrderID=@order AND Status=@state;
SELECT 1 AS Affected;
""")

START = atomic(ORDER_LOCK + """
IF NOT EXISTS(SELECT 1 FROM app.AccountPermission WHERE AccountID=app.ActorID() AND PermissionCode='MAKE')
 THROW 57203,'Making permission required',1;
IF @state<>'PAID' OR NOT EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@order AND Kind='PAY' AND Status='SUCCESS' AND Amount=@amount)
 OR EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@order AND (Status IN('PENDING','VERIFYING') OR (Kind='REFUND' AND Status='SUCCESS')))
 THROW 57204,'Order cannot start production',1;
IF NOT EXISTS(SELECT 1 FROM dbo.StockReservation WHERE OrderID=@order)
 OR EXISTS(SELECT 1 FROM dbo.StockReservation WHERE OrderID=@order AND Status<>'RESERVED')
 THROW 57204,'Reservation state mismatch',1;
DECLARE @employee int=(SELECT EmployeeID FROM app.AppAccount WHERE AccountID=app.ActorID());
DECLARE @iid int,@qty decimal(12,3);
DECLARE ingredients CURSOR LOCAL FAST_FORWARD FOR SELECT IngredientID,ReservedQuantity
 FROM dbo.StockReservation WITH(UPDLOCK,HOLDLOCK) WHERE OrderID=@order ORDER BY IngredientID;
OPEN ingredients; FETCH NEXT FROM ingredients INTO @iid,@qty;
WHILE @@FETCH_STATUS=0
BEGIN
 UPDATE dbo.Stock WITH(UPDLOCK,HOLDLOCK) SET OnHand=OnHand-@qty,Reserved=Reserved-@qty
 WHERE IngredientID=@iid AND Reserved>=@qty AND OnHand>=@qty;
 IF @@ROWCOUNT<>1 THROW 57204,'Inventory reservation mismatch',1;
 INSERT dbo.StockMovement(MovementID,IngredientID,Kind,Delta,OrderID,EmployeeID,Note)
 VALUES(NEXT VALUE FOR app.SeqStockMovement,@iid,'SALE',-@qty,@order,@employee,N'订单开始制作标准耗料');
 FETCH NEXT FROM ingredients INTO @iid,@qty;
END;
CLOSE ingredients; DEALLOCATE ingredients;
UPDATE dbo.StockReservation SET Status='CONSUMED',ReleasedAt=SYSDATETIME() WHERE OrderID=@order AND Status='RESERVED';
UPDATE dbo.SalesOrder SET Status='MAKING' WHERE OrderID=@order AND Status='PAID';
SELECT 1 AS Affected;
""")

CHANGE = atomic("""
IF @kind IS NULL OR @kind NOT IN('INBOUND','LOSS','ADJUST') OR @value IS NULL OR @value<0
 OR (@kind IN('INBOUND','LOSS') AND @value=0) OR NULLIF(LTRIM(RTRIM(@note)),N'') IS NULL
 THROW 57204,'Invalid inventory adjustment',1;
DECLARE @onhand decimal(12,3),@reserved decimal(12,3),@delta decimal(12,3);
SELECT @onhand=OnHand,@reserved=Reserved FROM dbo.Stock WITH(UPDLOCK,HOLDLOCK) WHERE IngredientID=@id;
IF @onhand IS NULL THROW 57204,'Ingredient stock not found',1;
SET @delta=CASE @kind WHEN 'INBOUND' THEN @value WHEN 'LOSS' THEN -@value ELSE @value-@onhand END;
IF @onhand+@delta<@reserved THROW 57204,'Adjustment would consume reserved stock',1;
IF @delta<>0
BEGIN
 UPDATE dbo.Stock SET OnHand=OnHand+@delta WHERE IngredientID=@id;
 INSERT dbo.StockMovement(MovementID,IngredientID,Kind,Delta,OrderID,EmployeeID,Note)
 VALUES(NEXT VALUE FOR app.SeqStockMovement,@id,@kind,@delta,NULL,
 (SELECT EmployeeID FROM app.AppAccount WHERE AccountID=app.ActorID()),@note);
END;
SELECT @delta AS Delta,CONVERT(bit,CASE WHEN @delta=0 THEN 0 ELSE 1 END) AS Changed;
""")
