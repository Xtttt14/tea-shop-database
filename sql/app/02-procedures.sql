-- Generated from tea_shop.repositories + db_security. Do not hand edit.
DROP PROCEDURE IF EXISTS app.reserve;
GO
DROP PROCEDURE IF EXISTS app.reservation_insert;
GO
DROP PROCEDURE IF EXISTS app.reservation_delete;
GO
DROP PROCEDURE IF EXISTS app.reservation_end;
GO
DROP PROCEDURE IF EXISTS app.stock_consume;
GO
DROP PROCEDURE IF EXISTS app.movement;
GO
DROP PROCEDURE IF EXISTS app.stock_receipt;
GO
DROP PROCEDURE IF EXISTS app.stock_adjust;
GO
CREATE OR ALTER PROCEDURE app.account @login nvarchar(80) AS BEGIN SET NOCOUNT ON; SELECT a.*,e.IsActive AS EmployeeActive,
 e.EmployeeName,m.DisplayName FROM app.AppAccount a LEFT JOIN dbo.Employee e ON e.EmployeeID=a.EmployeeID
 LEFT JOIN dbo.Member m ON m.MemberID=a.MemberID WHERE LoginName=@login; END
GO
GRANT EXECUTE ON app.account TO tea_app_role_auth;
GO
CREATE OR ALTER PROCEDURE app.actor @id int AS BEGIN SET NOCOUNT ON; SELECT a.AccountID,a.LoginName,a.AccountType,a.MemberID,a.EmployeeID,a.IsActive,
 e.IsActive EmployeeActive,COALESCE(m.DisplayName,e.EmployeeName,a.LoginName) DisplayName
 FROM app.AppAccount a LEFT JOIN dbo.Member m ON m.MemberID=a.MemberID
 LEFT JOIN dbo.Employee e ON e.EmployeeID=a.EmployeeID WHERE AccountID=@id; END
GO
GRANT EXECUTE ON app.actor TO tea_app_role_auth;
GO
CREATE OR ALTER PROCEDURE app.permissions @id int AS BEGIN SET NOCOUNT ON; SELECT PermissionCode FROM app.AccountPermission WHERE AccountID=@id; END
GO
GRANT EXECUTE ON app.permissions TO tea_app_role_auth;
GO
CREATE OR ALTER PROCEDURE app.account_insert @login nvarchar(80),@hash nvarchar(255),@kind varchar(12),@member int,@employee int AS BEGIN SET NOCOUNT ON; INSERT app.AppAccount(LoginName,PasswordHash,AccountType,MemberID,EmployeeID)
 OUTPUT inserted.AccountID VALUES(@login,@hash,@kind,@member,@employee); END
GO
GRANT EXECUTE ON app.account_insert TO tea_app_role_auth;
GO
CREATE OR ALTER PROCEDURE app.issue_ticket @account int,@token varchar(64) AS BEGIN SET NOCOUNT ON; DELETE app.AccessTicket WHERE ExpiresAt<=SYSDATETIME();
 INSERT app.AccessTicket(TokenHash,AccountID,ExpiresAt) VALUES(HASHBYTES('SHA2_256',@token),@account,DATEADD(minute,2,SYSDATETIME())); END
GO
GRANT EXECUTE ON app.issue_ticket TO tea_app_role_auth;
GO
CREATE OR ALTER PROCEDURE app.account_lock @id int AS BEGIN SET NOCOUNT ON; SELECT * FROM app.AppAccount WITH(UPDLOCK,HOLDLOCK) WHERE AccountID=@id; END
GO
GRANT EXECUTE ON app.account_lock TO tea_app_role_auth;
GO
CREATE OR ALTER PROCEDURE app.member_phone @phone varchar(20) AS BEGIN SET NOCOUNT ON; IF USER_NAME()<>'tea_app_auth' BEGIN
EXEC app.AssertAccess;
END;
SELECT MemberID,MemberCode,DisplayName,Phone FROM dbo.Member WITH(UPDLOCK,HOLDLOCK) WHERE Phone=@phone; END
GO
GRANT EXECUTE ON app.member_phone TO tea_app_role_auth;
GRANT EXECUTE ON app.member_phone TO tea_app_role_cashier;
GRANT EXECUTE ON app.member_phone TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.member_insert @phone varchar(20),@name nvarchar(40) AS BEGIN SET NOCOUNT ON; IF USER_NAME()<>'tea_app_auth' BEGIN
EXEC app.AssertAccess;
END;
DECLARE @id int=NEXT VALUE FOR app.SeqMember;
 INSERT dbo.Member(MemberID,MemberCode,DisplayName,Phone) OUTPUT inserted.MemberID
 VALUES(@id,CONCAT('WEB-M-',@id),@name,@phone); END
GO
GRANT EXECUTE ON app.member_insert TO tea_app_role_auth;
GRANT EXECUTE ON app.member_insert TO tea_app_role_cashier;
GRANT EXECUTE ON app.member_insert TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.bind_member @id int,@member int AS BEGIN SET NOCOUNT ON; UPDATE app.AppAccount SET MemberID=@member WHERE AccountID=@id AND MemberID IS NULL; END
GO
GRANT EXECUTE ON app.bind_member TO tea_app_role_auth;
GO
CREATE OR ALTER PROCEDURE app.lookup_member @term nvarchar(80) AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
SELECT MemberID,MemberCode,DisplayName,
 CONCAT(LEFT(Phone,3),'***',RIGHT(Phone,2)) Phone FROM dbo.Member WHERE Phone=@term OR MemberCode=@term; END
