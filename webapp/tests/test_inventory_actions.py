"""Exercise the restricted database identities, including autocommit callers."""
from contextlib import contextmanager
from uuid import uuid4
import pyodbc
import pytest
from conftest import signin, send, create, pay, fulfill
from tea_shop.db import OPTIONS, base_connection
from tea_shop.stock_sql import RETIRED


@contextmanager
def connection(app, db, role, account):
    ticket=uuid4().hex+uuid4().hex
    db.execute('EXEC app.issue_ticket ?,?',account,ticket)
    impersonate=app.config['DEV_IMPERSONATE']
    connection_string=base_connection(app.config['TEST_DATABASE']) if impersonate else app.config['CONNECTIONS'][role]
    conn=pyodbc.connect(connection_string,autocommit=True)
    try:
        conn.execute(OPTIONS)
        if impersonate:
            conn.execute("EXECUTE AS USER='tea_app_"+role+"'")
        conn.execute("EXEC sys.sp_set_session_context @key=N'tea_ticket',@value=?,@read_only=1",ticket)
        assert conn.execute('SELECT USER_NAME()').fetchval()=='tea_app_'+role
        yield conn
    finally:
        conn.close()


def execute(conn,sql,*params):
    cursor=conn.execute(sql,*params)
    result=cursor.fetchall() if cursor.description else []
    while cursor.nextset():
        pass
    cursor.close()
    return result


def inventory(db):
    return tuple(tuple(tuple(row) for row in db.execute(sql).fetchall()) for sql in (
        'SELECT * FROM dbo.Stock ORDER BY IngredientID',
        'SELECT * FROM dbo.StockReservation ORDER BY ReservationID',
        'SELECT * FROM dbo.StockMovement ORDER BY MovementID',
        'SELECT OrderID,Status FROM dbo.SalesOrder ORDER BY OrderID'))


@pytest.mark.parametrize('role,account',[('member',1),('maker',4),('manager',5)])
def test_retired_inventory_primitives_have_no_entry(app,db,role,account):
    with connection(app,db,role,account) as conn:
        for name in RETIRED:
            # Even manager must use a complete action, not one side of the ledger.
            with pytest.raises(pyodbc.Error) as error:
                execute(conn,'EXEC app.'+name)
            assert '2812' in str(error.value) or '229' in str(error.value)


@pytest.mark.parametrize('state',['PAID','MAKING','READY','COMPLETED','CANCELLED'])
def test_customer_reservation_actions_reject_closed_or_paid_orders(client,app,db,state):
    signin(client);oid=create(client)
    if state=='CANCELLED':
        assert send(client,f'/api/orders/{oid}/cancel').status_code==200
    else:
        pay(client,oid)
        if state=='COMPLETED':
            fulfill(app,oid)
        elif state in ('MAKING','READY'):
            maker=app.test_client();signin(maker,'maker')
            assert send(maker,f'/api/staff/orders/{oid}/start').status_code==200
            if state=='READY':
                assert send(maker,f'/api/staff/orders/{oid}/ready').status_code==200
    before=inventory(db)
    with connection(app,db,'member',1) as conn:
        for action in ('reservations_sync','reservations_release'):
            with pytest.raises(pyodbc.Error):
                execute(conn,'EXEC app.'+action+' ?',oid)
            assert conn.execute('SELECT @@TRANCOUNT').fetchval()==0
    assert inventory(db)==before


def test_reservation_sync_derives_quantities_and_is_repeat_safe(client,app,db):
    signin(client);oid=create(client)
    before=inventory(db)
    with connection(app,db,'member',1) as conn:
        for _ in range(2):
            assert execute(conn,'EXEC app.reservations_sync ?',oid)[0][0]==1
        with pytest.raises(pyodbc.Error):
            execute(conn,'EXEC app.reservations_sync ?,?',oid,999)
        assert conn.execute('SELECT @@TRANCOUNT').fetchval()==0
    assert db.execute('SELECT SUM(Reserved) FROM dbo.Stock').fetchval()==sum(row[2] for row in before[0])
    expected=db.execute('SELECT r.IngredientID,SUM(r.Quantity*i.Quantity) FROM dbo.OrderItem i JOIN dbo.Recipe r ON r.ProductID=i.ProductID WHERE i.OrderID=? GROUP BY r.IngredientID ORDER BY 1',oid).fetchall()
    actual=db.execute('SELECT IngredientID,ReservedQuantity FROM dbo.StockReservation WHERE OrderID=? ORDER BY IngredientID',oid).fetchall()
    assert [tuple(r) for r in actual]==[tuple(r) for r in expected]


def test_reservation_sync_rejects_other_member_and_counter(client,app,db):
    other=app.test_client();signin(other,'member2');foreign=create(other)
    signin(client,'cashier');counter=create(client,counter=True,member=1,opt=True)
    before=inventory(db)
    with connection(app,db,'member',1) as conn:
        for oid in (foreign,counter):
            with pytest.raises(pyodbc.Error):execute(conn,'EXEC app.reservations_sync ?',oid)
    assert inventory(db)==before


def test_direct_release_cancels_order_so_it_cannot_be_paid(client,app,db):
    signin(client);oid=create(client)
    with connection(app,db,'member',1) as conn:
        assert execute(conn,'EXEC app.reservations_release ?',oid)[0][0]==1
        assert conn.execute('SELECT @@TRANCOUNT').fetchval()==0
    assert db.execute('SELECT Status FROM dbo.SalesOrder WHERE OrderID=?',oid).fetchval()=='CANCELLED'
    assert not db.execute("SELECT 1 FROM dbo.StockReservation WHERE OrderID=? AND Status<>'RELEASED'",oid).fetchall()
    assert send(client,f'/api/orders/{oid}/pay').status_code==409
    assert db.execute("SELECT COUNT(*) FROM dbo.Stock s WHERE s.Reserved<>COALESCE((SELECT SUM(r.ReservedQuantity) FROM dbo.StockReservation r WHERE r.IngredientID=s.IngredientID AND r.Status='RESERVED'),0)").fetchval()==0


