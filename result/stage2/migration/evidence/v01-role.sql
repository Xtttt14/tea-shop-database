SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;
GO
USE TeaShopWeek6_20261014_Aligned_v01;
GO
IF DATABASE_PRINCIPAL_ID('tea_cashier') IS NULL CREATE ROLE tea_cashier;
IF DATABASE_PRINCIPAL_ID('tea_maker') IS NULL CREATE ROLE tea_maker;
IF DATABASE_PRINCIPAL_ID('tea_stock') IS NULL CREATE ROLE tea_stock;
IF DATABASE_PRINCIPAL_ID('tea_manager') IS NULL CREATE ROLE tea_manager;
GRANT SELECT ON dbo.v_Menu TO tea_cashier;
GRANT SELECT ON dbo.v_OrderSummary TO tea_cashier;
GRANT SELECT ON dbo.v_MakingQueue TO tea_maker;
GRANT SELECT ON dbo.v_StockAvailable TO tea_stock;
GRANT SELECT ON dbo.Ingredient TO tea_stock;
GRANT SELECT ON dbo.StockMovement TO tea_stock;
GRANT SELECT ON dbo.v_Menu TO tea_manager;
GRANT SELECT ON dbo.v_OrderSummary TO tea_manager;
GRANT SELECT ON dbo.v_DailySales TO tea_manager;
GRANT SELECT ON dbo.v_ProductSales TO tea_manager;
GRANT SELECT ON dbo.v_StockAvailable TO tea_manager;
GRANT INSERT, UPDATE ON dbo.Product TO tea_manager;
GRANT SELECT ON dbo.Product TO tea_manager;
GRANT SELECT, INSERT, UPDATE ON dbo.Coupon TO tea_manager;
GRANT SELECT, INSERT, UPDATE ON dbo.Promotion TO tea_manager;
-- Financial/stock/order writes span tables; no direct writes for operational roles.
-- Do not grant db_owner or db_datawriter to these roles.
IF DATABASE_PRINCIPAL_ID('demo_cashier') IS NULL CREATE USER demo_cashier WITHOUT LOGIN;
IF DATABASE_PRINCIPAL_ID('demo_maker') IS NULL CREATE USER demo_maker WITHOUT LOGIN;
IF DATABASE_PRINCIPAL_ID('demo_stock') IS NULL CREATE USER demo_stock WITHOUT LOGIN;
IF DATABASE_PRINCIPAL_ID('demo_manager') IS NULL CREATE USER demo_manager WITHOUT LOGIN;
ALTER ROLE tea_cashier ADD MEMBER demo_cashier;
ALTER ROLE tea_maker ADD MEMBER demo_maker;
ALTER ROLE tea_stock ADD MEMBER demo_stock;
ALTER ROLE tea_manager ADD MEMBER demo_manager;
GO


