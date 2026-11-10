-- One-way, transactional increment for the already installed application copy.
-- Profiles are retained in Member; abort if duplicate copies disagree.
SET XACT_ABORT ON;
IF OBJECT_ID('app.AppAccount') IS NULL THROW 57300,'Application v1 is required',1;
IF COL_LENGTH('app.AppAccount','Phone') IS NULL THROW 57301,'Already upgraded',1;
BEGIN TRAN;
IF EXISTS(SELECT 1 FROM app.AppAccount a JOIN dbo.Member m ON m.MemberID=a.MemberID
 WHERE a.Phone<>m.Phone OR a.DisplayName<>m.DisplayName)
 THROW 57302,'Profile copies disagree: reconcile explicitly before upgrade',1;
IF EXISTS(SELECT 1 FROM app.AppAccount WHERE AccountType='CUSTOMER' AND MemberID IS NULL)
 THROW 57303,'Unbound enrollment profiles must complete first login before this upgrade',1;
DECLARE @sql nvarchar(max)='';
SELECT @sql+=N'ALTER TABLE app.AppAccount DROP CONSTRAINT '+QUOTENAME(name)+';'
 FROM sys.check_constraints WHERE parent_object_id=OBJECT_ID('app.AppAccount');
EXEC sys.sp_executesql @sql;
DROP INDEX UX_AppAccount_Phone ON app.AppAccount;
ALTER TABLE app.AppAccount DROP COLUMN Phone,DisplayName;
ALTER TABLE app.AppAccount ADD CONSTRAINT CK_Account_Identity CHECK(
 (AccountType='CUSTOMER' AND EmployeeID IS NULL) OR
 (AccountType='EMPLOYEE' AND EmployeeID IS NOT NULL AND MemberID IS NULL));
SET @sql='';
SELECT @sql+=N'ALTER TABLE app.OrderContext DROP CONSTRAINT '+QUOTENAME(name)+';'
 FROM sys.check_constraints WHERE parent_object_id=OBJECT_ID('app.OrderContext')
 AND definition LIKE '%PointsDecisionSource%';
SELECT @sql+=N'ALTER TABLE app.OrderContext DROP CONSTRAINT '+QUOTENAME(name)+';'
 FROM sys.default_constraints WHERE parent_object_id=OBJECT_ID('app.OrderContext') AND COL_NAME(parent_object_id,parent_column_id)='CreatedAt';
EXEC sys.sp_executesql @sql;
ALTER TABLE app.OrderContext DROP COLUMN PointsDecisionSource,CreatedAt;
SET @sql='';
SELECT @sql+=N'ALTER TABLE app.OperationEvent DROP CONSTRAINT '+QUOTENAME(f.name)+';'
 FROM sys.foreign_keys f JOIN sys.foreign_key_columns c ON f.object_id=c.constraint_object_id
 WHERE f.parent_object_id=OBJECT_ID('app.OperationEvent') AND COL_NAME(c.parent_object_id,c.parent_column_id)='EmployeeID';
EXEC sys.sp_executesql @sql;
ALTER TABLE app.OperationEvent DROP COLUMN EmployeeID;
INSERT evidence.MigrationHistory(Version,AppliedAt,Description) VALUES('app-v2',SYSDATETIME(),N'Canonical Member profiles; compact order context; immutable account mappings');
COMMIT;
