"""Read-only reproduction of database-role query scope; never modifies orders."""
from pathlib import Path
import sys
import json
import pyodbc

root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root/'webapp'))
from tea_shop.db import base_connection

conn=pyodbc.connect(base_connection('TeaShopApp_20261014_MVP2'),autocommit=True)
try:
    conn.execute("EXECUTE AS USER='tea_app_member'")
    result={'execution_identity':conn.execute('SELECT USER_NAME()').fetchval(),
            'scope':'Database role only; not a reproduced HTTP authorization bypass',
            'nonmember_order_8_with_all_false':len(conn.execute('EXEC app.order_read ?,?,?',8,1,False).fetchall()),
            'nonmember_order_8_with_all_true':len(conn.execute('EXEC app.order_read ?,?,?',8,1,True).fetchall())}
finally:
    conn.execute('REVERT')
    conn.close()
Path(__file__).with_name('permission-scope.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