GO
GRANT EXECUTE ON app.lookup_member TO tea_app_role_cashier;
GRANT EXECUTE ON app.lookup_member TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.catalog  AS BEGIN SET NOCOUNT ON; SELECT p.*,CASE WHEN EXISTS(SELECT 1 FROM dbo.Recipe r WHERE r.ProductID=p.ProductID)
 AND NOT EXISTS(SELECT 1 FROM dbo.Recipe r LEFT JOIN dbo.Stock s ON s.IngredientID=r.IngredientID
 WHERE r.ProductID=p.ProductID AND (s.IngredientID IS NULL OR s.OnHand-s.Reserved<r.Quantity)) THEN 1 ELSE 0 END CanOrder
 FROM dbo.Product p WHERE IsActive=1 ORDER BY ProductID; END
GO
GRANT EXECUTE ON app.catalog TO tea_app_role_auth;
GRANT EXECUTE ON app.catalog TO tea_app_role_member;
GRANT EXECUTE ON app.catalog TO tea_app_role_cashier;
GRANT EXECUTE ON app.catalog TO tea_app_role_maker;
GRANT EXECUTE ON app.catalog TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.products  AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
SELECT * FROM dbo.Product ORDER BY ProductID; END
GO
GRANT EXECUTE ON app.products TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.product_lock @id int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
SELECT * FROM dbo.Product WITH(UPDLOCK,HOLDLOCK) WHERE ProductID=@id; END
GO
GRANT EXECUTE ON app.product_lock TO tea_app_role_member;
GRANT EXECUTE ON app.product_lock TO tea_app_role_cashier;
GRANT EXECUTE ON app.product_lock TO tea_app_role_manager;
GRANT EXECUTE ON app.product_lock TO tea_app_role_maker;
GO
CREATE OR ALTER PROCEDURE app.recipe @id int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
SELECT IngredientID,Quantity FROM dbo.Recipe WITH(HOLDLOCK) WHERE ProductID=@id ORDER BY IngredientID; END
GO
GRANT EXECUTE ON app.recipe TO tea_app_role_member;
GRANT EXECUTE ON app.recipe TO tea_app_role_cashier;
GRANT EXECUTE ON app.recipe TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.product_save @id int,@code varchar(20),@name nvarchar(60),@size nvarchar(10),@price decimal(10,2),@active bit AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF @id IS NULL BEGIN
 SET @id=NEXT VALUE FOR app.SeqProduct; INSERT dbo.Product VALUES(@id,@code,@name,@size,@price,0); END
 ELSE UPDATE dbo.Product SET ProductCode=@code,ProductName=@name,CupSize=@size,Price=@price,IsActive=@active WHERE ProductID=@id;
 SELECT @id ProductID; END
GO
GRANT EXECUTE ON app.product_save TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.recipe_busy @id int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
SELECT TOP 1 r.ReservationID FROM dbo.OrderItem i JOIN dbo.StockReservation r ON i.OrderID=r.OrderID
 WHERE i.ProductID=@id AND r.Status='RESERVED' ; END
GO
GRANT EXECUTE ON app.recipe_busy TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.recipe_delete @id int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
DELETE dbo.Recipe WHERE ProductID=@id; END
GO
GRANT EXECUTE ON app.recipe_delete TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.recipe_insert @product int,@ingredient int,@quantity decimal(12,3) AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
INSERT dbo.Recipe VALUES(@product,@ingredient,@quantity); END
GO
GRANT EXECUTE ON app.recipe_insert TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.ingredients  AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
SELECT * FROM dbo.Ingredient ORDER BY IngredientID; END
GO
GRANT EXECUTE ON app.ingredients TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.ingredient_insert @name nvarchar(60),@unit nvarchar(10) AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
DECLARE @id int=NEXT VALUE FOR app.SeqIngredient;
 INSERT dbo.Ingredient VALUES(@id,@name,@unit); INSERT dbo.Stock(IngredientID,OnHand) VALUES(@id,0); SELECT @id IngredientID; END
GO
GRANT EXECUTE ON app.ingredient_insert TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.stock  AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
SELECT * FROM dbo.v_StockAvailable ORDER BY IngredientID; END
GO
GRANT EXECUTE ON app.stock TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.stock_lock @id int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
SELECT * FROM dbo.Stock WITH(UPDLOCK,HOLDLOCK) WHERE IngredientID=@id; END
GO
GRANT EXECUTE ON app.stock_lock TO tea_app_role_member;
GRANT EXECUTE ON app.stock_lock TO tea_app_role_cashier;
GRANT EXECUTE ON app.stock_lock TO tea_app_role_manager;
GRANT EXECUTE ON app.stock_lock TO tea_app_role_maker;
GO
CREATE OR ALTER PROCEDURE app.reservations_sync @order int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF USER_NAME()='tea_app_member' AND @order IS NOT NULL AND NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND MemberID=app.ActorMemberID()) THROW 57205,'Order not owned by actor',1;
SET XACT_ABORT ON;
    DECLARE @own_transaction bit=CASE WHEN @@TRANCOUNT=0 THEN 1 ELSE 0 END;
    IF @own_transaction=1 BEGIN TRANSACTION;
    ELSE SAVE TRANSACTION inventory_action;
    BEGIN TRY
    
DECLARE @state varchar(16),@channel varchar(10),@amount decimal(10,2);
SELECT @state=Status,@channel=Channel,@amount=Payable
FROM dbo.SalesOrder WITH(UPDLOCK,HOLDLOCK) WHERE OrderID=@order;
IF @state IS NULL OR NOT EXISTS(SELECT 1 FROM app.OrderContext WHERE OrderID=@order)
 THROW 57205,'Application order not found',1;
IF USER_NAME()='tea_app_member' AND @channel<>'ONLINE'
 THROW 57203,'Customer cannot alter counter inventory',1;

