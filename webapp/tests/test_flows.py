from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4
import pytest
import pyodbc
from conftest import signin,send,create,pay,fulfill,item,PASSWORD
from tea_shop.db import base_connection


def test_public_and_csrf(client):
    assert client.get('/').status_code==200
    assert len(client.get('/api/catalog').json['data']['items'])>=3
    assert client.get('/api/orders').status_code==401
    assert client.post('/api/auth/login',json={}).status_code==403


def test_first_login_membership_and_relogin(client,db):
    suffix=uuid4().hex[:10]
    before=db.execute('SELECT COUNT(*) FROM dbo.Member').fetchval()
    data={'login':'new-'+suffix,'password':PASSWORD,'phone':'P-'+suffix,'name':'新会员'}
    assert send(client,'/api/auth/enroll',data).status_code==201
    assert db.execute('SELECT COUNT(*) FROM dbo.Member').fetchval()==before
    assert send(client,'/api/auth/login',data).status_code==200
    mid=client.get('/api/me').json['data']['actor']['member_id']
    assert mid
    send(client,'/api/auth/logout')
    assert send(client,'/api/auth/login',{'login':data['login'],'password':PASSWORD}).status_code==200
    assert client.get('/api/me').json['data']['actor']['member_id']==mid
    assert db.execute('SELECT COUNT(*) FROM dbo.Member').fetchval()==before+1


def test_no_phone_takeover(client):
    r=send(client,'/api/auth/enroll',{'login':'takeover','password':PASSWORD,'phone':'TEST-PHONE-001','name':'未知者'})
    assert r.status_code==409
    assert r.json['code']=='MEMBER_BIND_REQUIRED'


@pytest.mark.parametrize('counter,member,opt,award',[(True,None,False,0),(True,1,False,0),(True,1,True,12),(False,1,True,12)])
def test_complete_paths(client,app,db,counter,member,opt,award):
    signin(client,'cashier' if counter else 'member1')
    points=db.execute('SELECT Points FROM dbo.Member WHERE MemberID=1').fetchval()
    stock=db.execute('SELECT OnHand,Reserved FROM dbo.Stock WHERE IngredientID=1').fetchone()
    count=db.execute('SELECT COUNT(*) FROM dbo.Member').fetchval()
    oid=create(client,counter,member,opt)
    after=db.execute('SELECT OnHand,Reserved FROM dbo.Stock WHERE IngredientID=1').fetchone()
    assert after.OnHand==stock.OnHand and after.Reserved==stock.Reserved+200
    assert db.execute('SELECT COUNT(*) FROM dbo.PointLedger WHERE OrderID=?',oid).fetchval()==0
    assert pay(client,oid).json['data']['status']=='PAID'
    fulfill(app,oid)
    row=db.execute('SELECT Status,CompletedAt,MemberID FROM dbo.SalesOrder WHERE OrderID=?',oid).fetchone()
    assert row.Status=='COMPLETED' and row.CompletedAt
    assert row.MemberID==member
    assert db.execute('SELECT Points FROM dbo.Member WHERE MemberID=1').fetchval()==points+award
    assert db.execute('SELECT COUNT(*) FROM dbo.Member').fetchval()==count
    after=db.execute('SELECT OnHand,Reserved FROM dbo.Stock WHERE IngredientID=1').fetchone()
    assert after.OnHand==stock.OnHand-200 and after.Reserved==stock.Reserved
    assert db.execute('SELECT COUNT(*) FROM dbo.StockMovement WHERE OrderID=?',oid).fetchval()==3
    cashier=app.test_client();signin(cashier,'cashier')
    assert send(cashier,f'/api/staff/orders/{oid}/handover').status_code==200
    assert db.execute('SELECT Points FROM dbo.Member WHERE MemberID=1').fetchval()==points+award


