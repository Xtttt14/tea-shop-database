-- Read-only week-five inspection. Select an UNMIGRATED v0.1 database explicitly.
-- No USE, DDL, DML, temporary objects, or automatic repair.
SET NOCOUNT ON;
IF OBJECT_ID(N'dbo.PointExchange', N'U') IS NULL
 OR OBJECT_ID(N'dbo.PointExchangeEvent', N'U') IS NOT NULL
 THROW 57001, 'Select an unmigrated v0.1 database explicitly.', 1;

SELECT DB_NAME() AS InspectedDatabase, SYSDATETIME() AS InspectedAt;
SELECT t.name AS TableName, c.column_id, c.name AS ColumnName,
 ty.name AS TypeName, c.max_length, c.precision, c.scale, c.is_nullable,
 cc.definition AS ComputedDefinition, dc.definition AS DefaultDefinition
FROM sys.tables t JOIN sys.columns c ON c.object_id=t.object_id
JOIN sys.types ty ON ty.user_type_id=c.user_type_id
LEFT JOIN sys.computed_columns cc ON cc.object_id=c.object_id AND cc.column_id=c.column_id
LEFT JOIN sys.default_constraints dc ON dc.object_id=c.default_object_id
WHERE t.schema_id=SCHEMA_ID('dbo') ORDER BY t.name,c.column_id;

SELECT fk.name, OBJECT_NAME(fk.parent_object_id) AS ChildTable,
 c.name AS ChildColumn, OBJECT_NAME(fk.referenced_object_id) AS ParentTable,
 pc.name AS ParentColumn, fkc.constraint_column_id,
 fk.delete_referential_action_desc, fk.update_referential_action_desc,
 fk.is_disabled, fk.is_not_trusted
FROM sys.foreign_keys fk
JOIN sys.foreign_key_columns fkc ON fkc.constraint_object_id=fk.object_id
JOIN sys.columns c ON c.object_id=fk.parent_object_id AND c.column_id=fkc.parent_column_id
JOIN sys.columns pc ON pc.object_id=fk.referenced_object_id AND pc.column_id=fkc.referenced_column_id
WHERE OBJECT_SCHEMA_NAME(fk.parent_object_id)='dbo'
ORDER BY ChildTable,fk.name,fkc.constraint_column_id;

SELECT OBJECT_NAME(i.object_id) AS TableName,i.name,i.is_primary_key,i.is_unique_constraint,
 i.filter_definition,i.is_disabled,c.name AS KeyColumn,ic.key_ordinal
FROM sys.indexes i JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id
JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
WHERE OBJECT_SCHEMA_NAME(i.object_id)='dbo' AND i.is_unique=1 AND ic.key_ordinal>0
ORDER BY TableName,i.name,ic.key_ordinal;
SELECT OBJECT_NAME(parent_object_id) AS TableName,name,definition,is_disabled,is_not_trusted
FROM sys.check_constraints WHERE OBJECT_SCHEMA_NAME(parent_object_id)='dbo'
ORDER BY TableName,name;

-- Candidate violations of cross-table rules; zero rows is NOT proof of enforcement.
SELECT 'I01 empty effective order' AS Finding,o.OrderID
FROM dbo.SalesOrder o WHERE o.Status NOT IN ('PENDING','CANCELLED','REFUNDED')
AND NOT EXISTS(SELECT 1 FROM dbo.OrderItem d WHERE d.OrderID=o.OrderID);
SELECT 'I01 fulfillment/task mismatch' AS Finding,o.OrderID,o.Fulfillment
FROM dbo.SalesOrder o LEFT JOIN dbo.Delivery d ON d.OrderID=o.OrderID
WHERE (o.Fulfillment='DELIVERY' AND d.OrderID IS NULL)
 OR (o.Fulfillment='PICKUP' AND d.OrderID IS NOT NULL);