IF @state<>'PENDING' OR EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@order
 AND Status IN('PENDING','VERIFYING','SUCCESS'))
 THROW 57204,'Order cannot change reservations',1;
IF NOT EXISTS(SELECT 1 FROM dbo.OrderItem WHERE OrderID=@order)
 OR EXISTS(SELECT 1 FROM dbo.OrderItem i JOIN dbo.Product p WITH(HOLDLOCK) ON p.ProductID=i.ProductID
 WHERE i.OrderID=@order AND (p.IsActive=0 OR NOT EXISTS(SELECT 1 FROM dbo.Recipe r WITH(HOLDLOCK) WHERE r.ProductID=i.ProductID)))
 THROW 57204,'Order must have available products and recipes',1;
IF EXISTS(SELECT 1 FROM dbo.StockReservation WHERE OrderID=@order AND Status<>'RESERVED')
 THROW 57204,'Reservation state mismatch',1;
DECLARE @need TABLE(IngredientID int PRIMARY KEY,Quantity decimal(12,3));
INSERT @need SELECT r.IngredientID,SUM(r.Quantity*i.Quantity)
 FROM dbo.OrderItem i JOIN dbo.Recipe r WITH(HOLDLOCK) ON r.ProductID=i.ProductID
 WHERE i.OrderID=@order GROUP BY r.IngredientID;
DECLARE @changes TABLE(IngredientID int PRIMARY KEY,Delta decimal(12,3));
INSERT @changes SELECT COALESCE(n.IngredientID,r.IngredientID),
 COALESCE(n.Quantity,0)-COALESCE(r.ReservedQuantity,0)
 FROM @need n FULL JOIN (SELECT IngredientID,ReservedQuantity FROM dbo.StockReservation
 WITH(UPDLOCK,HOLDLOCK) WHERE OrderID=@order AND Status='RESERVED') r ON r.IngredientID=n.IngredientID;
DECLARE @iid int,@delta decimal(12,3);
DECLARE ingredients CURSOR LOCAL FAST_FORWARD FOR SELECT IngredientID,Delta FROM @changes ORDER BY IngredientID;
OPEN ingredients; FETCH NEXT FROM ingredients INTO @iid,@delta;
WHILE @@FETCH_STATUS=0
BEGIN
 UPDATE dbo.Stock WITH(UPDLOCK,HOLDLOCK) SET Reserved=Reserved+@delta
 WHERE IngredientID=@iid AND Reserved+@delta>=0 AND Reserved+@delta<=OnHand;
 IF @@ROWCOUNT<>1 THROW 57204,'Insufficient available stock',1;
 FETCH NEXT FROM ingredients INTO @iid,@delta;
END;
CLOSE ingredients; DEALLOCATE ingredients;
DELETE dbo.StockReservation WHERE OrderID=@order AND Status='RESERVED';
INSERT dbo.StockReservation(ReservationID,OrderID,IngredientID,ReservedQuantity)
 SELECT NEXT VALUE FOR app.SeqStockReservation,@order,IngredientID,Quantity FROM @need;
SELECT 1 AS Affected;

    IF @own_transaction=1 COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
      IF @own_transaction=1 AND XACT_STATE()<>0 ROLLBACK TRANSACTION;
      ELSE IF @own_transaction=0 AND XACT_STATE()=1 ROLLBACK TRANSACTION inventory_action;
      THROW;
    END CATCH
    ; END
GO
GRANT EXECUTE ON app.reservations_sync TO tea_app_role_member;
GRANT EXECUTE ON app.reservations_sync TO tea_app_role_cashier;
GRANT EXECUTE ON app.reservations_sync TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.reservations_release @order int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF USER_NAME()='tea_app_member' AND @order IS NOT NULL AND NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND MemberID=app.ActorMemberID()) THROW 57205,'Order not owned by actor',1;
SET XACT_ABORT ON;
    DECLARE @own_transaction bit=CASE WHEN @@TRANCOUNT=0 THEN 1 ELSE 0 END;
    IF @own_transaction=1 BEGIN TRANSACTION;
    ELSE SAVE TRANSACTION inventory_action;
    BEGIN TRY
    
DECLARE @state varchar(16),@channel varchar(10),@amount decimal(10,2);
SELECT @state=Status,@channel=Channel,@amount=Payable
FROM dbo.SalesOrder WITH(UPDLOCK,HOLDLOCK) WHERE OrderID=@order;
IF @state IS NULL OR NOT EXISTS(SELECT 1 FROM app.OrderContext WHERE OrderID=@order)
 THROW 57205,'Application order not found',1;
IF USER_NAME()='tea_app_member' AND @channel<>'ONLINE'
 THROW 57203,'Customer cannot alter counter inventory',1;

IF @state NOT IN('PENDING','PAID') OR EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@order AND Status IN('PENDING','VERIFYING'))
 THROW 57204,'Order cannot release reservations',1;
IF @state='PENDING' AND EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@order AND Status='SUCCESS')
 THROW 57204,'Payment state mismatch',1;
IF @state='PAID' AND NOT EXISTS(SELECT 1 FROM dbo.Payment r JOIN dbo.Payment p ON p.PaymentID=r.OriginalPaymentID
 WHERE r.OrderID=@order AND r.Kind='REFUND' AND r.Status='SUCCESS' AND r.Amount=@amount
 AND p.OrderID=@order AND p.Kind='PAY' AND p.Status='SUCCESS' AND p.Amount=r.Amount AND p.Channel=r.Channel)
 THROW 57204,'Successful refund required',1;
IF NOT EXISTS(SELECT 1 FROM dbo.StockReservation WHERE OrderID=@order)
 OR EXISTS(SELECT 1 FROM dbo.StockReservation WHERE OrderID=@order AND Status<>'RESERVED')
 THROW 57204,'Reservation state mismatch',1;
