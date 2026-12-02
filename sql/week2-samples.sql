-- Run against the freshly seeded v0.1 database.
SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;
GO
USE TeaShopCourse;
GO
SET NOCOUNT ON;
SET XACT_ABORT ON;

BEGIN TRY
 BEGIN TRANSACTION;

 -- The migration baseline has one redemption. Add a second one for the
 -- sample exercise while keeping the wallet, order and migration baseline intact.
 INSERT dbo.MemberCoupon(MemberCouponID,MemberID,CouponID,Status)
 VALUES(905,1,3,'AVAILABLE');
 INSERT dbo.PointExchange(ExchangeID,ExchangeNo,MemberID,CouponID,MemberCouponID,PointsCost,Status,ExchangedAt)
 VALUES(905,'EXCHANGE-WK02',1,3,905,10,'SUCCESS','2026-09-09T16:05:00');
 INSERT dbo.PointLedger(PointID,MemberID,OrderID,ExchangeID,Kind,Delta)
 VALUES(905,1,NULL,905,'REDEEM',-10);
 UPDATE dbo.Member SET Points=Points-10 WHERE MemberID=1;
 IF EXISTS(
  SELECT 1 FROM dbo.Member m OUTER APPLY
   (SELECT SUM(Delta) AS Points FROM dbo.PointLedger WHERE MemberID=m.MemberID) p
  WHERE m.Points<>COALESCE(p.Points,0)
 ) THROW 51420,'Sample balance does not match the points ledger',1;

 DECLARE @tables int=(SELECT COUNT(*) FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo'));
 IF @tables<>20 THROW 51421,'Expected the 20 v0.1 tables',1;

 DECLARE @table sysname,@keys nvarchar(max),@sampleSql nvarchar(max);
 DECLARE samples CURSOR LOCAL FAST_FORWARD FOR
 SELECT t.name,STRING_AGG(QUOTENAME(c.name),N',') WITHIN GROUP(ORDER BY ic.key_ordinal)
 FROM sys.tables t
 JOIN sys.indexes i ON i.object_id=t.object_id AND i.is_primary_key=1
 JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id AND ic.key_ordinal>0
 JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
 WHERE t.schema_id=SCHEMA_ID('dbo')
 GROUP BY t.name
 ORDER BY t.name;

 DECLARE @shown int=0;
 OPEN samples;
 FETCH NEXT FROM samples INTO @table,@keys;
 WHILE @@FETCH_STATUS=0
 BEGIN
  SET @sampleSql=N'SELECT TOP (3) * FROM dbo.'+QUOTENAME(@table)+N' ORDER BY '+@keys+
   N'; IF @@ROWCOUNT<2 THROW 51422,''Expected at least two sample tuples'',1;';
  PRINT @table;
  EXEC sys.sp_executesql @sampleSql;
  SET @shown+=1;
  FETCH NEXT FROM samples INTO @table,@keys;
 END;
 CLOSE samples;
 DEALLOCATE samples;
 IF @shown<>@tables THROW 51423,'A sample table is missing a primary key',1;

 ROLLBACK TRANSACTION;
 PRINT 'PASS: 20 sample tables shown; all sample writes rolled back';
END TRY
BEGIN CATCH
 IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
 THROW;
END CATCH;