SELECT 'I01 active SKU without recipe' AS Finding,p.ProductID FROM dbo.Product p
WHERE p.IsActive=1 AND NOT EXISTS(SELECT 1 FROM dbo.Recipe r WHERE r.ProductID=p.ProductID);
SELECT 'I01 recipe ingredient without stock' AS Finding,r.ProductID,r.IngredientID
FROM dbo.Recipe r LEFT JOIN dbo.Stock s ON s.IngredientID=r.IngredientID WHERE s.IngredientID IS NULL;
SELECT 'I02 order amount mismatch' AS Finding,o.OrderID,o.GoodsAmount,x.Total
FROM dbo.SalesOrder o OUTER APPLY(SELECT SUM(LineAmount) AS Total FROM dbo.OrderItem d WHERE d.OrderID=o.OrderID)x
WHERE x.Total IS NULL OR x.Total<>o.GoodsAmount;
SELECT 'I02 assets mismatch' AS Finding,m.MemberID,m.Balance,w.Total AS WalletTotal,m.Points,p.Total AS PointTotal
FROM dbo.Member m OUTER APPLY(SELECT SUM(Delta) AS Total FROM dbo.WalletLedger l WHERE l.MemberID=m.MemberID)w
OUTER APPLY(SELECT SUM(Delta) AS Total FROM dbo.PointLedger l WHERE l.MemberID=m.MemberID)p
WHERE m.Balance<>COALESCE(w.Total,0) OR m.Points<>COALESCE(p.Total,0);
SELECT 'I02 stock mismatch' AS Finding,s.IngredientID,s.OnHand,m.Total,s.Reserved,r.Total AS ActiveReservations
FROM dbo.Stock s OUTER APPLY(SELECT SUM(Delta) AS Total FROM dbo.StockMovement m WHERE m.IngredientID=s.IngredientID)m
OUTER APPLY(SELECT SUM(ReservedQuantity) AS Total FROM dbo.StockReservation r WHERE r.IngredientID=s.IngredientID AND r.Status='RESERVED')r
WHERE s.OnHand<>COALESCE(m.Total,0) OR s.Reserved<>COALESCE(r.Total,0);
SELECT 'I04 order promotion mismatch' AS Finding,o.OrderID
FROM dbo.SalesOrder o LEFT JOIN dbo.OrderPromotionUsage u ON u.OrderID=o.OrderID
LEFT JOIN dbo.MemberCoupon c ON c.MemberCouponID=u.MemberCouponID
WHERE o.DiscountAmount<>COALESCE(u.DiscountAmount,0)
 OR o.MemberCouponID<>u.MemberCouponID
 OR (o.MemberCouponID IS NULL AND u.MemberCouponID IS NOT NULL)
 OR (o.MemberCouponID IS NOT NULL AND u.MemberCouponID IS NULL)
 OR (u.SourceType='COUPON' AND (o.MemberID IS NULL OR o.MemberID<>c.MemberID));
SELECT 'I05 exchange ownership/rule mismatch' AS Finding,e.ExchangeID
FROM dbo.PointExchange e JOIN dbo.MemberCoupon c ON c.MemberCouponID=e.MemberCouponID
WHERE e.MemberID<>c.MemberID OR e.CouponID<>c.CouponID;
SELECT 'I05 repeated issued coupon (confirm policy)' AS Finding,MemberCouponID,COUNT_BIG(*) AS Events
FROM dbo.PointExchange GROUP BY MemberCouponID HAVING COUNT_BIG(*)>1;
SELECT 'I07 wallet source mismatch' AS Finding,w.WalletID
FROM dbo.WalletLedger w LEFT JOIN dbo.SalesOrder o ON o.OrderID=w.OrderID
LEFT JOIN dbo.RechargeRecord r ON r.RechargeID=w.RechargeID
WHERE (w.OrderID IS NOT NULL AND (o.MemberID IS NULL OR o.MemberID<>w.MemberID))
 OR (w.RechargeID IS NOT NULL AND r.MemberID<>w.MemberID)
 OR (w.Kind IN ('RECHARGE','BONUS') AND r.Status<>'SUCCESS')
 OR (w.Kind='RECHARGE' AND w.FundingType<>'PRINCIPAL')
 OR (w.Kind='BONUS' AND w.FundingType<>'BONUS');
SELECT 'I07 point source mismatch' AS Finding,p.PointID
FROM dbo.PointLedger p LEFT JOIN dbo.SalesOrder o ON o.OrderID=p.OrderID
LEFT JOIN dbo.PointExchange e ON e.ExchangeID=p.ExchangeID
WHERE (p.OrderID IS NOT NULL AND (o.MemberID IS NULL OR o.MemberID<>p.MemberID))
 OR (p.ExchangeID IS NOT NULL AND e.MemberID<>p.MemberID)
 OR (p.Kind='REDEEM' AND (p.Delta<>-e.PointsCost OR e.Status<>'SUCCESS'))
 OR (p.Kind='EARN' AND o.Status NOT IN ('COMPLETED','REFUNDED'));
SELECT 'I08 invalid original payment or refund' AS Finding,r.PaymentID
FROM dbo.Payment r JOIN dbo.Payment p ON p.PaymentID=r.OriginalPaymentID
WHERE r.Kind='REFUND' AND (p.Kind<>'PAY' OR p.Status<>'SUCCESS' OR p.OrderID<>r.OrderID
 OR p.Channel<>r.Channel OR p.Amount<>r.Amount);
SELECT 'I02 successful payment amount mismatch' AS Finding,p.PaymentID
FROM dbo.Payment p JOIN dbo.SalesOrder o ON o.OrderID=p.OrderID
WHERE p.Kind='PAY' AND p.Status='SUCCESS' AND p.Amount<>o.Payable;
SELECT 'I09 rider qualification (confirm major-job policy)' AS Finding,d.OrderID,d.RiderID,e.Job,e.IsActive
FROM dbo.Delivery d JOIN dbo.Employee e ON e.EmployeeID=d.RiderID
WHERE e.Job<>'RIDER' OR e.IsActive=0;
-- Last query is a review candidate: Job is only the major job; history may predate deactivation.
