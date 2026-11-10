SET NOCOUNT ON;
SELECT DB_NAME() AS DatabaseName,CONVERT(varchar(30),SERVERPROPERTY('ProductVersion')) AS ServerVersion;
SELECT (SELECT COUNT(*) FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo')) AS BusinessTables,
 (SELECT COUNT(*) FROM sys.views WHERE schema_id=SCHEMA_ID('dbo')) AS Views,
 (SELECT COUNT(*) FROM sys.database_principals WHERE type='R' AND name LIKE 'tea[_]%') AS BusinessRoles;
SELECT name AS TableName FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') ORDER BY name;
SELECT * FROM dbo.v_DailySales;
SELECT ProductID,Cups,GrossSales FROM dbo.v_ProductSales ORDER BY ProductID;
SELECT MemberID,Balance,Points FROM dbo.Member ORDER BY MemberID;
SELECT IngredientID,OnHand,Reserved FROM dbo.Stock ORDER BY IngredientID;
PRINT 'PASS: database creation and seed inspection';