DECLARE @iid int,@qty decimal(12,3);
DECLARE ingredients CURSOR LOCAL FAST_FORWARD FOR SELECT IngredientID,ReservedQuantity
 FROM dbo.StockReservation WITH(UPDLOCK,HOLDLOCK) WHERE OrderID=@order ORDER BY IngredientID;
OPEN ingredients; FETCH NEXT FROM ingredients INTO @iid,@qty;
WHILE @@FETCH_STATUS=0
BEGIN
 UPDATE dbo.Stock WITH(UPDLOCK,HOLDLOCK) SET Reserved=Reserved-@qty WHERE IngredientID=@iid AND Reserved>=@qty;
 IF @@ROWCOUNT<>1 THROW 57204,'Reservation total mismatch',1;
 FETCH NEXT FROM ingredients INTO @iid,@qty;
END;
CLOSE ingredients; DEALLOCATE ingredients;
UPDATE dbo.StockReservation SET Status='RELEASED',ReleasedAt=SYSDATETIME() WHERE OrderID=@order AND Status='RESERVED';
UPDATE dbo.SalesOrder SET Status='CANCELLED' WHERE OrderID=@order AND Status=@state;
SELECT 1 AS Affected;

    IF @own_transaction=1 COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
      IF @own_transaction=1 AND XACT_STATE()<>0 ROLLBACK TRANSACTION;
      ELSE IF @own_transaction=0 AND XACT_STATE()=1 ROLLBACK TRANSACTION inventory_action;
      THROW;
    END CATCH
    ; END
GO
GRANT EXECUTE ON app.reservations_release TO tea_app_role_member;
GRANT EXECUTE ON app.reservations_release TO tea_app_role_cashier;
GRANT EXECUTE ON app.reservations_release TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.start_production @order int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF USER_NAME()='tea_app_member' AND @order IS NOT NULL AND NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND MemberID=app.ActorMemberID()) THROW 57205,'Order not owned by actor',1;
SET XACT_ABORT ON;
    DECLARE @own_transaction bit=CASE WHEN @@TRANCOUNT=0 THEN 1 ELSE 0 END;
    IF @own_transaction=1 BEGIN TRANSACTION;
    ELSE SAVE TRANSACTION inventory_action;
    BEGIN TRY
    
DECLARE @state varchar(16),@channel varchar(10),@amount decimal(10,2);
SELECT @state=Status,@channel=Channel,@amount=Payable
FROM dbo.SalesOrder WITH(UPDLOCK,HOLDLOCK) WHERE OrderID=@order;
IF @state IS NULL OR NOT EXISTS(SELECT 1 FROM app.OrderContext WHERE OrderID=@order)
 THROW 57205,'Application order not found',1;
IF USER_NAME()='tea_app_member' AND @channel<>'ONLINE'
 THROW 57203,'Customer cannot alter counter inventory',1;

IF NOT EXISTS(SELECT 1 FROM app.AccountPermission WHERE AccountID=app.ActorID() AND PermissionCode='MAKE')
 THROW 57203,'Making permission required',1;
IF @state<>'PAID' OR NOT EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@order AND Kind='PAY' AND Status='SUCCESS' AND Amount=@amount)
 OR EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@order AND (Status IN('PENDING','VERIFYING') OR (Kind='REFUND' AND Status='SUCCESS')))
 THROW 57204,'Order cannot start production',1;
IF NOT EXISTS(SELECT 1 FROM dbo.StockReservation WHERE OrderID=@order)
 OR EXISTS(SELECT 1 FROM dbo.StockReservation WHERE OrderID=@order AND Status<>'RESERVED')
 THROW 57204,'Reservation state mismatch',1;
DECLARE @employee int=(SELECT EmployeeID FROM app.AppAccount WHERE AccountID=app.ActorID());
DECLARE @iid int,@qty decimal(12,3);
DECLARE ingredients CURSOR LOCAL FAST_FORWARD FOR SELECT IngredientID,ReservedQuantity
 FROM dbo.StockReservation WITH(UPDLOCK,HOLDLOCK) WHERE OrderID=@order ORDER BY IngredientID;
OPEN ingredients; FETCH NEXT FROM ingredients INTO @iid,@qty;
WHILE @@FETCH_STATUS=0
BEGIN
 UPDATE dbo.Stock WITH(UPDLOCK,HOLDLOCK) SET OnHand=OnHand-@qty,Reserved=Reserved-@qty
 WHERE IngredientID=@iid AND Reserved>=@qty AND OnHand>=@qty;
 IF @@ROWCOUNT<>1 THROW 57204,'Inventory reservation mismatch',1;
 INSERT dbo.StockMovement(MovementID,IngredientID,Kind,Delta,OrderID,EmployeeID,Note)
 VALUES(NEXT VALUE FOR app.SeqStockMovement,@iid,'SALE',-@qty,@order,@employee,N'订单开始制作标准耗料');
 FETCH NEXT FROM ingredients INTO @iid,@qty;
END;
CLOSE ingredients; DEALLOCATE ingredients;
UPDATE dbo.StockReservation SET Status='CONSUMED',ReleasedAt=SYSDATETIME() WHERE OrderID=@order AND Status='RESERVED';
UPDATE dbo.SalesOrder SET Status='MAKING' WHERE OrderID=@order AND Status='PAID';
SELECT 1 AS Affected;

    IF @own_transaction=1 COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
      IF @own_transaction=1 AND XACT_STATE()<>0 ROLLBACK TRANSACTION;
      ELSE IF @own_transaction=0 AND XACT_STATE()=1 ROLLBACK TRANSACTION inventory_action;
      THROW;
    END CATCH
    ; END
