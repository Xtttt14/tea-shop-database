-- Short-lived server-issued capability, not a second copy of customer profile.
IF OBJECT_ID('app.AccessTicket') IS NULL
 CREATE TABLE app.AccessTicket(
 TokenHash binary(32) PRIMARY KEY,
 AccountID int NOT NULL REFERENCES app.AppAccount,
 ExpiresAt datetime2(0) NOT NULL
 );
GO
CREATE OR ALTER TRIGGER app.TR_AccountIdentityImmutable ON app.AppAccount AFTER UPDATE AS
BEGIN
 SET NOCOUNT ON;
 IF EXISTS(SELECT 1 FROM inserted i JOIN deleted d ON i.AccountID=d.AccountID
 WHERE i.AccountType<>d.AccountType OR ISNULL(i.EmployeeID,-1)<>ISNULL(d.EmployeeID,-1)
 OR (d.MemberID IS NOT NULL AND ISNULL(i.MemberID,-1)<>d.MemberID))
 THROW 57201,'Account identity mapping is immutable; create another account for another person',1;
END;
GO
CREATE OR ALTER FUNCTION app.ActorID() RETURNS int AS
BEGIN
 RETURN(SELECT t.AccountID FROM app.AccessTicket t JOIN app.AppAccount a ON a.AccountID=t.AccountID
 LEFT JOIN dbo.Employee e ON e.EmployeeID=a.EmployeeID
 WHERE t.TokenHash=HASHBYTES('SHA2_256',CONVERT(varchar(64),SESSION_CONTEXT(N'tea_ticket')))
 AND t.ExpiresAt>SYSDATETIME() AND a.IsActive=1 AND (a.AccountType='CUSTOMER' OR e.IsActive=1));
END;
GO
CREATE OR ALTER FUNCTION app.ActorMemberID() RETURNS int AS
BEGIN
 RETURN(SELECT MemberID FROM app.AppAccount WHERE AccountID=app.ActorID());
END;
GO
CREATE OR ALTER PROCEDURE app.AssertAccess AS
BEGIN
 SET NOCOUNT ON;
 DECLARE @actor int=app.ActorID(),@user sysname=USER_NAME();
 IF @actor IS NULL THROW 57202,'Missing or expired application identity',1;
 IF @user='tea_app_member' AND EXISTS(SELECT 1 FROM app.AppAccount WHERE AccountID=@actor AND AccountType='CUSTOMER' AND MemberID IS NOT NULL) RETURN;
 IF @user='tea_app_cashier' AND EXISTS(SELECT 1 FROM app.AccountPermission WHERE AccountID=@actor AND PermissionCode='CASHIER') RETURN;
 IF @user='tea_app_maker' AND EXISTS(SELECT 1 FROM app.AccountPermission WHERE AccountID=@actor AND PermissionCode='MAKE') RETURN;
 IF @user='tea_app_manager' AND EXISTS(SELECT 1 FROM app.AccountPermission WHERE AccountID=@actor AND PermissionCode='MANAGE') RETURN;
 THROW 57203,'Business role does not match authenticated account',1;
END;
GO
