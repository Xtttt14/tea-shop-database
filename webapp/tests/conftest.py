import os
from pathlib import Path
import sys
from datetime import datetime
import uuid
import json
import hashlib
from importlib.metadata import version
import pytest
import pyodbc

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tea_shop import create_app,load_env
from tea_shop.db import base_connection
from manage import init,seed,provision

PASSWORD='Testing2026-Only!'


@pytest.fixture(scope='session')
def app():
    load_env()
    mode=os.environ.get('TEA_TEST_INDEPENDENT','1')
    if mode not in ('0','1'):
        raise ValueError('TEA_TEST_INDEPENDENT must be 1 (standard) or 0 (explicit local impersonation)')
    database='TeaShopTest_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6]
    os.environ['TEA_DATABASE']=database
    os.environ['TEA_TRUST_CERTIFICATE']='yes'
    init(database)
    seed(database,PASSWORD)
    independent=mode=='1'
    connections=provision(database) if independent else {}
    application=create_app({'TESTING':True,'SECRET_KEY':'integration-test-only-key-32-characters','DEV_IMPERSONATE':not independent,'CONNECTIONS':connections})
    application.config['TEST_DATABASE']=database
    yield application
    evidence=Path(__file__).resolve().parents[2]/'result/generated/application'
    evidence.mkdir(parents=True,exist_ok=True)
    source=Path(__file__).resolve().parents[1]
    manifest={'database':database,'completed_at':datetime.now().isoformat(),'scope':'isolated real SQL Server; all test databases retained',
              'connection_mode':'independent-contained-users' if independent else 'restricted-impersonation',
              'versions':{name:version(name) for name in ('Flask','pyodbc','pytest')},
              'source_sha256':{str(path.relative_to(source)):hashlib.sha256(path.read_bytes()).hexdigest()
                               for path in sorted(source.rglob('*.py')) if not any(x.startswith('.') for x in path.relative_to(source).parts)}}
    (evidence/'test-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print('\nRetained isolated test database:',database)


@pytest.fixture
def client(app):
    app.config['FAIL_AT']=None
    app.config['PAYMENT_OUTCOME']=None
    return app.test_client()


@pytest.fixture
def db(app):
    conn=pyodbc.connect(base_connection(app.config['TEST_DATABASE']),autocommit=True)
    yield conn
    conn.close()


def token(client):
    return client.get('/api/me').json['data']['csrf_token']


def send(client,url,data=None,method='POST',key=None):
    return client.open(url,method=method,json=data if data is not None else {},headers={'X-CSRF-Token':token(client),'Idempotency-Key':key or str(uuid.uuid4())})


def signin(client,name='member1'):
    response=send(client,'/api/auth/login',{'login':name,'password':PASSWORD})
    assert response.status_code==200,response.json
    return response


def item(pid=1,qty=1):
    return {'product_id':pid,'quantity':qty,'sugar':'半糖','temperature':'少冰'}


def create(client,counter=False,member=None,opt=False,items=None,key=None):
    data={'items':items or [item()]}
    if counter:
        data.update(member_id=member,points_opt_in=opt)
    response=send(client,'/api/staff/orders' if counter else '/api/orders',data,key=key)
    assert response.status_code==201,response.json
    return response.json['data']['order_id']


def pay(client,oid):
    r=send(client,f'/api/orders/{oid}/pay')
    assert r.status_code==200,r.json
    return r


def fulfill(app,oid):
    maker=app.test_client()
    signin(maker,'maker')
    for action in ('start','ready'):
        r=send(maker,f'/api/staff/orders/{oid}/{action}')
        assert r.status_code==200,r.json
    cashier=app.test_client()
    signin(cashier,'cashier')
    r=send(cashier,f'/api/staff/orders/{oid}/handover')
    assert r.status_code==200,r.json
