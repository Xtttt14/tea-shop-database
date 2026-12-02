"""Acceptance of the v2 storefront and mutable staff roles against SQL Server."""
from decimal import Decimal

from conftest import PASSWORD, send, signin, item, create, pay, fulfill


def test_staff_assignment_enforces_capabilities(app, db):
    manager, cashier, member = (app.test_client() for _ in range(3))
    for client, login, expected in ((manager,'manager',{'CASHIER','MAKE','MANAGE'}),(cashier,'cashier',{'CASHIER'})):
        result=send(client,'/api/auth/login',{'login':login,'password':PASSWORD,'portal':'staff'})
        assert result.status_code==200, result.json
        assert set(result.json['data']['actor']['permissions'])==expected
    wrong=send(member,'/api/auth/login',{'login':'member1','password':PASSWORD,'portal':'staff'})
    assert wrong.status_code==403
    signin(member)
    staff = manager.get('/api/admin/staff').json['data']['items']
    assert {row['LoginName'] for row in staff} == {'cashier','maker'}
    account_id = next(row['AccountID'] for row in staff if row['LoginName']=='cashier')
    path = f'/api/admin/staff/{account_id}/permissions'
    assert send(cashier, path, {'cashier':False,'make':True}, 'PUT').status_code == 403
    assert send(member, path, {'cashier':False,'make':True}, 'PUT').status_code == 403
    assert send(manager, '/api/admin/staff/5/permissions', {'cashier':False,'make':False}, 'PUT').status_code == 403
    assert cashier.get('/api/staff/making-queue').status_code == 403
    try:
        assert send(manager, path, {'cashier':False,'make':True}, 'PUT').status_code == 200
        assert cashier.get('/api/staff/making-queue').status_code == 200
        assert cashier.get('/api/orders').status_code == 403
        assert cashier.get('/api/admin/stock').status_code == 403
        assert db.execute(
            'SELECT COUNT(*) FROM app.StaffPermissionAudit WHERE StaffAccountID=? AND BeforeCashier=1 AND AfterMake=1',
            account_id
        ).fetchval() == 1
    finally:
        assert send(manager, path, {'cashier':True,'make':False}, 'PUT').status_code == 200


def test_discount_points_and_history(app, db):
    member = app.test_client()
    signin(member)
    # Earlier scenarios may have advanced the member to gold tier.
    previous = db.execute('SELECT Points FROM dbo.Member WHERE MemberID=1').fetchval()
    assert len(member.get('/api/catalog').json['data']['items']) >= 9
    order = send(member, '/api/orders', {'items':[item(qty=5)]})
    assert order.status_code == 201, order.json
    data = order.json['data']
    discount = Decimal('6') if previous>=100 else Decimal('3')
    assert Decimal(data['discount']) == discount
    oid = data['order_id']
    assert Decimal(data['payable']) == 60-discount
    assert db.execute('SELECT Points FROM dbo.Member WHERE MemberID=1').fetchval() == previous
    pay(member, oid)
    fulfill(app, oid)
    data = member.get('/api/me/points').json['data']
    assert data['member']['Points'] == previous+int(60-discount)
    awards = [r for r in data['items'] if r['OrderID']==oid]
    assert len(awards)==1 and awards[0]['OccurredAt']
    assert db.execute('SELECT UnitPrice FROM dbo.OrderItem WHERE OrderID=?',oid).fetchval() == 12


def test_web_restock_receives_once_and_audits(app, db):
    client = app.test_client()
    signin(client,'manager')
    available = db.execute('SELECT OnHand FROM dbo.Stock WHERE IngredientID=1').fetchval()
    created = send(client,'/api/admin/restocks',{'note':'v2 acceptance', 'items':[{'ingredient_id':1,'quantity':'7'}]})
    assert created.status_code == 201, created.json
    doc = created.json['data']['RestockID']
    assert db.execute('SELECT OnHand FROM dbo.Stock WHERE IngredientID=1').fetchval() == available
    for expected in (True,False):
        response=send(client,f'/api/admin/restocks/{doc}/receive')
        assert response.status_code==200, response.json
        assert response.json['data']['Changed'] is expected
    assert db.execute('SELECT OnHand FROM dbo.Stock WHERE IngredientID=1').fetchval() == available+7
    assert any(row['RestockID']==doc and row['Status']=='RECEIVED'
               for row in client.get('/api/admin/restocks').json['data']['items'])
    assert any(audit['IngredientID']==1 and Decimal(audit['QuantityDelta'])==7 and audit['EmployeeID']==1
               for audit in client.get('/api/admin/stock-audit').json['data']['items'])
    sales=client.get('/api/admin/sales?start=2026-09-09&end=2026-09-09').json['data']
    assert sales['summary']['OrderCount']==6 and sales['summary']['SalesQuantity']==7
    change=send(client,'/api/admin/products/1/stock-adjustment',{'quantity':1,'note':'one cup inventory correction'})
    assert change.status_code==200, change.json
    assert db.execute('SELECT OnHand FROM dbo.Stock WHERE IngredientID=1').fetchval()==available+207


def test_cancel_options_enforce_channel_and_release_once(app, db):
    guest, member, cashier, maker = (app.test_client() for _ in range(4))
    signin(member)
    signin(cashier, 'cashier')
    signin(maker, 'maker')
    before = db.execute('SELECT Reserved FROM dbo.Stock WHERE IngredientID=1').fetchval()
    oid = create(cashier,counter=True,member=1,opt=True)
    route = f'/api/orders/{oid}'
    assert member.get(route).json['data']['order']['CanCancel'] is False
    assert cashier.get(route).json['data']['order']['CanCancel'] is True
    assert next(row for row in cashier.get('/api/orders').json['data']['items'] if row['OrderID']==oid)['CanCancel']
    for denied, status in ((guest,401),(member,403),(maker,403)):
        assert send(denied,route+'/cancel',{'reason':'无权限'}).status_code == status
    assert db.execute('SELECT Reserved FROM dbo.Stock WHERE IngredientID=1').fetchval() == before+200
    reason = '顾客在柜台申请取消'
    for _ in range(2):
        result = send(cashier,route+'/cancel',{'reason':reason})
        assert result.json['data']['status']=='CANCELLED'
    details = cashier.get(route).json['data']
    assert details['order']['CancelledAt'] and details['order']['CancelReason']==reason
    assert not details['order']['CanCancel'] and not details['payments']
    assert db.execute('SELECT Reserved FROM dbo.Stock WHERE IngredientID=1').fetchval() == before
    assert db.execute('SELECT COUNT(*) FROM dbo.PointLedger WHERE OrderID=?',oid).fetchval() == 0
    assert db.execute("SELECT COUNT(*) FROM app.OperationEvent WHERE OrderID=? AND Operation='CANCEL'",oid).fetchval() == 1
