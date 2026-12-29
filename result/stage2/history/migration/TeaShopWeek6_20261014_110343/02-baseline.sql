-- Run ONLY on the restored v0.1 working copy, before migration.sql.
SET NOCOUNT ON;
SET XACT_ABORT ON;
IF OBJECT_ID('evidence.Baseline') IS NOT NULL THROW 56000,'Baseline already captured',1;
IF (SELECT COUNT(*) FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo'))<>20
 THROW 56001,'Expected twenty v0.1 business tables',1;
BEGIN TRAN;
EXEC(N'CREATE SCHEMA evidence AUTHORIZATION dbo');
CREATE TABLE evidence.Baseline(Name sysname PRIMARY KEY, RecordCount bigint NOT NULL, Payload nvarchar(max) NOT NULL);
DECLARE @name sysname,@order nvarchar(max),@sql nvarchar(max),@json nvarchar(max),@count bigint;
DECLARE c CURSOR LOCAL FAST_FORWARD FOR SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') ORDER BY name;
OPEN c; FETCH NEXT FROM c INTO @name;
WHILE @@FETCH_STATUS=0
BEGIN
 SELECT @order=STRING_AGG(CONVERT(nvarchar(max),QUOTENAME(col.name)),',') WITHIN GROUP(ORDER BY ic.key_ordinal)
 FROM sys.indexes i JOIN sys.index_columns ic ON i.object_id=ic.object_id AND i.index_id=ic.index_id
 JOIN sys.columns col ON col.object_id=ic.object_id AND col.column_id=ic.column_id
 WHERE i.object_id=OBJECT_ID('dbo.'+QUOTENAME(@name)) AND i.is_primary_key=1;
 SET @sql=N'SELECT @n=COUNT_BIG(*) FROM dbo.'+QUOTENAME(@name)+N'; SELECT @j=(SELECT * FROM dbo.'+QUOTENAME(@name)+N' ORDER BY '+@order+N' FOR JSON PATH,INCLUDE_NULL_VALUES);';
 EXEC sys.sp_executesql @sql,N'@n bigint OUTPUT,@j nvarchar(max) OUTPUT',@n=@count OUTPUT,@j=@json OUTPUT;
 INSERT evidence.Baseline VALUES(@name,@count,@json);
 FETCH NEXT FROM c INTO @name;
END;
CLOSE c; DEALLOCATE c;
INSERT evidence.Baseline
 SELECT 'v_OrderDetail',COUNT_BIG(*),(SELECT * FROM dbo.v_OrderDetail ORDER BY OrderID,LineNumber FOR JSON PATH,INCLUDE_NULL_VALUES) FROM dbo.v_OrderDetail
 UNION ALL SELECT 'v_ProductSales',COUNT_BIG(*),(SELECT * FROM dbo.v_ProductSales ORDER BY ProductID FOR JSON PATH,INCLUDE_NULL_VALUES) FROM dbo.v_ProductSales
 UNION ALL SELECT 'v_StockAvailable',COUNT_BIG(*),(SELECT * FROM dbo.v_StockAvailable ORDER BY IngredientID FOR JSON PATH,INCLUDE_NULL_VALUES) FROM dbo.v_StockAvailable
 UNION ALL SELECT 'v_DailySales',COUNT_BIG(*),(SELECT * FROM dbo.v_DailySales ORDER BY SalesDate FOR JSON PATH,INCLUDE_NULL_VALUES) FROM dbo.v_DailySales;
SELECT @json=(SELECT USER_NAME(grantee_principal_id) Grantee,class,major_id,minor_id,state,permission_name FROM sys.database_permissions ORDER BY grantee_principal_id,class,major_id,minor_id,permission_name FOR JSON PATH,INCLUDE_NULL_VALUES);
INSERT evidence.Baseline VALUES('Permissions',0,@json);
SELECT @json=(SELECT USER_NAME(role_principal_id) RoleName,USER_NAME(member_principal_id) MemberName FROM sys.database_role_members ORDER BY role_principal_id,member_principal_id FOR JSON PATH);
INSERT evidence.Baseline VALUES('RoleMembership',0,@json);
COMMIT;
SELECT Name,RecordCount,CONVERT(varchar(64),HASHBYTES('SHA2_256',Payload),2) SHA256 FROM evidence.Baseline ORDER BY Name;
SELECT * FROM dbo.v_OrderDetail ORDER BY OrderID,LineNumber;
SELECT * FROM dbo.v_ProductSales ORDER BY ProductID;
SELECT * FROM dbo.v_StockAvailable ORDER BY IngredientID;
PRINT 'BASELINE CAPTURED';
