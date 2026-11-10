-- v0.1 -> v1.0 / week 6. SQL Server 2019+. No USE: select the restored copy explicitly.
-- Prerequisites: full backup; exclusive maintenance window; week6-baseline.sql completed.
-- No conflict is silently repaired. A failure rolls back all DDL/DML. Do not rerun after success.
-- Week-five traceability: I05 / BR16,39,40 / R22-24,27.
-- Only redundant exchange ownership is decomposed. Issuance limits, multi-exchange
-- cardinality, points posting and the remaining I01-I11 gaps are NOT repaired here.
SET NOCOUNT ON;
SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET XACT_ABORT ON;
IF OBJECT_ID('evidence.Baseline') IS NULL THROW 56010,'Capture baseline on a restored copy first',1;
IF OBJECT_ID('dbo.PointExchange','U') IS NULL OR OBJECT_ID('dbo.PointExchangeEvent') IS NOT NULL
 THROW 56011,'Expected unmigrated v0.1; restore baseline to retry after success',1;
BEGIN TRY
 BEGIN TRAN;
 -- Match the rebuilt week-five physical inventory, including enabled/trusted constraints.
 IF (SELECT COUNT(*) FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo'))<>20
 OR (SELECT COUNT(*) FROM sys.columns c JOIN sys.tables t ON t.object_id=c.object_id WHERE t.schema_id=SCHEMA_ID('dbo'))<>143
 OR (SELECT COUNT(*) FROM sys.foreign_keys WHERE schema_id=SCHEMA_ID('dbo'))<>34
 OR (SELECT COUNT(*) FROM sys.check_constraints WHERE schema_id=SCHEMA_ID('dbo'))<>29
 OR (SELECT COUNT(*) FROM sys.indexes i JOIN sys.tables t ON t.object_id=i.object_id WHERE t.schema_id=SCHEMA_ID('dbo') AND i.is_unique=1 AND i.has_filter=1)<>5
 OR EXISTS(SELECT 1 FROM sys.foreign_keys WHERE schema_id=SCHEMA_ID('dbo') AND (is_disabled=1 OR is_not_trusted=1))
 OR EXISTS(SELECT 1 FROM sys.check_constraints WHERE schema_id=SCHEMA_ID('dbo') AND (is_disabled=1 OR is_not_trusted=1))
  THROW 56020,'Week-five physical baseline differs or constraints are disabled/untrusted; inspect week5-audit output',1;
 -- Locks hold source data stable throughout validation and copying.
 DECLARE @n bigint;
 SELECT @n=COUNT_BIG(*) FROM dbo.PointExchange WITH(TABLOCKX,HOLDLOCK);
 SELECT @n=COUNT_BIG(*) FROM dbo.MemberCoupon WITH(TABLOCKX,HOLDLOCK);
 SELECT @n=COUNT_BIG(*) FROM dbo.PointLedger WITH(TABLOCKX,HOLDLOCK);
 IF EXISTS(SELECT ExchangeID FROM dbo.PointExchange GROUP BY ExchangeID HAVING COUNT(*)>1)
 OR EXISTS(SELECT ExchangeNo FROM dbo.PointExchange GROUP BY ExchangeNo HAVING COUNT(*)>1)
 OR EXISTS(SELECT MemberID,CouponID FROM dbo.MemberCoupon GROUP BY MemberID,CouponID HAVING COUNT(*)>1)
  THROW 56012,'Duplicate identifiers or member/coupon mapping; resolve on a separate reviewed copy',1;
 IF EXISTS(SELECT 1 FROM dbo.PointExchange e LEFT JOIN dbo.MemberCoupon c ON c.MemberCouponID=e.MemberCouponID
   WHERE c.MemberCouponID IS NULL OR c.MemberID<>e.MemberID OR c.CouponID<>e.CouponID)
  THROW 56013,'Exchange ownership/rule conflict; migration refused',1;
 CREATE TABLE dbo.PointExchangeEvent(
  ExchangeID int NOT NULL CONSTRAINT PK_PointExchangeEvent PRIMARY KEY,
  ExchangeNo varchar(30) NOT NULL CONSTRAINT UQ_PointExchangeEvent_No UNIQUE,
  MemberCouponID int NOT NULL CONSTRAINT FK_PointExchangeEvent_MemberCoupon REFERENCES dbo.MemberCoupon(MemberCouponID),
  PointsCost int NOT NULL,
  Status varchar(12) NOT NULL CONSTRAINT DF_PointExchangeEvent_Status DEFAULT 'SUCCESS',
  ExchangedAt datetime2(0) NOT NULL CONSTRAINT DF_PointExchangeEvent_Time DEFAULT SYSDATETIME(),
  CONSTRAINT CK_PointExchangeEvent_Values CHECK(PointsCost>0 AND Status IN ('SUCCESS','CANCELLED'))
 );
 INSERT dbo.PointExchangeEvent(ExchangeID,ExchangeNo,MemberCouponID,PointsCost,Status,ExchangedAt)
 SELECT ExchangeID,ExchangeNo,MemberCouponID,PointsCost,Status,ExchangedAt FROM dbo.PointExchange;
 -- Find the system-named incoming FK by metadata; never assume its generated name.
 DECLARE @drop nvarchar(max)=N'';
 SELECT @drop=@drop+N'ALTER TABLE dbo.PointLedger DROP CONSTRAINT '+QUOTENAME(name)+N';'
 FROM sys.foreign_keys WHERE parent_object_id=OBJECT_ID('dbo.PointLedger') AND referenced_object_id=OBJECT_ID('dbo.PointExchange');
 IF @drop=N'' THROW 56014,'Missing expected PointLedger -> PointExchange FK',1;
 EXEC sys.sp_executesql @drop;
 ALTER TABLE dbo.PointLedger WITH CHECK ADD CONSTRAINT FK_PointLedger_ExchangeEvent
 FOREIGN KEY(ExchangeID) REFERENCES dbo.PointExchangeEvent(ExchangeID);
 IF SCHEMA_ID('archive') IS NOT NULL THROW 56015,'Archive schema already exists; inspect initial state',1;
 EXEC(N'CREATE SCHEMA archive AUTHORIZATION dbo');
 ALTER SCHEMA archive TRANSFER dbo.PointExchange;
 -- Read compatibility only: v1.0 INSERT/UPDATE/DELETE must address PointExchangeEvent.
 EXEC(N'CREATE VIEW dbo.PointExchange AS
 SELECT e.ExchangeID,e.ExchangeNo,c.MemberID,c.CouponID,e.MemberCouponID,
 e.PointsCost,e.Status,e.ExchangedAt
 FROM dbo.PointExchangeEvent e JOIN dbo.MemberCoupon c ON c.MemberCouponID=e.MemberCouponID;');
 EXEC(N'CREATE TRIGGER dbo.TR_PointExchange_ReadOnly ON dbo.PointExchange
 INSTEAD OF INSERT,UPDATE,DELETE AS THROW 56019,''Use PointExchangeEvent for v1.0 writes; compatibility view is read-only'',1;');
 -- A used exchange's issued coupon is an identity, not a transferable template.
 EXEC(N'CREATE TRIGGER dbo.TR_MemberCoupon_ExchangeIdentity ON dbo.MemberCoupon
 AFTER UPDATE AS
 IF EXISTS(SELECT 1 FROM inserted i JOIN deleted d ON d.MemberCouponID=i.MemberCouponID
 JOIN dbo.PointExchangeEvent e ON e.MemberCouponID=i.MemberCouponID
 WHERE i.MemberID<>d.MemberID OR i.CouponID<>d.CouponID)
 THROW 56018,''Issued coupon ownership/rule is immutable after an exchange'',1;');
 -- Frozen old rows are evidence, not a second source of truth.
 EXEC(N'CREATE TRIGGER archive.TR_PointExchange_Frozen ON archive.PointExchange
 INSTEAD OF INSERT,UPDATE,DELETE AS THROW 56016,''Archived v0.1 rows are read-only'',1;');
 IF EXISTS(SELECT * FROM archive.PointExchange EXCEPT SELECT * FROM dbo.PointExchange)
 OR EXISTS(SELECT * FROM dbo.PointExchange EXCEPT SELECT * FROM archive.PointExchange)
  THROW 56017,'Lossless reconstruction failed',1;
 CREATE TABLE evidence.MigrationHistory(Version varchar(20) PRIMARY KEY,AppliedAt datetime2(0) NOT NULL,Description nvarchar(300) NOT NULL);
 INSERT evidence.MigrationHistory VALUES('v1.0-week6',SYSDATETIME(),N'PointExchange decomposed into PointExchangeEvent + existing MemberCoupon; old rows archived; read view retained.');
 COMMIT;
 PRINT 'MIGRATION PASSED: 20 active tables, 1 archive table, 11 views; original identifiers preserved';
END TRY
BEGIN CATCH
 IF @@TRANCOUNT>0 ROLLBACK;
 THROW;
END CATCH;
