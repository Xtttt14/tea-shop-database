-- v2.0 additive migration for an application database. Run through manage.py.
IF OBJECT_ID('app.AccessTicket','U') IS NULL THROW 57300,'Install v1.0 application first',1;
IF OBJECT_ID('app.Stage3Version','U') IS NOT NULL THROW 57300,'v2.0 is already installed',1;
CREATE TABLE app.Stage3Version(VersionCode varchar(12) PRIMARY KEY, InstalledAt datetime2(0) NOT NULL DEFAULT SYSDATETIME());
CREATE TABLE dbo.ProductCategory(
 CategoryID int PRIMARY KEY, ParentID int NULL REFERENCES dbo.ProductCategory,
 CategoryName nvarchar(40) NOT NULL UNIQUE, CHECK(ParentID IS NULL OR CategoryID<>ParentID)
);
CREATE TABLE app.ProductClassification(
 ProductID int PRIMARY KEY REFERENCES dbo.Product ON DELETE CASCADE,
 CategoryID int NOT NULL REFERENCES dbo.ProductCategory
);
CREATE TABLE app.IngredientPolicy(
 IngredientID int PRIMARY KEY REFERENCES dbo.Ingredient ON DELETE CASCADE,
 IngredientGroup nvarchar(20) NOT NULL, Target decimal(12,3) NOT NULL CHECK(Target>=0)
);
CREATE TABLE app.OrderPricing(
 OrderID int PRIMARY KEY REFERENCES dbo.SalesOrder,
 DiscountRate decimal(5,4) NOT NULL CHECK(DiscountRate BETWEEN 0 AND 1)
);
CREATE TABLE app.StockAudit(
 AuditID bigint IDENTITY PRIMARY KEY, IngredientID int NOT NULL,
 BeforeQuantity decimal(12,3), AfterQuantity decimal(12,3), QuantityDelta decimal(12,3) NOT NULL,
 BeforeReserved decimal(12,3), AfterReserved decimal(12,3),
 Operation varchar(12) NOT NULL, EmployeeID int NULL REFERENCES dbo.Employee, AccountID int NULL REFERENCES app.AppAccount,
 SqlOperator sysname NOT NULL, OccurredAt datetime2(3) NOT NULL DEFAULT SYSDATETIME()
);
CREATE TABLE app.Restock(
 RestockID int IDENTITY PRIMARY KEY, EmployeeID int NOT NULL REFERENCES dbo.Employee,
 Status varchar(12) NOT NULL DEFAULT 'PENDING' CHECK(Status IN('PENDING','RECEIVED')),
 Note nvarchar(200) NOT NULL, CreatedAt datetime2(0) NOT NULL DEFAULT SYSDATETIME(), ReceivedAt datetime2(0),
 CHECK((Status='PENDING' AND ReceivedAt IS NULL) OR (Status='RECEIVED' AND ReceivedAt IS NOT NULL))
);
CREATE TABLE app.RestockLine(
 RestockID int NOT NULL REFERENCES app.Restock, IngredientID int NOT NULL REFERENCES dbo.Ingredient,
 Quantity decimal(12,3) NOT NULL CHECK(Quantity>0), PRIMARY KEY(RestockID,IngredientID)
);
CREATE TABLE app.StaffPermissionAudit(
 ChangeID bigint IDENTITY PRIMARY KEY, ManagerAccountID int NOT NULL REFERENCES app.AppAccount,
 StaffAccountID int NOT NULL REFERENCES app.AppAccount, BeforeCashier bit NOT NULL, BeforeMake bit NOT NULL,
 AfterCashier bit NOT NULL, AfterMake bit NOT NULL, ChangedAt datetime2(0) NOT NULL DEFAULT SYSDATETIME()
);
