CREATE OR ALTER TRIGGER dbo.TR_StockAudit ON dbo.Stock AFTER INSERT,UPDATE,DELETE
AS
BEGIN
 SET NOCOUNT ON;
 DECLARE @account int=app.ActorID(),
  @employee int=TRY_CONVERT(int,SESSION_CONTEXT(N'tea_offline_employee'));
 IF @account IS NOT NULL SELECT @employee=EmployeeID FROM app.AppAccount WHERE AccountID=@account;
 INSERT app.StockAudit(IngredientID,BeforeQuantity,AfterQuantity,QuantityDelta,BeforeReserved,AfterReserved,Operation,EmployeeID,AccountID,SqlOperator)
 SELECT COALESCE(i.IngredientID,d.IngredientID),d.OnHand,i.OnHand,COALESCE(i.OnHand,0)-COALESCE(d.OnHand,0),
 d.Reserved,i.Reserved,CASE WHEN d.IngredientID IS NULL THEN 'INSERT' WHEN i.IngredientID IS NULL THEN 'DELETE'
 WHEN i.OnHand>d.OnHand THEN 'INCREASE' WHEN i.OnHand<d.OnHand THEN 'DECREASE'
 WHEN i.Reserved>d.Reserved THEN 'RESERVE' ELSE 'RELEASE' END,
 @employee,@account,ORIGINAL_LOGIN()
 FROM inserted i FULL JOIN deleted d ON i.IngredientID=d.IngredientID
 WHERE i.IngredientID IS NULL OR d.IngredientID IS NULL OR i.OnHand<>d.OnHand OR i.Reserved<>d.Reserved;
END;
GO
CREATE OR ALTER TRIGGER dbo.TR_OrderCompletion ON dbo.SalesOrder AFTER INSERT,UPDATE
AS
BEGIN
 SET NOCOUNT ON;
 IF UPDATE(Status) AND EXISTS(SELECT 1 FROM deleted WHERE Status='COMPLETED')
  THROW 57204,'Completed order cannot be changed or completed again',1;
 IF EXISTS (
  SELECT 1 FROM inserted i LEFT JOIN deleted d ON d.OrderID=i.OrderID
  WHERE i.Status='COMPLETED' AND ISNULL(d.Status,'')<>'COMPLETED' AND (
   d.Status IS NULL OR d.Status<>'READY' OR i.CompletedAt IS NULL
   OR NOT EXISTS(SELECT 1 FROM dbo.OrderItem x WHERE x.OrderID=i.OrderID)
   OR EXISTS(SELECT 1 FROM dbo.OrderItem x LEFT JOIN dbo.Product p ON p.ProductID=x.ProductID
      WHERE x.OrderID=i.OrderID AND (x.Quantity<=0 OR p.ProductID IS NULL))
   OR i.GoodsAmount<>(SELECT SUM(x.LineAmount) FROM dbo.OrderItem x WHERE x.OrderID=i.OrderID)
   OR NOT EXISTS(SELECT 1 FROM dbo.StockReservation r WHERE r.OrderID=i.OrderID)
   OR EXISTS(SELECT 1 FROM dbo.StockReservation r WHERE r.OrderID=i.OrderID
      AND (r.Status<>'CONSUMED' OR -r.ReservedQuantity<>COALESCE(
          (SELECT SUM(m.Delta) FROM dbo.StockMovement m WHERE m.OrderID=i.OrderID
            AND m.IngredientID=r.IngredientID AND m.Kind='SALE'),0)))
   OR EXISTS(SELECT 1 FROM dbo.StockMovement m WHERE m.OrderID=i.OrderID AND m.Kind='SALE'
          AND NOT EXISTS(SELECT 1 FROM dbo.StockReservation r WHERE r.OrderID=i.OrderID AND r.IngredientID=m.IngredientID))
   OR NOT EXISTS(SELECT 1 FROM dbo.Payment p WHERE p.OrderID=i.OrderID AND p.Kind='PAY' AND p.Status='SUCCESS' AND p.Amount=i.Payable)
   OR EXISTS(SELECT 1 FROM dbo.Payment p WHERE p.OrderID=i.OrderID AND p.Kind='REFUND' AND p.Status='SUCCESS')
 ))
 THROW 57204,'Order completion requires matching items, payment and consumed inventory',1;
END;
GO
