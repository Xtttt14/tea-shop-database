"""Static SQL registry: installed as narrowly granted procedures by the setup CLI.

Runtime code executes only these procedures; no runtime table write grants.
All values are bound parameters. Identifiers are selected from this fixed registry.
"""
from dataclasses import dataclass
from flask import g
from . import stock_sql


@dataclass(frozen=True)
class Query:
    params: str
    sql: str
    roles: tuple


ALL = ('auth', 'member', 'cashier', 'maker', 'manager')
OPS = ('member', 'cashier', 'manager')
STAFF = ('cashier', 'maker', 'manager')
QUERIES = {}


def q(name, params, sql, roles):
    QUERIES[name] = Query(params, sql, roles)


q('account', '@login nvarchar(80)', '''SELECT a.*,e.IsActive AS EmployeeActive,
 e.EmployeeName,m.DisplayName FROM app.AppAccount a LEFT JOIN dbo.Employee e ON e.EmployeeID=a.EmployeeID
 LEFT JOIN dbo.Member m ON m.MemberID=a.MemberID WHERE LoginName=@login''', ('auth',))
q('actor', '@id int', '''SELECT a.AccountID,a.LoginName,a.AccountType,a.MemberID,a.EmployeeID,a.IsActive,
 e.IsActive EmployeeActive,COALESCE(m.DisplayName,e.EmployeeName,a.LoginName) DisplayName
 FROM app.AppAccount a LEFT JOIN dbo.Member m ON m.MemberID=a.MemberID
 LEFT JOIN dbo.Employee e ON e.EmployeeID=a.EmployeeID WHERE AccountID=@id''', ('auth',))
q('permissions', '@id int', 'SELECT PermissionCode FROM app.AccountPermission WHERE AccountID=@id', ('auth',))
q('account_insert', '@login nvarchar(80),@hash nvarchar(255),@kind varchar(12),@member int,@employee int', '''INSERT app.AppAccount(LoginName,PasswordHash,AccountType,MemberID,EmployeeID)
 OUTPUT inserted.AccountID VALUES(@login,@hash,@kind,@member,@employee)''', ('auth',))
q('issue_ticket', '@account int,@token varchar(64)', '''DELETE app.AccessTicket WHERE ExpiresAt<=SYSDATETIME();
 INSERT app.AccessTicket(TokenHash,AccountID,ExpiresAt) VALUES(HASHBYTES('SHA2_256',@token),@account,DATEADD(minute,2,SYSDATETIME()))''', ('auth',))
q('account_lock', '@id int', 'SELECT * FROM app.AppAccount WITH(UPDLOCK,HOLDLOCK) WHERE AccountID=@id', ('auth',))
q('member_phone', '@phone varchar(20)', 'SELECT MemberID,MemberCode,DisplayName,Phone FROM dbo.Member WITH(UPDLOCK,HOLDLOCK) WHERE Phone=@phone', ('auth','cashier','manager'))
q('member_insert', '@phone varchar(20),@name nvarchar(40)', '''DECLARE @id int=NEXT VALUE FOR app.SeqMember;
 INSERT dbo.Member(MemberID,MemberCode,DisplayName,Phone) OUTPUT inserted.MemberID
 VALUES(@id,CONCAT('WEB-M-',@id),@name,@phone)''', ('auth','cashier','manager'))
q('bind_member', '@id int,@member int', 'UPDATE app.AppAccount SET MemberID=@member WHERE AccountID=@id AND MemberID IS NULL', ('auth',))
q('lookup_member', '@term nvarchar(80)', '''SELECT MemberID,MemberCode,DisplayName,
 CONCAT(LEFT(Phone,3),'***',RIGHT(Phone,2)) Phone FROM dbo.Member WHERE Phone=@term OR MemberCode=@term''', ('cashier','manager'))
