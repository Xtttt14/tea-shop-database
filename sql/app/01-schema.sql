-- Application increment on a disposable, migrated v1.0 copy. Never run on evidence DB.
SET XACT_ABORT ON;
IF OBJECT_ID('dbo.PointExchangeEvent','U') IS NULL THROW 57000,'Expected v1.0 database',1;
IF SCHEMA_ID('app') IS NOT NULL THROW 57001,'Application already installed',1;
BEGIN TRAN;
EXEC('CREATE SCHEMA app AUTHORIZATION dbo');
CREATE TABLE app.AppAccount(
 AccountID int IDENTITY PRIMARY KEY,LoginName nvarchar(80) NOT NULL UNIQUE,
 PasswordHash nvarchar(255) NOT NULL,AccountType varchar(12) NOT NULL,
 MemberID int NULL REFERENCES dbo.Member,EmployeeID int NULL REFERENCES dbo.Employee,
 IsActive bit NOT NULL DEFAULT 1,
 CreatedAt datetime2(0) NOT NULL DEFAULT SYSDATETIME(),
 CHECK((AccountType='CUSTOMER' AND EmployeeID IS NULL)
 OR (AccountType='EMPLOYEE' AND EmployeeID IS NOT NULL AND MemberID IS NULL))
);
CREATE UNIQUE INDEX UX_AppAccount_Member ON app.AppAccount(MemberID) WHERE MemberID IS NOT NULL;
CREATE UNIQUE INDEX UX_AppAccount_Employee ON app.AppAccount(EmployeeID) WHERE EmployeeID IS NOT NULL;
CREATE TABLE app.AccountPermission(
 AccountID int NOT NULL REFERENCES app.AppAccount,PermissionCode varchar(20) NOT NULL,
 PRIMARY KEY(AccountID,PermissionCode),CHECK(PermissionCode IN('CASHIER','MAKE','MANAGE'))
);
CREATE TABLE app.OrderContext(
 OrderID int PRIMARY KEY REFERENCES dbo.SalesOrder,CreatedByAccountID int NOT NULL REFERENCES app.AppAccount,
 PointsOptIn bit NOT NULL,
 PointsPolicyCode varchar(12) NOT NULL DEFAULT 'P1',PointsAwardSnapshot int NOT NULL,
 Revision int NOT NULL DEFAULT 1,
 CHECK(PointsAwardSnapshot>=0 AND (PointsOptIn=1 OR PointsAwardSnapshot=0)),
 CHECK(Revision>0)
);
CREATE TABLE app.RequestDedup(
 ActorAccountID int NOT NULL REFERENCES app.AppAccount,Operation varchar(40) NOT NULL,
 RequestKey varchar(80) NOT NULL,RequestHash varchar(64) NOT NULL,ResultJson nvarchar(max) NOT NULL,
 CreatedAt datetime2(0) NOT NULL DEFAULT SYSDATETIME(),
 PRIMARY KEY(ActorAccountID,Operation,RequestKey),CHECK(ISJSON(ResultJson)=1)
);
CREATE TABLE app.OperationEvent(
 EventID bigint IDENTITY PRIMARY KEY,ActorAccountID int NOT NULL REFERENCES app.AppAccount,
 OrderID int NULL REFERENCES dbo.SalesOrder,
 Operation varchar(40) NOT NULL,BeforeStatus varchar(16) NULL,AfterStatus varchar(16) NULL,
 Reason nvarchar(200) NOT NULL,RequestID varchar(40) NOT NULL,
 CreatedAt datetime2(0) NOT NULL DEFAULT SYSDATETIME()
);
COMMIT;
