-- Read-only supplementary redundancy review. No DDL, DML, or identity changes.
-- Run against TeaShopApp_20261014_MVP2; old baseline catalogs are read explicitly.
SET NOCOUNT ON;
IF DB_NAME()<>'TeaShopApp_20261014_MVP2'
 THROW 57210,'Select TeaShopApp_20261014_MVP2 for this review.',1;
SELECT DB_NAME() AS InspectedDatabase, SYSDATETIME() AS ObservedAt;

SELECT 'v0.1' AS Version,s.name AS SchemaName,COUNT(*) AS TableCount
FROM TeaShopWeek6_20261014_Aligned_v01.sys.tables t
JOIN TeaShopWeek6_20261014_Aligned_v01.sys.schemas s ON s.schema_id=t.schema_id
WHERE s.name IN ('dbo','app') GROUP BY s.name
UNION ALL
SELECT 'v1.0',s.name,COUNT(*)
FROM TeaShopWeek6_20261014_Aligned_v10.sys.tables t
JOIN TeaShopWeek6_20261014_Aligned_v10.sys.schemas s ON s.schema_id=t.schema_id
WHERE s.name IN ('dbo','app') GROUP BY s.name
UNION ALL
SELECT 'application',s.name,COUNT(*) FROM sys.tables t
JOIN sys.schemas s ON s.schema_id=t.schema_id
WHERE s.name IN ('dbo','app') GROUP BY s.name;

-- Catalog presence: zero means absent, not an empty table.
SELECT v.Version,x.TableName,
 CASE WHEN OBJECT_ID(v.DatabaseName+'.app.'+x.TableName,'U') IS NULL THEN 0 ELSE 1 END AS ExistsInAppSchema
FROM (VALUES ('v0.1','TeaShopWeek6_20261014_Aligned_v01'),
 ('v1.0','TeaShopWeek6_20261014_Aligned_v10'),
 ('application','TeaShopApp_20261014_MVP2')) v(Version,DatabaseName)
CROSS JOIN (VALUES ('AppAccount'),('OrderContext'),('OperationEvent'),('AccountPermission')) x(TableName);

-- Check the original dbo facts in BOTH original baselines, not just the application copy.
WITH OriginalColumns AS (
 SELECT 'v0.1' AS Version,t.name AS TableName,c.name AS ColumnName
 FROM TeaShopWeek6_20261014_Aligned_v01.sys.tables t
 JOIN TeaShopWeek6_20261014_Aligned_v01.sys.schemas s ON s.schema_id=t.schema_id
 JOIN TeaShopWeek6_20261014_Aligned_v01.sys.columns c ON c.object_id=t.object_id
 WHERE s.name='dbo'
 UNION ALL
 SELECT 'v1.0',t.name,c.name
 FROM TeaShopWeek6_20261014_Aligned_v10.sys.tables t
 JOIN TeaShopWeek6_20261014_Aligned_v10.sys.schemas s ON s.schema_id=t.schema_id
 JOIN TeaShopWeek6_20261014_Aligned_v10.sys.columns c ON c.object_id=t.object_id
 WHERE s.name='dbo'
)
SELECT CAST(v.Version AS varchar(8)) AS Version,CAST(x.TableName AS varchar(24)) AS TableName,
 CAST(x.ColumnName AS varchar(24)) AS ColumnName,CASE WHEN c.ColumnName IS NULL THEN 0 ELSE 1 END AS ExistsInOriginalDbo
FROM (VALUES ('v0.1'),('v1.0')) v(Version)
CROSS JOIN (VALUES ('Member','Phone'),('Member','DisplayName'),('Member','Points'),('Member','Balance'),
 ('Stock','OnHand'),('Stock','Reserved'),('OrderItem','UnitPrice'),('OrderItem','ProductName'),
 ('OrderItem','CupSize'),('SalesOrder','CreatedAt'),('SalesOrder','Channel'),('SalesOrder','MemberID'),
 ('Employee','Job'),('StockMovement','EmployeeID'),('PointLedger','Delta'),
 ('SalesOrder','PointsDecisionSource'),('SalesOrder','PointsAwardSnapshot')) x(TableName,ColumnName)
LEFT JOIN OriginalColumns c ON c.Version=v.Version AND c.TableName=x.TableName AND c.ColumnName=x.ColumnName
ORDER BY v.Version,x.TableName,x.ColumnName;

SELECT s.name AS SchemaName,t.name AS TableName,c.name AS ColumnName,
 ty.name AS TypeName,c.is_nullable,dc.definition AS DefaultDefinition
FROM sys.tables t JOIN sys.schemas s ON s.schema_id=t.schema_id
JOIN sys.columns c ON c.object_id=t.object_id
JOIN sys.types ty ON ty.user_type_id=c.user_type_id
LEFT JOIN sys.default_constraints dc ON dc.object_id=c.default_object_id
WHERE (s.name='app' AND t.name IN ('AppAccount','OrderContext','OperationEvent','AccountPermission')
 AND c.name IN ('Phone','DisplayName','MemberID','EmployeeID','ActorAccountID','CreatedAt',
 'PointsDecisionSource','PointsOptIn','PointsPolicyCode','PointsAwardSnapshot','PermissionCode'))
 OR (s.name='dbo' AND ((t.name='Member' AND c.name IN ('Phone','DisplayName','Points','Balance'))
 OR (t.name='Stock' AND c.name IN ('OnHand','Reserved'))
 OR (t.name='OrderItem' AND c.name IN ('ProductName','CupSize','UnitPrice'))
 OR (t.name='SalesOrder' AND c.name IN ('CreatedAt','Channel','MemberID'))
 OR (t.name='Employee' AND c.name='Job')))