@pytest.mark.parametrize('paid',[False,True])
def test_cancel(client,db,paid):
    signin(client)
    before=db.execute('SELECT OnHand,Reserved FROM dbo.Stock WHERE IngredientID=1').fetchone()
    oid=create(client)
    if paid: pay(client,oid)
    assert send(client,f'/api/orders/{oid}/cancel',{'reason':'改变计划'}).json['data']['status']=='CANCELLED'
    assert send(client,f'/api/orders/{oid}/cancel',{'reason':'改变计划'}).status_code==200
    after=db.execute('SELECT OnHand,Reserved FROM dbo.Stock WHERE IngredientID=1').fetchone()
    assert tuple(before)==tuple(after)
    assert db.execute("SELECT COUNT(*) FROM dbo.Payment WHERE OrderID=? AND Kind='REFUND' AND Status='SUCCESS'",oid).fetchval()==int(paid)
    assert db.execute('SELECT COUNT(*) FROM dbo.PointLedger WHERE OrderID=?',oid).fetchval()==0


def test_cancel_after_making_denied(client,app,db):
    signin(client);oid=create(client);pay(client,oid)
    maker=app.test_client();signin(maker,'maker')
    assert send(maker,f'/api/staff/orders/{oid}/start').status_code==200
    assert send(client,f'/api/orders/{oid}/cancel').status_code==409
    assert send(maker,f'/api/staff/orders/{oid}/start').status_code==200
    assert db.execute('SELECT COUNT(*) FROM dbo.StockMovement WHERE OrderID=?',oid).fetchval()==3


def test_identity_and_permission(client,app):
    signin(client);oid=create(client)
    other=app.test_client();signin(other,'member2')
    assert other.get(f'/api/orders/{oid}').status_code==404
    assert send(other,f'/api/orders/{oid}/cancel').status_code==404
    assert client.get('/api/admin/stock').status_code==403
    assert send(client,'/api/staff/orders',{'items':[item()],'points_opt_in':False}).status_code==403
    maker=app.test_client();signin(maker,'maker')
    assert maker.get('/api/orders').status_code==403
    assert maker.get('/api/me/points').status_code==403
    cashier=app.test_client();signin(cashier,'cashier')
    assert send(cashier,'/api/admin/stock/receipts',{'ingredient_id':1,'quantity':'1','note':'x'}).status_code==403


@pytest.mark.parametrize('bad',[0,-1,1.5,True,'1',100])
def test_invalid_quantity(client,bad):
    signin(client)
    r=send(client,'/api/orders',{'items':[item(qty=bad)]})
    assert r.status_code==400,r.json


def test_parameterized_login(client,db):
    r=send(client,'/api/auth/login',{'login':"' OR 1=1;--",'password':PASSWORD})
    assert r.status_code==401
    assert db.execute('SELECT COUNT(*) FROM dbo.Product').fetchval()>=3


def test_dedup(client,db):
    signin(client);key=str(uuid4())
    before=db.execute('SELECT COUNT(*) FROM dbo.SalesOrder').fetchval()
    first=create(client,key=key)
    assert create(client,key=key)==first
    assert db.execute('SELECT COUNT(*) FROM dbo.SalesOrder').fetchval()==before+1
    assert send(client,'/api/orders',{'items':[item(qty=2)]},key=key).status_code==409


@pytest.mark.parametrize('stage',['items','reserve'])
def test_create_rollback(client,app,db,stage):
    signin(client)
    before=tuple(db.execute('SELECT COUNT(*),SUM(GoodsAmount) FROM dbo.SalesOrder').fetchone())
    reserved=db.execute('SELECT SUM(Reserved) FROM dbo.Stock').fetchval()
    app.config['FAIL_AT']=stage
    r=send(client,'/api/orders',{'items':[item()]})
    assert r.status_code==500
    assert tuple(db.execute('SELECT COUNT(*),SUM(GoodsAmount) FROM dbo.SalesOrder').fetchone())==before
    assert db.execute('SELECT SUM(Reserved) FROM dbo.Stock').fetchval()==reserved


@pytest.mark.parametrize('outcome',['FAILED','VERIFYING'])
def test_payment_failure_recovery(client,app,db,outcome):
    signin(client);oid=create(client)
    app.config['PAYMENT_OUTCOME']=outcome
    r=pay(client,oid)
    assert r.json['data']['payment_status']==outcome
    assert db.execute('SELECT Status FROM dbo.SalesOrder WHERE OrderID=?',oid).fetchval()=='PENDING'
    app.config['PAYMENT_OUTCOME']=None
    if outcome=='VERIFYING':
        assert send(client,f'/api/orders/{oid}/cancel').status_code==409
        assert send(client,f'/api/orders/{oid}/pay').status_code==409
        assert send(client,f'/api/orders/{oid}/reconcile').json['data']['status']=='PAID'
    else:
        assert pay(client,oid).json['data']['status']=='PAID'