q('catalog', '', '''SELECT p.*,CASE WHEN EXISTS(SELECT 1 FROM dbo.Recipe r WHERE r.ProductID=p.ProductID)
 AND NOT EXISTS(SELECT 1 FROM dbo.Recipe r LEFT JOIN dbo.Stock s ON s.IngredientID=r.IngredientID
 WHERE r.ProductID=p.ProductID AND (s.IngredientID IS NULL OR s.OnHand-s.Reserved<r.Quantity)) THEN 1 ELSE 0 END CanOrder
 FROM dbo.Product p WHERE IsActive=1 ORDER BY ProductID''', ALL)
q('products', '', 'SELECT * FROM dbo.Product ORDER BY ProductID', ('manager',))
q('product_lock', '@id int', 'SELECT * FROM dbo.Product WITH(UPDLOCK,HOLDLOCK) WHERE ProductID=@id', OPS+('maker',))
q('recipe', '@id int', 'SELECT IngredientID,Quantity FROM dbo.Recipe WITH(HOLDLOCK) WHERE ProductID=@id ORDER BY IngredientID', OPS)
q('product_save', '@id int,@code varchar(20),@name nvarchar(60),@size nvarchar(10),@price decimal(10,2),@active bit', '''IF @id IS NULL BEGIN
 SET @id=NEXT VALUE FOR app.SeqProduct; INSERT dbo.Product VALUES(@id,@code,@name,@size,@price,0); END
 ELSE UPDATE dbo.Product SET ProductCode=@code,ProductName=@name,CupSize=@size,Price=@price,IsActive=@active WHERE ProductID=@id;
 SELECT @id ProductID''', ('manager',))
q('recipe_busy', '@id int', '''SELECT TOP 1 r.ReservationID FROM dbo.OrderItem i JOIN dbo.StockReservation r ON i.OrderID=r.OrderID
 WHERE i.ProductID=@id AND r.Status='RESERVED' ''', ('manager',))
q('recipe_delete', '@id int', 'DELETE dbo.Recipe WHERE ProductID=@id', ('manager',))
q('recipe_insert', '@product int,@ingredient int,@quantity decimal(12,3)', 'INSERT dbo.Recipe VALUES(@product,@ingredient,@quantity)', ('manager',))
q('ingredients', '', 'SELECT * FROM dbo.Ingredient ORDER BY IngredientID', ('manager',))
q('ingredient_insert', '@name nvarchar(60),@unit nvarchar(10)', '''DECLARE @id int=NEXT VALUE FOR app.SeqIngredient;
 INSERT dbo.Ingredient VALUES(@id,@name,@unit); INSERT dbo.Stock(IngredientID,OnHand) VALUES(@id,0); SELECT @id IngredientID''', ('manager',))
q('stock', '', 'SELECT * FROM dbo.v_StockAvailable ORDER BY IngredientID', ('manager',))
q('stock_lock', '@id int', 'SELECT * FROM dbo.Stock WITH(UPDLOCK,HOLDLOCK) WHERE IngredientID=@id', OPS+('maker',))
q('reservations_sync', '@order int', stock_sql.SYNC, OPS)
q('reservations_release', '@order int', stock_sql.RELEASE, OPS)
q('start_production', '@order int', stock_sql.START, ('maker','manager'))
q('inventory_change', '@id int,@kind varchar(12),@value decimal(12,3),@note nvarchar(200)', stock_sql.CHANGE, ('manager',))
q('movements', '', 'SELECT TOP 200 * FROM dbo.StockMovement ORDER BY MovementID DESC', ('manager',))
q('dedup_lock', '@actor int,@op varchar(40),@key varchar(80)', '''SELECT * FROM app.RequestDedup WITH(UPDLOCK,HOLDLOCK)
 WHERE ActorAccountID=@actor AND Operation=@op AND RequestKey=@key''', ALL)
q('dedup_insert', '@actor int,@op varchar(40),@key varchar(80),@hash varchar(64),@result nvarchar(max)', '''INSERT app.RequestDedup(ActorAccountID,Operation,RequestKey,RequestHash,ResultJson)
 VALUES(@actor,@op,@key,@hash,@result)''', ALL)
q('event', '@actor int,@order int,@op varchar(40),@before varchar(16),@after varchar(16),@reason nvarchar(200),@request varchar(40)', '''INSERT app.OperationEvent(ActorAccountID,OrderID,Operation,BeforeStatus,AfterStatus,Reason,RequestID)
 VALUES(@actor,@order,@op,@before,@after,@reason,@request)''', OPS+('maker',))
