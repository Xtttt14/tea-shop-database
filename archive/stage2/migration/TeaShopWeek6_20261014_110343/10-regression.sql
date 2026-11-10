-- Run on migrated working copy. Every write test is rolled back.
SET NOCOUNT ON;
SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_WARNINGS ON;
SET ANSI_PADDING ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;
SET XACT_ABORT OFF;
IF OBJECT_ID('evidence.MigrationHistory') IS NULL THROW 56100,'Migration required',1;
DECLARE @results TABLE(TestName nvarchar(150),Expected nvarchar(max),Actual nvarchar(max),Passed bit);
DECLARE @name sysname,@before nvarchar(max),@after nvarchar(max),@order nvarchar(max),@sql nvarchar(max),@beforeCount bigint,@afterCount bigint;
DECLARE c CURSOR LOCAL FAST_FORWARD FOR SELECT Name,RecordCount,Payload FROM evidence.Baseline WHERE Name NOT IN ('Permissions','RoleMembership') ORDER BY Name;
OPEN c; FETCH NEXT FROM c INTO @name,@beforeCount,@before;
WHILE @@FETCH_STATUS=0
BEGIN
 SET @order=NULL;
 IF @name='PointExchange' SET @order='ExchangeID';
 ELSE IF @name='v_OrderDetail' SET @order='OrderID,LineNumber';
 ELSE IF @name='v_ProductSales' SET @order='ProductID';
 ELSE IF @name='v_StockAvailable' SET @order='IngredientID';
 ELSE IF @name='v_DailySales' SET @order='SalesDate';
 ELSE SELECT @order=STRING_AGG(CONVERT(nvarchar(max),QUOTENAME(col.name)),',') WITHIN GROUP(ORDER BY ic.key_ordinal)
 FROM sys.indexes i JOIN sys.index_columns ic ON i.object_id=ic.object_id AND i.index_id=ic.index_id
 JOIN sys.columns col ON col.object_id=ic.object_id AND col.column_id=ic.column_id
 WHERE i.object_id=OBJECT_ID('dbo.'+QUOTENAME(@name)) AND i.is_primary_key=1;
 IF @order IS NULL THROW 56101,'Missing relation/key',1;
 SET @sql=N'SELECT @n=COUNT_BIG(*) FROM dbo.'+QUOTENAME(@name)+N'; SELECT @j=(SELECT * FROM dbo.'+QUOTENAME(@name)+N' ORDER BY '+@order+N' FOR JSON PATH,INCLUDE_NULL_VALUES);';
 EXEC sys.sp_executesql @sql,N'@n bigint OUTPUT,@j nvarchar(max) OUTPUT',@n=@afterCount OUTPUT,@j=@after OUTPUT;
 INSERT @results VALUES(@name+' count',CONVERT(nvarchar(30),@beforeCount),CONVERT(nvarchar(30),@afterCount),IIF(@beforeCount=@afterCount,1,0));
 INSERT @results VALUES(@name+' full rows SHA256',CONVERT(varchar(64),HASHBYTES('SHA2_256',@before),2),CONVERT(varchar(64),HASHBYTES('SHA2_256',@after),2),IIF(@before COLLATE Latin1_General_100_BIN2=@after COLLATE Latin1_General_100_BIN2,1,0));
 FETCH NEXT FROM c INTO @name,@beforeCount,@before;
END;
CLOSE c; DEALLOCATE c;
SELECT @before=Payload FROM evidence.Baseline WHERE Name='Permissions';
SELECT @after=(SELECT USER_NAME(grantee_principal_id) Grantee,class,major_id,minor_id,state,permission_name FROM sys.database_permissions ORDER BY grantee_principal_id,class,major_id,minor_id,permission_name FOR JSON PATH,INCLUDE_NULL_VALUES);
INSERT @results VALUES('Explicit permissions',@before,@after,IIF(@before=@after,1,0));
SELECT @before=Payload FROM evidence.Baseline WHERE Name='RoleMembership';
SELECT @after=(SELECT USER_NAME(role_principal_id) RoleName,USER_NAME(member_principal_id) MemberName FROM sys.database_role_members ORDER BY role_principal_id,member_principal_id FOR JSON PATH);
INSERT @results VALUES('Role membership',@before,@after,IIF(@before=@after,1,0));
INSERT @results SELECT 'Active tables','20',CONVERT(nvarchar(20),COUNT(*)),IIF(COUNT(*)=20,1,0) FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo');
INSERT @results SELECT 'Exchange event rows',CONVERT(nvarchar(20),b.RecordCount),CONVERT(nvarchar(20),n.Cnt),IIF(b.RecordCount=n.Cnt,1,0)
 FROM evidence.Baseline b CROSS JOIN(SELECT COUNT_BIG(*) Cnt FROM dbo.PointExchangeEvent)n WHERE b.Name='PointExchange';