GO
GRANT EXECUTE ON app.start_production TO tea_app_role_maker;
GRANT EXECUTE ON app.start_production TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.inventory_change @id int,@kind varchar(12),@value decimal(12,3),@note nvarchar(200) AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
SET XACT_ABORT ON;
    DECLARE @own_transaction bit=CASE WHEN @@TRANCOUNT=0 THEN 1 ELSE 0 END;
    IF @own_transaction=1 BEGIN TRANSACTION;
    ELSE SAVE TRANSACTION inventory_action;
    BEGIN TRY
    
IF @kind IS NULL OR @kind NOT IN('INBOUND','LOSS','ADJUST') OR @value IS NULL OR @value<0
 OR (@kind IN('INBOUND','LOSS') AND @value=0) OR NULLIF(LTRIM(RTRIM(@note)),N'') IS NULL
 THROW 57204,'Invalid inventory adjustment',1;
DECLARE @onhand decimal(12,3),@reserved decimal(12,3),@delta decimal(12,3);
SELECT @onhand=OnHand,@reserved=Reserved FROM dbo.Stock WITH(UPDLOCK,HOLDLOCK) WHERE IngredientID=@id;
IF @onhand IS NULL THROW 57204,'Ingredient stock not found',1;
SET @delta=CASE @kind WHEN 'INBOUND' THEN @value WHEN 'LOSS' THEN -@value ELSE @value-@onhand END;
IF @onhand+@delta<@reserved THROW 57204,'Adjustment would consume reserved stock',1;
IF @delta<>0
BEGIN
 UPDATE dbo.Stock SET OnHand=OnHand+@delta WHERE IngredientID=@id;
 INSERT dbo.StockMovement(MovementID,IngredientID,Kind,Delta,OrderID,EmployeeID,Note)
 VALUES(NEXT VALUE FOR app.SeqStockMovement,@id,@kind,@delta,NULL,
 (SELECT EmployeeID FROM app.AppAccount WHERE AccountID=app.ActorID()),@note);
END;
SELECT @delta AS Delta,CONVERT(bit,CASE WHEN @delta=0 THEN 0 ELSE 1 END) AS Changed;

    IF @own_transaction=1 COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
      IF @own_transaction=1 AND XACT_STATE()<>0 ROLLBACK TRANSACTION;
      ELSE IF @own_transaction=0 AND XACT_STATE()=1 ROLLBACK TRANSACTION inventory_action;
      THROW;
    END CATCH
    ; END
GO
GRANT EXECUTE ON app.inventory_change TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.movements  AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
SELECT TOP 200 * FROM dbo.StockMovement ORDER BY MovementID DESC; END
GO
GRANT EXECUTE ON app.movements TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.dedup_lock @actor int,@op varchar(40),@key varchar(80) AS BEGIN SET NOCOUNT ON; IF USER_NAME()<>'tea_app_auth' BEGIN
EXEC app.AssertAccess;
IF @actor<>app.ActorID() THROW 57203,'Actor mismatch',1;
END;
SELECT * FROM app.RequestDedup WITH(UPDLOCK,HOLDLOCK)
 WHERE ActorAccountID=@actor AND Operation=@op AND RequestKey=@key; END
GO
GRANT EXECUTE ON app.dedup_lock TO tea_app_role_auth;
GRANT EXECUTE ON app.dedup_lock TO tea_app_role_member;
GRANT EXECUTE ON app.dedup_lock TO tea_app_role_cashier;
GRANT EXECUTE ON app.dedup_lock TO tea_app_role_maker;
GRANT EXECUTE ON app.dedup_lock TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.dedup_insert @actor int,@op varchar(40),@key varchar(80),@hash varchar(64),@result nvarchar(max) AS BEGIN SET NOCOUNT ON; IF USER_NAME()<>'tea_app_auth' BEGIN
EXEC app.AssertAccess;
IF @actor<>app.ActorID() THROW 57203,'Actor mismatch',1;
END;
INSERT app.RequestDedup(ActorAccountID,Operation,RequestKey,RequestHash,ResultJson)
 VALUES(@actor,@op,@key,@hash,@result); END
GO
GRANT EXECUTE ON app.dedup_insert TO tea_app_role_auth;
GRANT EXECUTE ON app.dedup_insert TO tea_app_role_member;
GRANT EXECUTE ON app.dedup_insert TO tea_app_role_cashier;
GRANT EXECUTE ON app.dedup_insert TO tea_app_role_maker;
GRANT EXECUTE ON app.dedup_insert TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.event @actor int,@order int,@op varchar(40),@before varchar(16),@after varchar(16),@reason nvarchar(200),@request varchar(40) AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF @actor<>app.ActorID() THROW 57203,'Actor mismatch',1;
IF USER_NAME()='tea_app_member' AND @order IS NOT NULL AND NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND MemberID=app.ActorMemberID()) THROW 57205,'Order not owned by actor',1;
INSERT app.OperationEvent(ActorAccountID,OrderID,Operation,BeforeStatus,AfterStatus,Reason,RequestID)
 VALUES(@actor,@order,@op,@before,@after,@reason,@request); END