-- Complete the week-1 business role list. These users have no external login.
IF DATABASE_PRINCIPAL_ID('tea_customer') IS NULL CREATE ROLE tea_customer;
IF DATABASE_PRINCIPAL_ID('tea_rider') IS NULL CREATE ROLE tea_rider;
IF DATABASE_PRINCIPAL_ID('tea_dba') IS NULL CREATE ROLE tea_dba;
GRANT SELECT ON dbo.v_Menu TO tea_customer;
GRANT SELECT ON dbo.v_MyOrders TO tea_customer;
GRANT SELECT ON dbo.v_MyWallet TO tea_customer;
GRANT SELECT ON dbo.v_MyDelivery TO tea_rider;
GRANT SELECT ON dbo.v_OrderDetail TO tea_cashier;
GRANT SELECT ON dbo.v_OrderDetail TO tea_manager;
-- Trusted technical maintenance role, never granted to operational staff.
GRANT VIEW DEFINITION TO tea_dba;
GRANT CREATE TABLE, CREATE VIEW TO tea_dba;
GRANT ALTER ON SCHEMA::dbo TO tea_dba;
GRANT ALTER ANY ROLE, ALTER ANY USER TO tea_dba;
IF DATABASE_PRINCIPAL_ID('demo_customer_1') IS NULL CREATE USER demo_customer_1 WITHOUT LOGIN;
IF DATABASE_PRINCIPAL_ID('demo_customer_2') IS NULL CREATE USER demo_customer_2 WITHOUT LOGIN;
IF DATABASE_PRINCIPAL_ID('demo_rider_5') IS NULL CREATE USER demo_rider_5 WITHOUT LOGIN;
IF DATABASE_PRINCIPAL_ID('demo_rider_999') IS NULL CREATE USER demo_rider_999 WITHOUT LOGIN;
IF DATABASE_PRINCIPAL_ID('demo_dba') IS NULL CREATE USER demo_dba WITHOUT LOGIN;
ALTER ROLE tea_customer ADD MEMBER demo_customer_1;
ALTER ROLE tea_customer ADD MEMBER demo_customer_2;
ALTER ROLE tea_rider ADD MEMBER demo_rider_5;
ALTER ROLE tea_rider ADD MEMBER demo_rider_999;
ALTER ROLE tea_dba ADD MEMBER demo_dba;
GO
SET NOCOUNT ON;
SET XACT_ABORT OFF;
-- Success and row-isolation checks under the real database execution identity.
DECLARE @checks TABLE(ID int PRIMARY KEY,UserName sysname,Statement nvarchar(max));
INSERT @checks VALUES
(1,'demo_cashier',N'SELECT USER_NAME() AS Actor,COUNT(*) AS MenuRows FROM dbo.v_Menu;'),
(2,'demo_maker',N'SELECT USER_NAME() AS Actor,COUNT(*) AS QueueRows FROM dbo.v_MakingQueue;'),
(3,'demo_stock',N'SELECT USER_NAME() AS Actor,COUNT(*) AS StockRows FROM dbo.v_StockAvailable;'),
(4,'demo_manager',N'SELECT USER_NAME() AS Actor,* FROM dbo.v_DailySales;'),
(5,'demo_customer_1',N'SELECT USER_NAME() AS Actor,* FROM dbo.v_MyOrders;
 IF EXISTS(SELECT 1 FROM dbo.v_MyOrders WHERE MemberID<>1) OR (SELECT COUNT(*) FROM dbo.v_MyOrders)<>3 THROW 51701,''Customer 1 isolation failed'',1;
 SELECT USER_NAME() AS Actor,* FROM dbo.v_MyWallet;
 IF (SELECT COUNT(*) FROM dbo.v_MyWallet WHERE MemberID=1)<>1 THROW 51701,''Wallet isolation failed'',1;'),
(6,'demo_customer_2',N'SELECT USER_NAME() AS Actor,* FROM dbo.v_MyOrders;
 IF EXISTS(SELECT 1 FROM dbo.v_MyOrders WHERE MemberID<>2) OR (SELECT COUNT(*) FROM dbo.v_MyOrders)<>2 THROW 51701,''Customer 2 isolation failed'',1;'),
(7,'demo_rider_5',N'SELECT USER_NAME() AS Actor,OrderID,RiderID,Status FROM dbo.v_MyDelivery;
 IF EXISTS(SELECT 1 FROM dbo.v_MyDelivery WHERE RiderID<>5) OR (SELECT COUNT(*) FROM dbo.v_MyDelivery)<>3 THROW 51701,''Rider 5 isolation failed'',1;'),
(8,'demo_rider_999',N'SELECT USER_NAME() AS Actor,COUNT(*) AS AssignedDeliveries FROM dbo.v_MyDelivery;
 IF EXISTS(SELECT 1 FROM dbo.v_MyDelivery) THROW 51701,''Unassigned rider can see deliveries'',1;'),
(9,'demo_dba',N'SELECT USER_NAME() AS Actor,HAS_PERMS_BY_NAME(DB_NAME(),''DATABASE'',''VIEW DEFINITION'') AS CanInspectSchema;
 IF HAS_PERMS_BY_NAME(DB_NAME(),''DATABASE'',''VIEW DEFINITION'')<>1 THROW 51701,''DBA maintenance permission missing'',1;');
DECLARE @i int=1,@user sysname,@stmt nvarchar(max),@command nvarchar(max);
WHILE @i<=9
BEGIN
 SELECT @user=UserName,@stmt=Statement FROM @checks WHERE ID=@i;
 SET @command=N'EXECUTE AS USER='+QUOTENAME(@user,'''')+N'; BEGIN TRY '+@stmt+N' END TRY BEGIN CATCH REVERT; THROW; END CATCH; REVERT;';
 EXEC sys.sp_executesql @command;
 SET @i+=1;
END;
BEGIN TRY
 BEGIN TRANSACTION;
 EXECUTE AS USER='demo_manager';
 UPDATE dbo.Product SET Price=Price+1 WHERE ProductID=1;
 SELECT USER_NAME() AS Actor,ProductID,Price FROM dbo.Product WHERE ProductID=1;
 REVERT;
 IF (SELECT Price FROM dbo.Product WHERE ProductID=1)<>13 THROW 51702,'Manager price update failed',1;
 ROLLBACK;
END TRY
BEGIN CATCH
 IF USER_NAME()='demo_manager' REVERT;
 IF @@TRANCOUNT>0 ROLLBACK;
 THROW;
END CATCH;
-- Unexpected success also rolls back, so permission tests cannot corrupt data.
DECLARE @denials TABLE(ID int PRIMARY KEY,UserName sysname,Statement nvarchar(max));
INSERT @denials VALUES
(1,'demo_cashier',N'UPDATE dbo.Member SET Balance=0 WHERE MemberID=1;'),
(2,'demo_maker',N'SELECT Balance FROM dbo.Member;'),
(3,'demo_maker',N'SELECT * FROM dbo.v_DailySales;'),
(4,'demo_stock',N'SELECT Balance FROM dbo.Member;'),
(5,'demo_customer_1',N'SELECT * FROM dbo.SalesOrder;'),
(6,'demo_rider_5',N'SELECT * FROM dbo.Delivery;');
SET @i=1;
WHILE @i<=6
BEGIN
 SELECT @user=UserName,@stmt=Statement FROM @denials WHERE ID=@i;
 DECLARE @error int=0;
 BEGIN TRANSACTION;
 SET @command=N'EXECUTE AS USER='+QUOTENAME(@user,'''')+N'; BEGIN TRY '+@stmt+N' END TRY BEGIN CATCH SET @err=ERROR_NUMBER(); END CATCH; REVERT;';
 EXEC sys.sp_executesql @command,N'@err int OUTPUT',@err=@error OUTPUT;
 ROLLBACK;
 SELECT @user AS DeniedUser,@error AS ActualError,229 AS ExpectedError;
 IF @error<>229 THROW 51703,'Unauthorized operation did not fail with error 229',1;
 SET @i+=1;
END;
PRINT 'PASS: seven roles / authorized reads and write / customer and rider isolation / six denials';
GO
