from uuid import uuid4
import pytest
import pyodbc
from conftest import signin,send,create,pay,item
from tea_shop.database_errors import classify


def test_profile_single_source(client,db):
    signin(client)
    assert db.execute("SELECT COUNT(*) FROM sys.columns WHERE object_id=OBJECT_ID('app.AppAccount') AND name IN('Phone','DisplayName')").fetchval()==0
    assert db.execute("SELECT COUNT(*) FROM sys.columns WHERE object_id=OBJECT_ID('app.OrderContext') AND name IN('CreatedAt','PointsDecisionSource')").fetchval()==0
    assert db.execute("SELECT COUNT(*) FROM sys.columns WHERE object_id=OBJECT_ID('app.OperationEvent') AND name='EmployeeID'").fetchval()==0
    name=db.execute('SELECT DisplayName FROM dbo.Member WHERE MemberID=1').fetchval()
    db.execute("UPDATE dbo.Member SET DisplayName=N'单一资料来源' WHERE MemberID=1")
    try: assert client.get('/api/me').json['data']['actor']['name']=='单一资料来源'
    finally: db.execute('UPDATE dbo.Member SET DisplayName=? WHERE MemberID=1',name)


def test_database_member_identity_guards(client,db):
    signin(client);oid=create(client);pay(client,oid)
    ticket=uuid4().hex+uuid4().hex
    db.execute('EXEC app.issue_ticket ?,?',1,ticket)
    db.execute("EXECUTE AS USER='tea_app_member'")
    try:
        with pytest.raises(pyodbc.Error):db.execute('EXEC app.orders').fetchall()
        db.execute("EXEC sys.sp_set_session_context @key=N'tea_ticket',@value=?",ticket)
        assert db.execute('EXEC app.order_read ?',oid).fetchone()
        assert not db.execute('EXEC app.order_read ?',2).fetchall() # historical nonmember order
        with pytest.raises(pyodbc.Error):db.execute('EXEC app.order_read ?,?,?',2,1,1)
        with pytest.raises(pyodbc.Error):db.execute('EXEC app.items ?',2)
        with pytest.raises(pyodbc.Error):db.execute('EXEC app.order_status ?,?,?',oid,'PAID','MAKING')
        with pytest.raises(pyodbc.Error):db.execute('EXEC app.issue_ticket ?,?',2,uuid4().hex+uuid4().hex)
    finally:
        db.execute('REVERT')
    assert db.execute('SELECT Status FROM dbo.SalesOrder WHERE OrderID=?',oid).fetchval()=='PAID'


def test_ticket_cannot_switch_business_role(client,db):
    signin(client)
    ticket=uuid4().hex+uuid4().hex
    db.execute('EXEC app.issue_ticket ?,?',1,ticket)
    db.execute("EXECUTE AS USER='tea_app_manager'")
    try:
        db.execute("EXEC sys.sp_set_session_context @key=N'tea_ticket',@value=?",ticket)
        with pytest.raises(pyodbc.Error):db.execute('EXEC app.stock').fetchall()
    finally:db.execute('REVERT')


def test_identity_mapping_immutable(db):
    with pytest.raises(pyodbc.Error):db.execute('UPDATE app.AppAccount SET MemberID=2 WHERE AccountID=1')


def new_ingredient(client):
    response=send(client,'/api/admin/ingredients',{'name':'V2-'+uuid4().hex[:8],'unit':'克'})
    assert response.status_code==201,response.json
    return response.json['data']['IngredientID']


def test_loss_and_inventory_adjustment(client,db):
    signin(client,'manager');iid=new_ingredient(client)
    send(client,'/api/admin/stock/receipts',{'ingredient_id':iid,'quantity':'100','note':'入库'})
    loss={'ingredient_id':iid,'kind':'LOSS','quantity':'10.500','note':'洒漏登记'}
    key=str(uuid4())
    assert send(client,'/api/admin/stock/adjustments',loss,key=key).status_code==200
    assert send(client,'/api/admin/stock/adjustments',loss,key=key).status_code==200
    assert str(db.execute('SELECT OnHand FROM dbo.Stock WHERE IngredientID=?',iid).fetchval())=='89.500'
    target={'ingredient_id':iid,'kind':'ADJUST','target':'90.000','note':'管理员实物盘点'}
    assert send(client,'/api/admin/stock/adjustments',target).status_code==200
    assert db.execute('SELECT COUNT(*) FROM dbo.StockMovement WHERE IngredientID=?',iid).fetchval()==3
    target['target']='0'
    assert send(client,'/api/admin/stock/adjustments',target).status_code==200
    assert db.execute('SELECT OnHand FROM dbo.Stock WHERE IngredientID=?',iid).fetchval()==0
    assert send(client,f'/api/admin/ingredients/{iid}',{'reason':'有历史流水不可删除'},method='DELETE').status_code==409


def test_adjustment_cannot_consume_reserved(client,app,db):
    member=app.test_client();signin(member);create(member)
    signin(client,'manager')
    assert send(client,'/api/admin/stock/adjustments',{'ingredient_id':1,'kind':'ADJUST','target':'0','note':'非法盘点'}).status_code==409
    assert db.execute('SELECT COUNT(*) FROM dbo.Stock WHERE OnHand<Reserved').fetchval()==0


def test_safe_delete_unused_and_keep_history(client,db):
    signin(client,'manager');iid=new_ingredient(client)
    assert send(client,f'/api/admin/ingredients/{iid}',{'reason':'未使用测试物料清理'},method='DELETE').status_code==200
    assert db.execute('SELECT COUNT(*) FROM dbo.Ingredient WHERE IngredientID=?',iid).fetchval()==0
    pid=send(client,'/api/admin/products',{'code':'DEL-'+uuid4().hex[:8],'name':'测试临时商品','size':'中杯','price':'1.00'}).json['data']['ProductID']
    assert send(client,f'/api/admin/products/{pid}',{'reason':'未使用测试商品清理'},method='DELETE').status_code==200
    assert send(client,'/api/admin/products/1',{'reason':'历史商品不可删除'},method='DELETE').status_code==409
    assert db.execute('SELECT COUNT(*) FROM dbo.Product WHERE ProductID=1').fetchval()==1


def test_adjustment_and_delete_permissions(client):
    signin(client,'cashier')
    assert send(client,'/api/admin/stock/adjustments',{'ingredient_id':1,'kind':'LOSS','quantity':'1','note':'越权'}).status_code==403
    assert send(client,'/api/admin/products/1',{'reason':'越权'},method='DELETE').status_code==403


@pytest.mark.parametrize('state,native,expected',[('40001',1205,'TRANSACTION_CONFLICT'),('HYT00',0,'DATABASE_TIMEOUT'),('08001',0,'DATABASE_UNAVAILABLE'),('42000',3930,'TRANSACTION_FAILED'),('23000',547,'DATA_CONFLICT'),('42000',57203,'FORBIDDEN')])
def test_database_error_categories(state,native,expected):
    error=pyodbc.Error(state,f'Secret server and inputs ({native})')
    result=classify(error)
    assert result[0]==expected
    assert 'Secret' not in result[1]


def test_v2_final_accounting(db):
    from test_flows import test_final_accounting
    test_final_accounting(db)