def test_payment_result_rollback_reconciles(client,app,db):
    signin(client);oid=create(client)
    app.config['FAIL_AT']='payment_result'
    assert send(client,f'/api/orders/{oid}/pay').status_code==500
    assert db.execute('SELECT Status FROM dbo.Payment WHERE OrderID=?',oid).fetchval()=='PENDING'
    app.config['FAIL_AT']=None
    assert send(client,f'/api/orders/{oid}/reconcile').json['data']['status']=='PAID'


def test_edit_and_revision(client,db):
    signin(client);oid=create(client)
    data={'revision':1,'items':[{**item(qty=2),'line_number':1},item(pid=2)]}
    assert send(client,f'/api/orders/{oid}/items',data,method='PUT').status_code==200
    assert db.execute('SELECT GoodsAmount FROM dbo.SalesOrder WHERE OrderID=?',oid).fetchval()==40
    assert db.execute('SELECT ReservedQuantity FROM dbo.StockReservation WHERE OrderID=? AND IngredientID=1',oid).fetchval()==700
    assert send(client,f'/api/orders/{oid}/items',data,method='PUT').status_code==409


def test_stock_shortage_rolls_back(client,db):
    signin(client)
    before=db.execute('SELECT COUNT(*) FROM dbo.SalesOrder').fetchval()
    assert send(client,'/api/orders',{'items':[item(qty=99),item(pid=2,qty=99)]}).status_code==409
    assert db.execute('SELECT COUNT(*) FROM dbo.SalesOrder').fetchval()==before


def test_database_grants(app):
    conn=pyodbc.connect(base_connection(app.config['TEST_DATABASE']),autocommit=True)
    try:
        conn.execute("EXECUTE AS USER='tea_app_member'")
        for sql in ('SELECT * FROM app.AppAccount','UPDATE dbo.Stock SET OnHand=OnHand','EXEC app.stock',"CREATE TABLE dbo.Unsafe(x int)"):
            with pytest.raises(pyodbc.Error):conn.execute(sql)
        assert conn.execute('EXEC app.catalog').fetchone()
    finally:
        conn.execute('REVERT');conn.close()


def test_admin_workflow(client,db):
    signin(client,'manager')
    suffix=uuid4().hex[:6]
    iid=send(client,'/api/admin/ingredients',{'name':'测试物料'+suffix,'unit':'克'}).json['data']['IngredientID']
    assert send(client,'/api/admin/stock/receipts',{'ingredient_id':iid,'quantity':'500.000','note':'验收入库'}).status_code==200
    pid=send(client,'/api/admin/products',{'code':'T-'+suffix,'name':'测试饮品','size':'中杯','price':'13.50'}).json['data']['ProductID']
    assert send(client,f'/api/admin/products/{pid}/recipe',{'items':[{'ingredient_id':iid,'quantity':'10.000'}]},method='PUT').status_code==200
    assert send(client,f'/api/admin/products/{pid}',{'code':'T-'+suffix,'name':'测试饮品','size':'中杯','price':'13.50','active':True},method='PATCH').status_code==200
    oid=create(client,True,items=[item(pid)])
    assert send(client,f'/api/admin/products/{pid}/recipe',{'items':[{'ingredient_id':iid,'quantity':'11.000'}]},method='PUT').status_code==409
    assert db.execute('SELECT OnHand,Reserved FROM dbo.Stock WHERE IngredientID=?',iid).fetchone().Reserved==10