q('order_insert', '@member int,@employee int,@channel varchar(10),@amount decimal(10,2)', '''DECLARE @id int=NEXT VALUE FOR app.SeqSalesOrder;
 INSERT dbo.SalesOrder(OrderID,OrderNo,MemberID,EmployeeID,Channel,Fulfillment,Status,GoodsAmount)
 VALUES(@id,CONCAT('WEB-',@id),@member,@employee,@channel,'PICKUP','PENDING',@amount); SELECT @id OrderID''', OPS)
q('context_insert', '@order int,@actor int,@opt bit,@award int', '''INSERT app.OrderContext(OrderID,CreatedByAccountID,PointsOptIn,PointsAwardSnapshot)
 VALUES(@order,@actor,@opt,@award)''', OPS)
q('context_update', '@order int,@revision int,@award int', '''UPDATE app.OrderContext SET Revision=Revision+1,PointsAwardSnapshot=@award
 WHERE OrderID=@order AND Revision=@revision; SELECT @@ROWCOUNT Affected''', OPS)
q('item_insert', '@order int,@line int,@product int,@name nvarchar(60),@size nvarchar(10),@qty int,@price decimal(10,2),@sugar nvarchar(10),@temp nvarchar(10)', '''INSERT dbo.OrderItem(OrderID,LineNumber,ProductID,ProductName,CupSize,Quantity,UnitPrice,Sugar,Temperature)
 VALUES(@order,@line,@product,@name,@size,@qty,@price,@sugar,@temp)''', OPS)
q('item_delete', '@order int', 'DELETE dbo.OrderItem WHERE OrderID=@order', OPS)
q('order_amount', '@order int,@amount decimal(10,2)', 'UPDATE dbo.SalesOrder SET GoodsAmount=@amount WHERE OrderID=@order', OPS)
q('reservations', '@order int', 'SELECT * FROM dbo.StockReservation WHERE OrderID=@order ORDER BY IngredientID', OPS+('maker',))
q('order_lock', '@id int', '''SELECT o.*,c.PointsOptIn,c.PointsAwardSnapshot,c.Revision,c.CreatedByAccountID,c.PointsPolicyCode
 FROM dbo.SalesOrder o WITH(UPDLOCK,HOLDLOCK) LEFT JOIN app.OrderContext c ON o.OrderID=c.OrderID WHERE o.OrderID=@id''', OPS+('maker',))
q('order_read', '@id int', '''SELECT o.*,c.PointsOptIn,c.PointsAwardSnapshot,c.Revision,c.PointsPolicyCode
 FROM dbo.SalesOrder o LEFT JOIN app.OrderContext c ON o.OrderID=c.OrderID WHERE o.OrderID=@id
 AND (USER_NAME()<>'tea_app_member' OR o.MemberID=app.ActorMemberID())''', OPS)
q('orders', '', '''SELECT TOP 100 o.*,c.Revision FROM dbo.SalesOrder o LEFT JOIN app.OrderContext c ON c.OrderID=o.OrderID
 WHERE USER_NAME()<>'tea_app_member' OR o.MemberID=app.ActorMemberID() ORDER BY o.OrderID DESC''', OPS)
q('items', '@order int', 'SELECT * FROM dbo.OrderItem WHERE OrderID=@order ORDER BY LineNumber', OPS+('maker',))
q('order_status', '@id int,@before varchar(16),@after varchar(16)', '''UPDATE dbo.SalesOrder SET Status=@after,
 CompletedAt=CASE WHEN @after='COMPLETED' THEN SYSDATETIME() ELSE CompletedAt END WHERE OrderID=@id AND Status=@before;
 SELECT @@ROWCOUNT Affected''', OPS+('maker',))
