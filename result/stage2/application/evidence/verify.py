"""Verify deployed actions with real runtime identities; no business writes."""
import sys
import os
import json
import re
import secrets
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'webapp'))
import pyodbc
from tea_shop import load_env
from tea_shop.db import base_connection, OPTIONS
from tea_shop.repositories import QUERIES
from tea_shop.db_security import procedure_sql
from tea_shop.stock_sql import RETIRED
from manage import execute_file

load_env()
root=Path(__file__).resolve().parents[3]
conn=pyodbc.connect(base_connection('TeaShopApp_20261014_MVP2'),autocommit=True)
result={'status':'PASSED','captured_at':datetime.now(timezone.utc).isoformat()}
try:
    execute_file(conn,root/'sql/app/regression-app.sql','TeaShopApp_20261014_MVP2')
    result['application_reconciliation']='PASSED'
    result['retired_procedures_absent']=all(conn.execute('SELECT OBJECT_ID(?)','app.'+name).fetchval() is None for name in RETIRED)
    assert result['retired_procedures_absent']
    def canonical(sql):
        return re.sub(r'^CREATE\s+(?:OR\s+ALTER\s+)?PROCEDURE','CREATE PROCEDURE',sql or '',count=1,flags=re.I)
    result['procedure_source_mismatches']=[name for name,query in QUERIES.items()
        if canonical(conn.execute('SELECT OBJECT_DEFINITION(OBJECT_ID(?))','app.'+name).fetchval())!=canonical(procedure_sql(name,query))]
    assert not result['procedure_source_mismatches']
    result['registered_procedures']=len(QUERIES)
    oid=conn.execute("SELECT TOP 1 o.OrderID FROM dbo.SalesOrder o JOIN app.OrderContext c ON c.OrderID=o.OrderID WHERE o.MemberID=1 AND o.Channel='ONLINE' AND o.Status='COMPLETED' ORDER BY o.OrderID DESC").fetchval()
    assert oid is not None
finally:
    conn.close()
assert os.environ.get('TEA_DEV_IMPERSONATE')=='0'
result['impersonation']=False
result['identities']=[]
expected={'auth':(0,0,0,0),'member':(1,1,0,0),'cashier':(1,1,0,0),'maker':(0,0,1,0),'manager':(1,1,1,1)}
actions=('reservations_sync','reservations_release','start_production','inventory_change')
ticket=secrets.token_hex(32)
for role in expected:
    db=pyodbc.connect(os.environ['TEA_CONNECTION_'+role.upper()],autocommit=True)
    try:
        db.execute(OPTIONS)
        identity=db.execute("SELECT USER_NAME(),IS_MEMBER('db_owner')").fetchone()
        assert identity[0]=='tea_app_'+role and identity[1]==0
        permissions=tuple(bool(db.execute("SELECT HAS_PERMS_BY_NAME(?,'OBJECT','EXECUTE')",'app.'+name).fetchval()) for name in actions)
        assert permissions==tuple(bool(x) for x in expected[role])
        result['identities'].append({'role':role,'user':identity[0],'db_owner':False,'action_execute':dict(zip(actions,permissions))})
        if role=='auth':
            cursor=db.execute('EXEC app.issue_ticket ?,?',1,ticket)
            while cursor.nextset():pass
        if role=='member':
            db.execute("EXEC sys.sp_set_session_context @key=N'tea_ticket',@value=?,@read_only=1",ticket)
            try:
                db.execute('EXEC app.reservations_sync ?',oid)
            except pyodbc.Error as error:
                assert '57204' in str(error)
                result['completed_order_reservation_rejected']=True
            else:raise AssertionError('Completed order reservation was allowed')
        if role=='maker':
            try:
                db.execute("EXEC app.inventory_change 1,'ADJUST',1,N'verification denial'")
            except pyodbc.Error as error:
                assert '229' in str(error)
                result['maker_adjustment_rejected']=True
            else:raise AssertionError('Maker inventory adjustment was allowed')
    finally:
        db.close()
(Path(__file__).resolve().parent/'final-check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print('PASS deployed permission matrix, closed-order rejection, maker adjustment denial, source consistency and reconciliation')