def test_concurrent_last_stock(app,db):
    manager=app.test_client();signin(manager,'manager')
    suffix=uuid4().hex[:6]
    iid=send(manager,'/api/admin/ingredients',{'name':'最后一杯'+suffix,'unit':'套'}).json['data']['IngredientID']
    send(manager,'/api/admin/stock/receipts',{'ingredient_id':iid,'quantity':'1','note':'一杯库存'})
    pid=send(manager,'/api/admin/products',{'code':'LAST-'+suffix,'name':'最后一杯','size':'中杯','price':'1'}).json['data']['ProductID']
    send(manager,f'/api/admin/products/{pid}/recipe',{'items':[{'ingredient_id':iid,'quantity':'1'}]},method='PUT')
    send(manager,f'/api/admin/products/{pid}',{'code':'LAST-'+suffix,'name':'最后一杯','size':'中杯','price':'1','active':True},method='PATCH')
    barrier=Barrier(2)
    def submit(name):
        c=app.test_client();signin(c,name);barrier.wait(timeout=10)
        return send(c,'/api/orders',{'items':[item(pid)]}).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(submit,['member1','member2']))
    assert sorted(results)==[201,409]
    row=db.execute('SELECT OnHand,Reserved FROM dbo.Stock WHERE IngredientID=?',iid).fetchone()
    assert row.OnHand==row.Reserved==1


def test_concurrent_identical_request(app,db):
    barrier=Barrier(2);key=str(uuid4())
    before=db.execute('SELECT COUNT(*) FROM dbo.SalesOrder').fetchval()
    def submit(_):
        c=app.test_client();signin(c);barrier.wait(timeout=10)
        response=send(c,'/api/orders',{'items':[item()]},key=key)
        assert response.status_code==201,response.json
        return response.json['data']['order_id']
    with ThreadPoolExecutor(max_workers=2) as pool:
        ids=list(pool.map(submit,range(2)))
    assert len(set(ids))==1
    assert db.execute('SELECT COUNT(*) FROM dbo.SalesOrder').fetchval()==before+1


def test_cancel_races_production(client,app,db):
    signin(client);oid=create(client);pay(client,oid)
    barrier=Barrier(2)
    def run(kind):
        c=app.test_client();signin(c,'maker' if kind=='start' else 'member1');barrier.wait(timeout=10)
        return send(c,f'/api/staff/orders/{oid}/start' if kind=='start' else f'/api/orders/{oid}/cancel').status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(run,['start','cancel']))
    assert sorted(results)==[200,409],results
    status=db.execute('SELECT Status FROM dbo.SalesOrder WHERE OrderID=?',oid).fetchval()
    movements=db.execute('SELECT COUNT(*) FROM dbo.StockMovement WHERE OrderID=?',oid).fetchval()
    assert (status,movements) in [('MAKING',3),('CANCELLED',0)]


@pytest.mark.parametrize('outcome',['FAILED','VERIFYING'])
def test_refund_failure(client,app,db,outcome):
    signin(client);oid=create(client);pay(client,oid)
    app.config['PAYMENT_OUTCOME']=outcome
    r=send(client,f'/api/orders/{oid}/cancel')
    assert r.json['data']['payment_status']==outcome
    assert db.execute('SELECT Status FROM dbo.SalesOrder WHERE OrderID=?',oid).fetchval()=='PAID'
    assert db.execute("SELECT COUNT(*) FROM dbo.StockReservation WHERE OrderID=? AND Status='RESERVED'",oid).fetchval()==3
    app.config['PAYMENT_OUTCOME']=None
    if outcome=='VERIFYING':
        maker=app.test_client();signin(maker,'maker')
        assert send(maker,f'/api/staff/orders/{oid}/start').status_code==409
        assert send(client,f'/api/orders/{oid}/reconcile').json['data']['status']=='CANCELLED'
    else:
        assert send(client,f'/api/orders/{oid}/cancel').json['data']['status']=='CANCELLED'