INSERT @results SELECT 'Frozen archive rows',b.Payload,(SELECT * FROM archive.PointExchange ORDER BY ExchangeID FOR JSON PATH,INCLUDE_NULL_VALUES),
 IIF(b.Payload=(SELECT * FROM archive.PointExchange ORDER BY ExchangeID FOR JSON PATH,INCLUDE_NULL_VALUES),1,0) FROM evidence.Baseline b WHERE b.Name='PointExchange';
INSERT @results SELECT 'Order receipts','104.20',CONVERT(nvarchar(30),SUM(Payable)),IIF(SUM(Payable)=104.20,1,0) FROM dbo.SalesOrder WHERE Status='COMPLETED';
INSERT @results SELECT 'Sold cups','7',CONVERT(nvarchar(20),SUM(Cups)),IIF(SUM(Cups)=7,1,0) FROM dbo.v_ProductSales;
INSERT @results SELECT 'Order header vs line totals','0 mismatches',CONCAT(COUNT(*),' mismatches'),IIF(COUNT(*)=0,1,0)
 FROM dbo.SalesOrder o OUTER APPLY(SELECT SUM(LineAmount) Amount FROM dbo.OrderItem i WHERE i.OrderID=o.OrderID)d WHERE d.Amount IS NULL OR d.Amount<>o.GoodsAmount;
INSERT @results SELECT 'Stock vs movement ledger','0 mismatches',CONCAT(COUNT(*),' mismatches'),IIF(COUNT(*)=0,1,0)
 FROM dbo.Stock s OUTER APPLY(SELECT SUM(Delta) Qty FROM dbo.StockMovement m WHERE m.IngredientID=s.IngredientID)d WHERE s.OnHand<>COALESCE(d.Qty,0);
-- Legitimate v1.0 writes and read reconstruction, then rollback.
BEGIN TRY
 BEGIN TRAN;
 INSERT dbo.PointExchangeEvent(ExchangeID,ExchangeNo,MemberCouponID,PointsCost) SELECT 990001,'W6-LEGAL',MIN(MemberCouponID),5 FROM dbo.MemberCoupon;
 INSERT @results SELECT 'Legal insert + reconstruction','1',CONVERT(nvarchar(20),COUNT(*)),IIF(COUNT(*)=1,1,0) FROM dbo.PointExchange e JOIN dbo.MemberCoupon c ON c.MemberCouponID=e.MemberCouponID WHERE e.ExchangeID=990001 AND e.MemberID=c.MemberID AND e.CouponID=c.CouponID;
 UPDATE dbo.PointExchangeEvent SET PointsCost=6 WHERE ExchangeID=990001;
 INSERT @results SELECT 'Legal event update','6',CONVERT(nvarchar(20),PointsCost),IIF(PointsCost=6,1,0) FROM dbo.PointExchange WHERE ExchangeID=990001;
 DELETE dbo.PointExchangeEvent WHERE ExchangeID=990001;
 INSERT @results SELECT 'Legal event delete','0',CONVERT(nvarchar(20),COUNT(*)),IIF(COUNT(*)=0,1,0) FROM dbo.PointExchangeEvent WHERE ExchangeID=990001;
 ROLLBACK;
END TRY
BEGIN CATCH
 IF @@TRANCOUNT>0 ROLLBACK;
 THROW;