ORDER BY s.name,t.name,c.column_id;

SELECT 'D01' AS ReviewID,COUNT_BIG(*) AS LinkedAccounts,
 COALESCE(SUM(CASE WHEN a.Phone=m.Phone THEN 1 ELSE 0 END),0) AS EqualPhoneCopies,
 COALESCE(SUM(CASE WHEN a.DisplayName=m.DisplayName THEN 1 ELSE 0 END),0) AS EqualNameCopies,
 COALESCE(SUM(CASE WHEN a.Phone IS NULL OR a.Phone<>m.Phone OR a.DisplayName IS NULL
 OR a.DisplayName<>m.DisplayName THEN 1 ELSE 0 END),0) AS MissingOrDifferentCurrentCopies
FROM app.AppAccount a JOIN dbo.Member m ON m.MemberID=a.MemberID;

SELECT 'D02_D03' AS ReviewID,COUNT_BIG(*) AS ApplicationOrders,
 COALESCE(SUM(CASE WHEN c.PointsDecisionSource=CASE WHEN o.MemberID IS NULL THEN 'NON_MEMBER'
 WHEN o.Channel='ONLINE' THEN 'ONLINE_AUTO' WHEN o.Channel='COUNTER' THEN 'COUNTER_EXPLICIT'
 ELSE 'UNKNOWN' END THEN 1 ELSE 0 END),0) AS SourcesMatchCurrentClassification,
 COALESCE(SUM(CASE WHEN c.CreatedAt=o.CreatedAt THEN 1 ELSE 0 END),0) AS EqualCreationTimes
FROM app.OrderContext c JOIN dbo.SalesOrder o ON o.OrderID=c.OrderID;

SELECT 'D04' AS ReviewID,COUNT_BIG(*) AS Events,
 COALESCE(SUM(CASE WHEN e.EmployeeID=a.EmployeeID OR (e.EmployeeID IS NULL AND a.EmployeeID IS NULL)
 THEN 1 ELSE 0 END),0) AS MatchesCurrentAccountEmployee
FROM app.OperationEvent e JOIN app.AppAccount a ON a.AccountID=e.ActorAccountID;

SELECT 'D05' AS ReviewID,
 (SELECT COUNT_BIG(*) FROM dbo.Stock s WHERE
 s.OnHand<>COALESCE((SELECT SUM(Delta) FROM dbo.StockMovement m WHERE m.IngredientID=s.IngredientID),0)
 OR s.Reserved<>COALESCE((SELECT SUM(ReservedQuantity) FROM dbo.StockReservation r
 WHERE r.IngredientID=s.IngredientID AND r.Status='RESERVED'),0)) AS StockAggregateDifferences,
 (SELECT COUNT_BIG(*) FROM dbo.Member m WHERE m.Points<>COALESCE((SELECT SUM(Delta)
 FROM dbo.PointLedger p WHERE p.MemberID=m.MemberID),0)) AS PointAggregateDifferences,
 (SELECT COUNT_BIG(*) FROM dbo.Member m WHERE m.Balance<>COALESCE((SELECT SUM(Delta)
 FROM dbo.WalletLedger w WHERE w.MemberID=m.MemberID),0)) AS WalletAggregateDifferences,
 (SELECT COUNT_BIG(*) FROM dbo.PointLedger p JOIN app.OrderContext c ON c.OrderID=p.OrderID
 WHERE p.Kind='EARN' AND p.Delta<>c.PointsAwardSnapshot) AS EarnSnapshotDifferences;

SELECT 'D06' AS ReviewID,e.Job,p.PermissionCode,COUNT_BIG(*) AS Assignments
FROM app.AccountPermission p JOIN app.AppAccount a ON a.AccountID=p.AccountID
JOIN dbo.Employee e ON e.EmployeeID=a.EmployeeID
GROUP BY e.Job,p.PermissionCode ORDER BY e.Job,p.PermissionCode;

SELECT OBJECT_SCHEMA_NAME(parent_object_id) AS SchemaName,OBJECT_NAME(parent_object_id) AS TableName,
 name,definition,is_disabled,is_not_trusted
FROM sys.check_constraints WHERE OBJECT_SCHEMA_NAME(parent_object_id)='app'
AND OBJECT_NAME(parent_object_id) IN ('AppAccount','OrderContext','OperationEvent','AccountPermission');
SELECT OBJECT_SCHEMA_NAME(parent_id) AS SchemaName,OBJECT_NAME(parent_id) AS ParentObject,
 name AS TriggerName,is_disabled FROM sys.triggers
WHERE parent_id IN (OBJECT_ID('app.AppAccount'),OBJECT_ID('app.OrderContext'),
 OBJECT_ID('app.OperationEvent'),OBJECT_ID('dbo.Member'));