q('queue', '', '''SELECT o.OrderID,o.OrderNo,o.Status,i.LineNumber,i.ProductName,i.CupSize,i.Quantity,i.Sugar,i.Temperature
 FROM dbo.SalesOrder o JOIN app.OrderContext c ON c.OrderID=o.OrderID JOIN dbo.OrderItem i ON i.OrderID=o.OrderID
 WHERE o.Status IN('PAID','MAKING','READY') ORDER BY o.OrderID,i.LineNumber''', STAFF)
q('payments', '@order int', 'SELECT * FROM dbo.Payment WHERE OrderID=@order ORDER BY PaymentID', OPS+('maker',))
q('payment_insert', '@order int,@kind varchar(10),@channel varchar(10),@amount decimal(10,2),@reference varchar(60),@original int', '''DECLARE @id int=NEXT VALUE FOR app.SeqPayment;
 INSERT dbo.Payment(PaymentID,OrderID,Kind,Channel,Amount,Status,ReferenceNo,OriginalPaymentID)
 VALUES(@id,@order,@kind,@channel,@amount,'PENDING',@reference,@original); SELECT @id PaymentID''', OPS)
q('payment_result', '@id int,@status varchar(10)', "UPDATE dbo.Payment SET Status=@status WHERE PaymentID=@id AND Status IN('PENDING','VERIFYING'); SELECT @@ROWCOUNT Affected", OPS)
q('member_points', '@member int,@order int,@award int', '''UPDATE dbo.Member SET Points=Points+@award WHERE MemberID=@member;
 INSERT dbo.PointLedger(PointID,MemberID,OrderID,ExchangeID,Kind,Delta) VALUES(NEXT VALUE FOR app.SeqPointLedger,@member,@order,NULL,'EARN',@award)''', ('cashier','manager'))
q('points', '', 'SELECT PointID,OrderID,ExchangeID,Kind,Delta FROM dbo.PointLedger WHERE MemberID=app.ActorMemberID() ORDER BY PointID DESC', ('member',))
q('member_summary', '', 'SELECT MemberCode,DisplayName,Points FROM dbo.Member WHERE MemberID=app.ActorMemberID()', ('member',))
q('sales', '', 'SELECT * FROM dbo.v_DailySales ORDER BY SalesDate DESC', ('manager',))
q('product_references', '@id int', '''SELECT (SELECT COUNT(*) FROM dbo.OrderItem WHERE ProductID=@id)
 +(SELECT COUNT(*) FROM dbo.Promotion WHERE ProductID=@id) ReferencesCount''', ('manager',))
q('product_delete', '@id int', 'DELETE dbo.Recipe WHERE ProductID=@id; DELETE dbo.Product WHERE ProductID=@id', ('manager',))
q('ingredient_references', '@id int', '''SELECT (SELECT COUNT(*) FROM dbo.Recipe WHERE IngredientID=@id)
 +(SELECT COUNT(*) FROM dbo.StockMovement WHERE IngredientID=@id)+(SELECT COUNT(*) FROM dbo.StockReservation WHERE IngredientID=@id) ReferencesCount''', ('manager',))
q('ingredient_delete', '@id int', '''DELETE dbo.Stock WHERE IngredientID=@id AND OnHand=0 AND Reserved=0;
 IF EXISTS(SELECT 1 FROM dbo.Stock WHERE IngredientID=@id) THROW 57204,'Stock must be zero',1;
 DELETE dbo.Ingredient WHERE IngredientID=@id''', ('manager',))


class Repository:
    def __init__(self, connection):
        self.connection = connection

    def run(self, name, *values):
        query = QUERIES[name]
        g.sql_operation=name
        expected = query.params.count('@')
        if len(values) != expected:
            raise ValueError(f'Parameter count for {name}')
        cursor = self.connection.cursor()
        try:
            cursor.execute('EXEC app.' + name + (' ' + ','.join('?' for _ in values) if values else ''), *values)
            while cursor.description is None:
                if not cursor.nextset():
                    return []
            columns = [c[0] for c in cursor.description]
            rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
            # Drain completion/error results, including commits after a returned rowset.
            while cursor.nextset():
                pass
            return rows
        finally:
            cursor.close()

    def one(self, name, *values):
        rows = self.run(name, *values)
        return rows[0] if rows else None
