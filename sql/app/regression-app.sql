-- Read-only reconciliation after application flows. Select the application/test DB explicitly.
SET NOCOUNT ON;
IF OBJECT_ID('app.OrderContext') IS NULL THROW 57100,'Application not installed',1;
IF EXISTS(SELECT 1 FROM dbo.Stock s WHERE OnHand<Reserved OR Reserved<0)
 THROW 57101,'Invalid stock bounds',1;
IF EXISTS(SELECT 1 FROM dbo.Stock s WHERE Reserved<>COALESCE((SELECT SUM(ReservedQuantity)
 FROM dbo.StockReservation r WHERE r.IngredientID=s.IngredientID AND r.Status='RESERVED'),0))
 THROW 57102,'Reservation total mismatch',1;
IF EXISTS(SELECT 1 FROM dbo.Stock s WHERE OnHand<>COALESCE((SELECT SUM(Delta)
 FROM dbo.StockMovement m WHERE m.IngredientID=s.IngredientID),0))
 THROW 57103,'Stock movement total mismatch',1;
IF EXISTS(SELECT 1 FROM dbo.Member m WHERE Points<>COALESCE((SELECT SUM(Delta)
 FROM dbo.PointLedger p WHERE p.MemberID=m.MemberID),0))
 THROW 57104,'Point ledger total mismatch',1;
IF EXISTS(SELECT 1 FROM dbo.SalesOrder o JOIN app.OrderContext c ON c.OrderID=o.OrderID
 WHERE GoodsAmount<>COALESCE((SELECT SUM(LineAmount) FROM dbo.OrderItem i WHERE i.OrderID=o.OrderID),0))
 THROW 57105,'Order item amount mismatch',1;
IF EXISTS(SELECT 1 FROM dbo.SalesOrder o JOIN app.OrderContext c ON c.OrderID=o.OrderID
 WHERE o.MemberID IS NULL AND (c.PointsOptIn=1 OR c.PointsAwardSnapshot<>0))
 THROW 57106,'Nonmember received point eligibility',1;
IF EXISTS(SELECT 1 FROM dbo.PointLedger p JOIN app.OrderContext c ON c.OrderID=p.OrderID
 JOIN dbo.SalesOrder o ON o.OrderID=p.OrderID WHERE p.Kind='EARN' AND
 (o.Status<>'COMPLETED' OR c.PointsOptIn=0 OR p.MemberID<>o.MemberID OR p.Delta<>c.PointsAwardSnapshot))
 THROW 57107,'Application earn eligibility mismatch',1;
IF EXISTS(SELECT 1 FROM dbo.Payment r JOIN app.OrderContext c ON c.OrderID=r.OrderID
 LEFT JOIN dbo.Payment p ON p.PaymentID=r.OriginalPaymentID WHERE r.Kind='REFUND' AND
 (p.PaymentID IS NULL OR p.Kind<>'PAY' OR p.Status<>'SUCCESS' OR p.OrderID<>r.OrderID
 OR p.Channel<>r.Channel OR p.Amount<>r.Amount))
 THROW 57108,'Application refund ownership mismatch',1;
SELECT 'PASSED' AS Status,'stock bounds/reservations/movements/points/amounts/member eligibility/refunds' AS Checks;
SELECT o.OrderID,o.OrderNo,o.Channel,o.MemberID,o.Status,o.Payable,c.PointsOptIn,c.PointsAwardSnapshot
 FROM dbo.SalesOrder o JOIN app.OrderContext c ON c.OrderID=o.OrderID ORDER BY o.OrderID;