END CATCH;
DECLARE @cases TABLE(ID int PRIMARY KEY,Label nvarchar(100),Statement nvarchar(max),Expected int);
INSERT @cases VALUES
(1,'Event orphan FK',N'INSERT dbo.PointExchangeEvent VALUES(990001,''W6-FK'',-999,5,''SUCCESS'',''2026-10-10'')',547),
(2,'Event invalid points',N'INSERT dbo.PointExchangeEvent SELECT 990001,''W6-ZERO'',MIN(MemberCouponID),0,''SUCCESS'',''2026-10-10'' FROM dbo.MemberCoupon',547),
(3,'Event duplicate business key',N'INSERT dbo.PointExchangeEvent SELECT 990001,ExchangeNo,MemberCouponID,PointsCost,Status,ExchangedAt FROM dbo.PointExchangeEvent WHERE ExchangeID=(SELECT MIN(ExchangeID) FROM dbo.PointExchangeEvent)',2627),
(4,'Ledger rewired FK',N'INSERT dbo.PointLedger VALUES(990001,1,NULL,-999,''REDEEM'',-1)',547),
(5,'Recipe invalid quantity',N'UPDATE dbo.Recipe SET Quantity=0 WHERE ProductID=1',547),
(6,'Order item invalid quantity',N'UPDATE dbo.OrderItem SET Quantity=0 WHERE OrderID=1',547),
(7,'Frozen archive',N'UPDATE archive.PointExchange SET PointsCost=PointsCost+1',56016),
(8,'Cashier wallet denial',N'EXECUTE AS USER=''demo_cashier''; UPDATE dbo.Member SET Balance=0 WHERE MemberID=1;',229),
(9,'Maker financial denial',N'EXECUTE AS USER=''demo_maker''; SELECT Balance FROM dbo.Member;',229),
(10,'Customer base table denial',N'EXECUTE AS USER=''demo_customer_1''; SELECT * FROM dbo.SalesOrder;',229),
(11,'Rider base table denial',N'EXECUTE AS USER=''demo_rider_5''; SELECT * FROM dbo.Delivery;',229),
(12,'Manager new event denial',N'EXECUTE AS USER=''demo_manager''; DELETE dbo.PointExchangeEvent;',229),
(13,'Customer archive denial',N'EXECUTE AS USER=''demo_customer_1''; SELECT * FROM archive.PointExchange;',229),
(14,'Exchange coupon identity immutable',N'UPDATE c SET MemberID=CASE WHEN c.MemberID=1 THEN 2 ELSE 1 END FROM dbo.MemberCoupon c JOIN dbo.PointExchangeEvent e ON e.MemberCouponID=c.MemberCouponID;',56018),
(15,'Compatibility view read-only',N'UPDATE dbo.PointExchange SET PointsCost=PointsCost+1;',56019);
DECLARE @id int=1,@expected int,@actual int,@label nvarchar(100),@actor sysname=USER_NAME();
WHILE @id<=15
BEGIN
 SELECT @sql=Statement,@expected=Expected,@label=Label FROM @cases WHERE ID=@id;
 SET @actual=0;
 BEGIN TRAN;
 BEGIN TRY EXEC sys.sp_executesql @sql; END TRY
 BEGIN CATCH SET @actual=ERROR_NUMBER(); END CATCH;
 IF USER_NAME()<>@actor REVERT;
 IF @@TRANCOUNT>0 ROLLBACK;
 INSERT @results VALUES(@label,CONVERT(nvarchar(20),@expected),CONVERT(nvarchar(20),@actual),IIF(@expected=@actual,1,0));
 SET @id+=1;
END;
-- Positive permission checks and row isolation in the real execution context.
BEGIN TRY
 EXECUTE AS USER='demo_customer_1';
 SELECT @actual=COUNT(*) FROM dbo.v_MyOrders WHERE MemberID=1;
 IF EXISTS(SELECT 1 FROM dbo.v_MyOrders WHERE MemberID<>1) THROW 56102,'Customer isolation failed',1;
 REVERT;
 INSERT @results VALUES('Customer own orders','3',CONVERT(nvarchar(20),@actual),IIF(@actual=3,1,0));
 EXECUTE AS USER='demo_rider_5';
 SELECT @actual=COUNT(*) FROM dbo.v_MyDelivery WHERE RiderID=5;
 IF EXISTS(SELECT 1 FROM dbo.v_MyDelivery WHERE RiderID<>5) THROW 56103,'Rider isolation failed',1;
 REVERT;
 INSERT @results VALUES('Rider assigned orders','3',CONVERT(nvarchar(20),@actual),IIF(@actual=3,1,0));
 EXECUTE AS USER='demo_maker';
 SELECT @actual=COUNT(*) FROM dbo.v_MakingQueue;
 REVERT;
 INSERT @results VALUES('Maker authorized queue','0',CONVERT(nvarchar(20),@actual),IIF(@actual=0,1,0));
 BEGIN TRAN;
 EXECUTE AS USER='demo_manager';
 UPDATE dbo.Product SET Price=Price+1 WHERE ProductID=1;
 SELECT @actual=COUNT(*) FROM dbo.Product WHERE ProductID=1 AND Price=13;
 REVERT;
 ROLLBACK;
 INSERT @results VALUES('Manager authorized pricing','1',CONVERT(nvarchar(20),@actual),IIF(@actual=1,1,0));
END TRY
BEGIN CATCH
 IF USER_NAME()<>@actor REVERT;
 IF @@TRANCOUNT>0 ROLLBACK;
 THROW;
END CATCH;
SELECT TestName,Expected,Actual,Passed FROM @results ORDER BY TestName;
IF EXISTS(SELECT 1 FROM @results WHERE Passed=0) THROW 56104,'REGRESSION FAILED: inspect expected/actual output',1;
SELECT COUNT(*) AS PassedChecks FROM @results;
SELECT * FROM dbo.v_OrderDetail ORDER BY OrderID,LineNumber;
SELECT * FROM dbo.v_ProductSales ORDER BY ProductID;
SELECT * FROM dbo.v_StockAvailable ORDER BY IngredientID;
PRINT 'ALL WEEK 6 REGRESSION TESTS PASSED';