GO
GRANT EXECUTE ON app.event TO tea_app_role_member;
GRANT EXECUTE ON app.event TO tea_app_role_cashier;
GRANT EXECUTE ON app.event TO tea_app_role_manager;
GRANT EXECUTE ON app.event TO tea_app_role_maker;
GO
CREATE OR ALTER PROCEDURE app.order_insert @member int,@employee int,@channel varchar(10),@amount decimal(10,2) AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF USER_NAME()='tea_app_member' AND ISNULL(@member,-1)<>app.ActorMemberID() THROW 57203,'Member mismatch',1;
IF USER_NAME()='tea_app_member' AND (@channel<>'ONLINE' OR @employee IS NOT NULL) THROW 57203,'Invalid customer channel',1;
IF USER_NAME()<>'tea_app_member' AND (@channel<>'COUNTER' OR @employee<>(SELECT EmployeeID FROM app.AppAccount WHERE AccountID=app.ActorID())) THROW 57203,'Invalid counter actor',1;
DECLARE @id int=NEXT VALUE FOR app.SeqSalesOrder;
 INSERT dbo.SalesOrder(OrderID,OrderNo,MemberID,EmployeeID,Channel,Fulfillment,Status,GoodsAmount)
 VALUES(@id,CONCAT('WEB-',@id),@member,@employee,@channel,'PICKUP','PENDING',@amount); SELECT @id OrderID; END
GO
GRANT EXECUTE ON app.order_insert TO tea_app_role_member;
GRANT EXECUTE ON app.order_insert TO tea_app_role_cashier;
GRANT EXECUTE ON app.order_insert TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.context_insert @order int,@actor int,@opt bit,@award int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF @actor<>app.ActorID() THROW 57203,'Actor mismatch',1;
IF USER_NAME()='tea_app_member' AND @order IS NOT NULL AND NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND MemberID=app.ActorMemberID()) THROW 57205,'Order not owned by actor',1;
INSERT app.OrderContext(OrderID,CreatedByAccountID,PointsOptIn,PointsAwardSnapshot)
 VALUES(@order,@actor,@opt,@award); END
GO
GRANT EXECUTE ON app.context_insert TO tea_app_role_member;
GRANT EXECUTE ON app.context_insert TO tea_app_role_cashier;
GRANT EXECUTE ON app.context_insert TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.context_update @order int,@revision int,@award int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF USER_NAME()='tea_app_member' AND @order IS NOT NULL AND NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND MemberID=app.ActorMemberID()) THROW 57205,'Order not owned by actor',1;
IF NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND Status='PENDING') OR EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@order AND Status IN('PENDING','VERIFYING','SUCCESS')) THROW 57204,'Order is not editable',1;
UPDATE app.OrderContext SET Revision=Revision+1,PointsAwardSnapshot=@award
 WHERE OrderID=@order AND Revision=@revision; SELECT @@ROWCOUNT Affected; END
GO
GRANT EXECUTE ON app.context_update TO tea_app_role_member;
GRANT EXECUTE ON app.context_update TO tea_app_role_cashier;
GRANT EXECUTE ON app.context_update TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.item_insert @order int,@line int,@product int,@name nvarchar(60),@size nvarchar(10),@qty int,@price decimal(10,2),@sugar nvarchar(10),@temp nvarchar(10) AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF USER_NAME()='tea_app_member' AND @order IS NOT NULL AND NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND MemberID=app.ActorMemberID()) THROW 57205,'Order not owned by actor',1;
IF NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND Status='PENDING') OR EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@order AND Status IN('PENDING','VERIFYING','SUCCESS')) THROW 57204,'Order is not editable',1;
INSERT dbo.OrderItem(OrderID,LineNumber,ProductID,ProductName,CupSize,Quantity,UnitPrice,Sugar,Temperature)
 VALUES(@order,@line,@product,@name,@size,@qty,@price,@sugar,@temp); END
GO
GRANT EXECUTE ON app.item_insert TO tea_app_role_member;
GRANT EXECUTE ON app.item_insert TO tea_app_role_cashier;
GRANT EXECUTE ON app.item_insert TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.item_delete @order int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF USER_NAME()='tea_app_member' AND @order IS NOT NULL AND NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND MemberID=app.ActorMemberID()) THROW 57205,'Order not owned by actor',1;
IF NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND Status='PENDING') OR EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@order AND Status IN('PENDING','VERIFYING','SUCCESS')) THROW 57204,'Order is not editable',1;
DELETE dbo.OrderItem WHERE OrderID=@order; END
GO
GRANT EXECUTE ON app.item_delete TO tea_app_role_member;
GRANT EXECUTE ON app.item_delete TO tea_app_role_cashier;
GRANT EXECUTE ON app.item_delete TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.order_amount @order int,@amount decimal(10,2) AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF USER_NAME()='tea_app_member' AND @order IS NOT NULL AND NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND MemberID=app.ActorMemberID()) THROW 57205,'Order not owned by actor',1;
IF NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND Status='PENDING') OR EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@order AND Status IN('PENDING','VERIFYING','SUCCESS')) THROW 57204,'Order is not editable',1;
UPDATE dbo.SalesOrder SET GoodsAmount=@amount WHERE OrderID=@order; END
GO
GRANT EXECUTE ON app.order_amount TO tea_app_role_member;
GRANT EXECUTE ON app.order_amount TO tea_app_role_cashier;
GRANT EXECUTE ON app.order_amount TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.reservations @order int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF USER_NAME()='tea_app_member' AND @order IS NOT NULL AND NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND MemberID=app.ActorMemberID()) THROW 57205,'Order not owned by actor',1;
SELECT * FROM dbo.StockReservation WHERE OrderID=@order ORDER BY IngredientID; END
GO
GRANT EXECUTE ON app.reservations TO tea_app_role_member;
GRANT EXECUTE ON app.reservations TO tea_app_role_cashier;
GRANT EXECUTE ON app.reservations TO tea_app_role_manager;
GRANT EXECUTE ON app.reservations TO tea_app_role_maker;
GO
CREATE OR ALTER PROCEDURE app.order_lock @id int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF USER_NAME()='tea_app_member' AND @id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@id AND MemberID=app.ActorMemberID()) THROW 57205,'Order not owned by actor',1;
SELECT o.*,c.PointsOptIn,c.PointsAwardSnapshot,c.Revision,c.CreatedByAccountID,c.PointsPolicyCode
 FROM dbo.SalesOrder o WITH(UPDLOCK,HOLDLOCK) LEFT JOIN app.OrderContext c ON o.OrderID=c.OrderID WHERE o.OrderID=@id; END
