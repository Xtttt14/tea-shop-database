-- Audit only: SELECT and temporary execution-context changes. No DDL/DML.
SET NOCOUNT ON;
SELECT DB_NAME() AS DatabaseName;
SELECT SCHEMA_NAME(schema_id) AS SchemaName,COUNT(*) AS TableCount
 FROM sys.tables WHERE schema_id IN(SCHEMA_ID('dbo'),SCHEMA_ID('app')) GROUP BY schema_id;
SELECT COUNT(*) AS ApplicationProcedures FROM sys.procedures WHERE schema_id=SCHEMA_ID('app');
SELECT name,authentication_type_desc FROM sys.database_principals WHERE name LIKE 'tea_app[_]%' AND type='S';
SELECT COUNT(*) AS LinkedCustomerAccounts,
 SUM(CASE WHEN a.Phone=m.Phone THEN 1 ELSE 0 END) AS SamePhoneCopies,
 SUM(CASE WHEN a.DisplayName=m.DisplayName THEN 1 ELSE 0 END) AS SameNameCopies,
 SUM(CASE WHEN a.Phone<>m.Phone OR a.DisplayName<>m.DisplayName THEN 1 ELSE 0 END) AS CurrentDisagreements
 FROM app.AppAccount a JOIN dbo.Member m ON m.MemberID=a.MemberID;
SELECT COUNT(*) AS ApplicationOrders,
 SUM(CASE WHEN c.PointsDecisionSource=CASE WHEN o.MemberID IS NULL THEN 'NON_MEMBER' WHEN o.Channel='ONLINE' THEN 'ONLINE_AUTO' ELSE 'COUNTER_EXPLICIT' END THEN 1 ELSE 0 END) AS DerivableDecisionSources,
 SUM(CASE WHEN c.CreatedAt=o.CreatedAt THEN 1 ELSE 0 END) AS SameCreatedTimes
 FROM app.OrderContext c JOIN dbo.SalesOrder o ON c.OrderID=o.OrderID;
SELECT COUNT(*) AS Events,
 SUM(CASE WHEN e.EmployeeID=a.EmployeeID OR (e.EmployeeID IS NULL AND a.EmployeeID IS NULL) THEN 1 ELSE 0 END) AS EmployeeMatchesCurrentAccount
 FROM app.OperationEvent e JOIN app.AppAccount a ON a.AccountID=e.ActorAccountID;
SELECT COUNT(*) AS StockAggregateDisagreements FROM dbo.Stock s
 WHERE s.Reserved<>COALESCE((SELECT SUM(ReservedQuantity) FROM dbo.StockReservation r WHERE r.IngredientID=s.IngredientID AND Status='RESERVED'),0)
 OR s.OnHand<>COALESCE((SELECT SUM(Delta) FROM dbo.StockMovement m WHERE m.IngredientID=s.IngredientID),0);
SELECT COUNT(*) AS PointAggregateDisagreements FROM dbo.Member m
 WHERE Points<>COALESCE((SELECT SUM(Delta) FROM dbo.PointLedger p WHERE p.MemberID=m.MemberID),0);
EXECUTE AS USER='tea_app_member';
SELECT USER_NAME() AS ExecutionIdentity,
 HAS_PERMS_BY_NAME('dbo.Stock','OBJECT','UPDATE') AS DirectStockUpdate,
 HAS_PERMS_BY_NAME('app.order_status','OBJECT','EXECUTE') AS ExecuteLowLevelOrderStatus,
 HAS_PERMS_BY_NAME('app.order_read','OBJECT','EXECUTE') AS ExecuteOrderRead;
REVERT;