@pytest.mark.parametrize('kind',['INBOUND','LOSS','ADJUST'])
def test_maker_cannot_call_management_inventory_action(app,db,kind):
    before=inventory(db)
    with connection(app,db,'maker',4) as conn:
        with pytest.raises(pyodbc.Error) as error:
            execute(conn,'EXEC app.inventory_change ?,?,?,?',1,kind,1,'forbidden')
        assert '229' in str(error.value)
    assert inventory(db)==before


def test_direct_production_atomically_updates_stock_ledger_and_state(client,app,db):
    signin(client);oid=create(client);pay(client,oid)
    reserved=[tuple(r) for r in db.execute('SELECT IngredientID,ReservedQuantity FROM dbo.StockReservation WHERE OrderID=? ORDER BY IngredientID',oid).fetchall()]
    before={r[0]:(r[1],r[2]) for r in db.execute('SELECT IngredientID,OnHand,Reserved FROM dbo.Stock').fetchall()}
    with connection(app,db,'maker',4) as conn:
        assert execute(conn,'EXEC app.start_production ?',oid)[0][0]==1
        after=inventory(db)
        with pytest.raises(pyodbc.Error):execute(conn,'EXEC app.start_production ?',oid)
        assert inventory(db)==after
        assert conn.execute('SELECT @@TRANCOUNT').fetchval()==0
    assert db.execute('SELECT Status FROM dbo.SalesOrder WHERE OrderID=?',oid).fetchval()=='MAKING'
    for iid,qty in reserved:
        stock=db.execute('SELECT OnHand,Reserved FROM dbo.Stock WHERE IngredientID=?',iid).fetchone()
        assert tuple(stock)==(before[iid][0]-qty,before[iid][1]-qty)
        movement=db.execute('SELECT Kind,Delta,EmployeeID FROM dbo.StockMovement WHERE OrderID=? AND IngredientID=?',oid,iid).fetchall()
        assert [tuple(r) for r in movement]==[('SALE',-qty,3)]
    assert not db.execute("SELECT 1 FROM dbo.StockReservation WHERE OrderID=? AND Status<>'CONSUMED'",oid).fetchall()


@pytest.mark.parametrize('action',['reservations_sync','reservations_release','start_production'])
def test_direct_action_rolls_back_late_database_failure(client,app,db,action):
    signin(client);oid=create(client)
    if action=='start_production':pay(client,oid)
    before=inventory(db)
    table='StockMovement' if action=='start_production' else 'StockReservation'
    operation='UPDATE' if action=='reservations_release' else 'INSERT'
    # Failure after the action has changed Stock must undo every preceding write.
    db.execute(f"CREATE OR ALTER TRIGGER dbo.TR_TestInventoryFailure ON dbo.{table} AFTER {operation} AS BEGIN IF EXISTS(SELECT 1 FROM inserted WHERE OrderID={oid}) THROW 57991,'Test inventory failure',1; END")
    try:
        role,account=('maker',4) if action=='start_production' else ('member',1)
        with connection(app,db,role,account) as conn:
            with pytest.raises(pyodbc.Error) as error:
                execute(conn,'EXEC app.'+action+' ?',oid)
            assert '57991' in str(error.value)
            assert conn.execute('SELECT @@TRANCOUNT').fetchval()==0
        assert inventory(db)==before
    finally:
        db.execute('DROP TRIGGER dbo.TR_TestInventoryFailure')


def test_manager_adjustment_owns_stock_and_movement_transaction(app,db):
    before=db.execute('SELECT OnHand FROM dbo.Stock WHERE IngredientID=1').fetchval()
    with connection(app,db,'manager',5) as conn:
        for kind,value,delta in [('INBOUND',10,10),('LOSS',4,-4),('ADJUST',before, -6)]:
            result=execute(conn,'EXEC app.inventory_change ?,?,?,?',1,kind,value,'direct action test')
            assert result[0][0]==delta
        with pytest.raises(pyodbc.Error):
            execute(conn,'EXEC app.inventory_change ?,?,?,?',1,'SALE',1,'not a management action')
    assert db.execute('SELECT OnHand FROM dbo.Stock WHERE IngredientID=1').fetchval()==before
    assert db.execute('SELECT OnHand-(SELECT SUM(Delta) FROM dbo.StockMovement WHERE IngredientID=1) FROM dbo.Stock WHERE IngredientID=1').fetchval()==0


def test_manager_adjustment_rolls_back_when_ledger_fails(app,db):
    before=inventory(db)
    db.execute("CREATE OR ALTER TRIGGER dbo.TR_TestInventoryFailure ON dbo.StockMovement AFTER INSERT AS BEGIN IF EXISTS(SELECT 1 FROM inserted WHERE Note='reject-management-ledger') THROW 57991,'Test inventory failure',1; END")
    try:
        with connection(app,db,'manager',5) as conn:
            with pytest.raises(pyodbc.Error) as error:
                execute(conn,'EXEC app.inventory_change ?,?,?,?',1,'INBOUND',1,'reject-management-ledger')
            assert '57991' in str(error.value)
            assert conn.execute('SELECT @@TRANCOUNT').fetchval()==0
        assert inventory(db)==before
    finally:
        db.execute('DROP TRIGGER dbo.TR_TestInventoryFailure')