GO
GRANT EXECUTE ON app.order_lock TO tea_app_role_member;
GRANT EXECUTE ON app.order_lock TO tea_app_role_cashier;
GRANT EXECUTE ON app.order_lock TO tea_app_role_manager;
GRANT EXECUTE ON app.order_lock TO tea_app_role_maker;
GO
CREATE OR ALTER PROCEDURE app.order_read @id int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
SELECT o.*,c.PointsOptIn,c.PointsAwardSnapshot,c.Revision,c.PointsPolicyCode
 FROM dbo.SalesOrder o LEFT JOIN app.OrderContext c ON o.OrderID=c.OrderID WHERE o.OrderID=@id
 AND (USER_NAME()<>'tea_app_member' OR o.MemberID=app.ActorMemberID()); END
GO
GRANT EXECUTE ON app.order_read TO tea_app_role_member;
GRANT EXECUTE ON app.order_read TO tea_app_role_cashier;
GRANT EXECUTE ON app.order_read TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.orders  AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
SELECT TOP 100 o.*,c.Revision FROM dbo.SalesOrder o LEFT JOIN app.OrderContext c ON c.OrderID=o.OrderID
 WHERE USER_NAME()<>'tea_app_member' OR o.MemberID=app.ActorMemberID() ORDER BY o.OrderID DESC; END
GO
GRANT EXECUTE ON app.orders TO tea_app_role_member;
GRANT EXECUTE ON app.orders TO tea_app_role_cashier;
GRANT EXECUTE ON app.orders TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.items @order int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF USER_NAME()='tea_app_member' AND @order IS NOT NULL AND NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND MemberID=app.ActorMemberID()) THROW 57205,'Order not owned by actor',1;
SELECT * FROM dbo.OrderItem WHERE OrderID=@order ORDER BY LineNumber; END
GO
GRANT EXECUTE ON app.items TO tea_app_role_member;
GRANT EXECUTE ON app.items TO tea_app_role_cashier;
GRANT EXECUTE ON app.items TO tea_app_role_manager;
GRANT EXECUTE ON app.items TO tea_app_role_maker;
GO
CREATE OR ALTER PROCEDURE app.order_status @id int,@before varchar(16),@after varchar(16) AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF USER_NAME()='tea_app_member' AND @id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@id AND MemberID=app.ActorMemberID()) THROW 57205,'Order not owned by actor',1;
IF NOT ((USER_NAME() IN('tea_app_member','tea_app_cashier','tea_app_manager') AND
         ((@before='PENDING' AND @after IN('PAID','CANCELLED')) OR (@before='PAID' AND @after='CANCELLED')))
         OR (USER_NAME() IN('tea_app_maker','tea_app_manager') AND (@before='MAKING' AND @after='READY'))
         OR (USER_NAME() IN('tea_app_cashier','tea_app_manager') AND @before='READY' AND @after='COMPLETED'))
         THROW 57203,'Role cannot perform this transition',1;
        IF @after IN('PAID','MAKING','READY','COMPLETED') AND NOT EXISTS(SELECT 1 FROM dbo.Payment p JOIN dbo.SalesOrder o ON o.OrderID=p.OrderID WHERE p.OrderID=@id AND p.Kind='PAY' AND p.Status='SUCCESS' AND p.Amount=o.Payable) THROW 57204,'Successful payment required',1;
        IF @after='CANCELLED' AND EXISTS(SELECT 1 FROM dbo.StockReservation WHERE OrderID=@id AND Status='RESERVED') THROW 57204,'Release reservations first',1;
        IF @after='CANCELLED' AND @before='PAID' AND NOT EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@id AND Kind='REFUND' AND Status='SUCCESS') THROW 57204,'Successful refund required',1;
        IF @after='MAKING' AND EXISTS(SELECT 1 FROM dbo.StockReservation WHERE OrderID=@id AND Status<>'CONSUMED') THROW 57204,'Consume reservations first',1;
        UPDATE dbo.SalesOrder SET Status=@after,
 CompletedAt=CASE WHEN @after='COMPLETED' THEN SYSDATETIME() ELSE CompletedAt END WHERE OrderID=@id AND Status=@before;
 SELECT @@ROWCOUNT Affected; END
GO
GRANT EXECUTE ON app.order_status TO tea_app_role_member;
GRANT EXECUTE ON app.order_status TO tea_app_role_cashier;
GRANT EXECUTE ON app.order_status TO tea_app_role_manager;
GRANT EXECUTE ON app.order_status TO tea_app_role_maker;
GO
CREATE OR ALTER PROCEDURE app.queue  AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
SELECT o.OrderID,o.OrderNo,o.Status,i.LineNumber,i.ProductName,i.CupSize,i.Quantity,i.Sugar,i.Temperature
 FROM dbo.SalesOrder o JOIN app.OrderContext c ON c.OrderID=o.OrderID JOIN dbo.OrderItem i ON i.OrderID=o.OrderID
 WHERE o.Status IN('PAID','MAKING','READY') ORDER BY o.OrderID,i.LineNumber; END