@pytest.mark.parametrize('stage',['consume','points'])
def test_fulfillment_rollback(client,app,db,stage):
    signin(client);oid=create(client);pay(client,oid)
    maker=app.test_client();signin(maker,'maker')
    before=tuple(db.execute('SELECT OnHand,Reserved FROM dbo.Stock WHERE IngredientID=1').fetchone())
    points=db.execute('SELECT Points FROM dbo.Member WHERE MemberID=1').fetchval()
    if stage=='consume':
        app.config['FAIL_AT']=stage
        assert send(maker,f'/api/staff/orders/{oid}/start').status_code==500
        assert tuple(db.execute('SELECT OnHand,Reserved FROM dbo.Stock WHERE IngredientID=1').fetchone())==before
        assert db.execute('SELECT COUNT(*) FROM dbo.StockMovement WHERE OrderID=?',oid).fetchval()==0
    else:
        assert send(maker,f'/api/staff/orders/{oid}/start').status_code==200
        assert send(maker,f'/api/staff/orders/{oid}/ready').status_code==200
        cashier=app.test_client();signin(cashier,'cashier')
        app.config['FAIL_AT']=stage
        assert send(cashier,f'/api/staff/orders/{oid}/handover').status_code==500
        assert db.execute('SELECT Status FROM dbo.SalesOrder WHERE OrderID=?',oid).fetchval()=='READY'
        assert db.execute('SELECT Points FROM dbo.Member WHERE MemberID=1').fetchval()==points
        assert db.execute('SELECT COUNT(*) FROM dbo.PointLedger WHERE OrderID=?',oid).fetchval()==0


def test_edit_keeps_price_snapshot(client,app,db):
    signin(client);oid=create(client)
    manager=app.test_client();signin(manager,'manager')
    data={'code':'TEA-M','name':'原味奶茶','size':'中杯','price':'12.50','active':True}
    assert send(manager,'/api/admin/products/1',data,method='PATCH').status_code==200
    edited={'revision':1,'items':[{**item(qty=2),'line_number':1},item()]}
    assert send(client,f'/api/orders/{oid}/items',edited,method='PUT').status_code==200
    prices=db.execute('SELECT UnitPrice FROM dbo.OrderItem WHERE OrderID=? ORDER BY LineNumber',oid).fetchall()
    assert [str(r[0]) for r in prices]==['12.00','12.50']
    data['price']='12.00'
    send(manager,'/api/admin/products/1',data,method='PATCH')


def test_employee_disabled(client,db):
    signin(client,'cashier')
    db.execute('UPDATE dbo.Employee SET IsActive=0 WHERE EmployeeID=2')
    try: assert client.get('/api/orders').status_code==401
    finally: db.execute('UPDATE dbo.Employee SET IsActive=1 WHERE EmployeeID=2')


def test_constraints_friendly(client):
    signin(client,'manager')
    r=send(client,'/api/admin/ingredients',{'name':'茶汤','unit':'毫升'})
    assert r.status_code==409
    assert r.json['code']=='DATA_CONFLICT'
    assert 'SQL' not in r.json['message']


def test_database_failure_friendly(client,app):
    previous=dict(app.config['CONNECTIONS'])
    app.config['CONNECTIONS']['auth']='DRIVER={ODBC Driver 18 for SQL Server};SERVER=invalid-test-host;DATABASE=missing;Trusted_Connection=yes;'
    try:
        r=client.get('/api/catalog')
        assert r.status_code==503
        assert 'invalid-test-host' not in str(r.json)
    finally: app.config['CONNECTIONS']=previous


def test_final_accounting(db):
    assert db.execute('SELECT COUNT(*) FROM dbo.Stock WHERE OnHand<Reserved OR Reserved<0').fetchval()==0
    assert db.execute("SELECT COUNT(*) FROM dbo.Stock s WHERE s.Reserved<>COALESCE((SELECT SUM(r.ReservedQuantity) FROM dbo.StockReservation r WHERE r.IngredientID=s.IngredientID AND r.Status='RESERVED'),0)").fetchval()==0
    assert db.execute('SELECT COUNT(*) FROM dbo.Stock s WHERE s.OnHand<>(SELECT SUM(m.Delta) FROM dbo.StockMovement m WHERE m.IngredientID=s.IngredientID)').fetchval()==0
    assert db.execute('SELECT COUNT(*) FROM dbo.Member m WHERE m.Points<>COALESCE((SELECT SUM(p.Delta) FROM dbo.PointLedger p WHERE p.MemberID=m.MemberID),0)').fetchval()==0
    assert db.execute('SELECT COUNT(*) FROM dbo.SalesOrder o JOIN app.OrderContext c ON c.OrderID=o.OrderID WHERE o.GoodsAmount<>(SELECT SUM(i.LineAmount) FROM dbo.OrderItem i WHERE i.OrderID=o.OrderID)').fetchval()==0
