"""Export read/denial/error examples with matching sanitized logs. No business writes."""
from pathlib import Path
import json
import os
import uuid
from tea_shop import create_app

out=Path(__file__).resolve().parents[1]/'result/generated/application'
out.mkdir(parents=True,exist_ok=True)
os.environ['TEA_LOG_PATH']=str(out/'response-logs.txt')
app=create_app({'TESTING':True})
client=app.test_client()
samples=[]


def call(label,path,method='GET',data=None,csrf=True):
    headers={}
    if method!='GET' and csrf:
        token=client.get('/api/me').json['data']['csrf_token']
        headers={'X-CSRF-Token':token,'Idempotency-Key':str(uuid.uuid4())}
    response=client.open(path,method=method,json=data,headers=headers)
    samples.append({'case':label,'method':method,'path':path,'http_status':response.status_code,'response':response.json})
    return response


def login(name):
    token=client.get('/api/me').json['data']['csrf_token']
    result=client.post('/api/auth/login',json={'login':name,'password':os.environ.get('TEA_DEMO_PASSWORD','TeaShopDemo2026!')},headers={'X-CSRF-Token':token})
    if result.status_code!=200:raise RuntimeError('Demo account login failed')


call('公开菜单成功','/api/catalog')
call('未登录读取订单','/api/orders')
call('缺少CSRF','/api/auth/login','POST',{},False)
login('member1')
call('非法商品数量','/api/orders','POST',{'items':[{'product_id':1,'quantity':0}]})
call('非本人订单','/api/orders/8')
call('会员读取库存管理','/api/admin/stock')
login('manager')
call('唯一约束冲突','/api/admin/ingredients','POST',{'name':'茶汤','unit':'毫升'})
old=dict(app.config['CONNECTIONS'])
app.config['CONNECTIONS']['auth']='DRIVER={ODBC Driver 18 for SQL Server};SERVER=invalid-test-host;DATABASE=missing;Trusted_Connection=yes;'
try:call('数据库连接失败','/api/catalog')
finally:app.config['CONNECTIONS']=old
assert [r['http_status'] for r in samples]==[200,401,403,400,404,403,409,503]
(out/'responses.json').write_text(json.dumps({'status':'PASSED','samples':samples},ensure_ascii=False,indent=2),encoding='utf-8')
print('PASS exported 8 real HTTP response examples and sanitized request-linked logs')