GO
GRANT EXECUTE ON app.queue TO tea_app_role_cashier;
GRANT EXECUTE ON app.queue TO tea_app_role_maker;
GRANT EXECUTE ON app.queue TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.payments @order int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF USER_NAME()='tea_app_member' AND @order IS NOT NULL AND NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND MemberID=app.ActorMemberID()) THROW 57205,'Order not owned by actor',1;
SELECT * FROM dbo.Payment WHERE OrderID=@order ORDER BY PaymentID; END
GO
GRANT EXECUTE ON app.payments TO tea_app_role_member;
GRANT EXECUTE ON app.payments TO tea_app_role_cashier;
GRANT EXECUTE ON app.payments TO tea_app_role_manager;
GRANT EXECUTE ON app.payments TO tea_app_role_maker;
GO
CREATE OR ALTER PROCEDURE app.payment_insert @order int,@kind varchar(10),@channel varchar(10),@amount decimal(10,2),@reference varchar(60),@original int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF USER_NAME()='tea_app_member' AND @order IS NOT NULL AND NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND MemberID=app.ActorMemberID()) THROW 57205,'Order not owned by actor',1;
DECLARE @id int=NEXT VALUE FOR app.SeqPayment;
 INSERT dbo.Payment(PaymentID,OrderID,Kind,Channel,Amount,Status,ReferenceNo,OriginalPaymentID)
 VALUES(@id,@order,@kind,@channel,@amount,'PENDING',@reference,@original); SELECT @id PaymentID; END
GO
GRANT EXECUTE ON app.payment_insert TO tea_app_role_member;
GRANT EXECUTE ON app.payment_insert TO tea_app_role_cashier;
GRANT EXECUTE ON app.payment_insert TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.payment_result @id int,@status varchar(10) AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF USER_NAME()='tea_app_member' AND NOT EXISTS(SELECT 1 FROM dbo.Payment p JOIN dbo.SalesOrder o ON o.OrderID=p.OrderID WHERE p.PaymentID=@id AND o.MemberID=app.ActorMemberID()) THROW 57203,'Payment not owned by actor',1;
UPDATE dbo.Payment SET Status=@status WHERE PaymentID=@id AND Status IN('PENDING','VERIFYING'); SELECT @@ROWCOUNT Affected; END
GO
GRANT EXECUTE ON app.payment_result TO tea_app_role_member;
GRANT EXECUTE ON app.payment_result TO tea_app_role_cashier;
GRANT EXECUTE ON app.payment_result TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.member_points @member int,@order int,@award int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
IF USER_NAME()='tea_app_member' AND ISNULL(@member,-1)<>app.ActorMemberID() THROW 57203,'Member mismatch',1;
IF USER_NAME()='tea_app_member' AND @order IS NOT NULL AND NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND MemberID=app.ActorMemberID()) THROW 57205,'Order not owned by actor',1;
IF NOT EXISTS(SELECT 1 FROM dbo.SalesOrder o JOIN app.OrderContext c ON c.OrderID=o.OrderID
        WHERE o.OrderID=@order AND o.MemberID=@member AND o.Status='COMPLETED' AND c.PointsOptIn=1 AND c.PointsAwardSnapshot=@award AND @award>0)
        THROW 57204,'Point award does not match completed order decision',1;
UPDATE dbo.Member SET Points=Points+@award WHERE MemberID=@member;
 INSERT dbo.PointLedger(PointID,MemberID,OrderID,ExchangeID,Kind,Delta) VALUES(NEXT VALUE FOR app.SeqPointLedger,@member,@order,NULL,'EARN',@award); END
GO
GRANT EXECUTE ON app.member_points TO tea_app_role_cashier;
GRANT EXECUTE ON app.member_points TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.points  AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
SELECT PointID,OrderID,ExchangeID,Kind,Delta FROM dbo.PointLedger WHERE MemberID=app.ActorMemberID() ORDER BY PointID DESC; END
GO
GRANT EXECUTE ON app.points TO tea_app_role_member;
GO
CREATE OR ALTER PROCEDURE app.member_summary  AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
SELECT MemberCode,DisplayName,Points FROM dbo.Member WHERE MemberID=app.ActorMemberID(); END
GO
GRANT EXECUTE ON app.member_summary TO tea_app_role_member;
GO
CREATE OR ALTER PROCEDURE app.sales  AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
SELECT * FROM dbo.v_DailySales ORDER BY SalesDate DESC; END
GO
GRANT EXECUTE ON app.sales TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.product_references @id int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
SELECT (SELECT COUNT(*) FROM dbo.OrderItem WHERE ProductID=@id)
 +(SELECT COUNT(*) FROM dbo.Promotion WHERE ProductID=@id) ReferencesCount; END
GO
GRANT EXECUTE ON app.product_references TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.product_delete @id int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
DELETE dbo.Recipe WHERE ProductID=@id; DELETE dbo.Product WHERE ProductID=@id; END
GO
GRANT EXECUTE ON app.product_delete TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.ingredient_references @id int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
SELECT (SELECT COUNT(*) FROM dbo.Recipe WHERE IngredientID=@id)
 +(SELECT COUNT(*) FROM dbo.StockMovement WHERE IngredientID=@id)+(SELECT COUNT(*) FROM dbo.StockReservation WHERE IngredientID=@id) ReferencesCount; END
GO
GRANT EXECUTE ON app.ingredient_references TO tea_app_role_manager;
GO
CREATE OR ALTER PROCEDURE app.ingredient_delete @id int AS BEGIN SET NOCOUNT ON; EXEC app.AssertAccess;
DELETE dbo.Stock WHERE IngredientID=@id AND OnHand=0 AND Reserved=0;
 IF EXISTS(SELECT 1 FROM dbo.Stock WHERE IngredientID=@id) THROW 57204,'Stock must be zero',1;
 DELETE dbo.Ingredient WHERE IngredientID=@id; END
GO
GRANT EXECUTE ON app.ingredient_delete TO tea_app_role_manager;
GO
