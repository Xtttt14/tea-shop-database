"""Deploy inventory action fixes to the dedicated application copy, with evidence.

Stop the local application before running this offline administrative script.
"""
from pathlib import Path
import sys
import json
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'webapp'))
import pyodbc
from tea_shop import load_env
from tea_shop.db import base_connection, OPTIONS
from tea_shop.stock_sql import RETIRED
from manage import complete, snapshot, install_procedures

load_env()
database='TeaShopApp_20261014_MVP2'
conn=pyodbc.connect(base_connection(database),autocommit=True)
try:
    before=snapshot(conn)
    stamp=datetime.now().strftime('%Y%m%d_%H%M%S')
    backup=conn.execute("SELECT CONVERT(nvarchar(4000),SERVERPROPERTY('InstanceDefaultDataPath'))").fetchval()+database+'_inventory_'+stamp+'.bak'
    complete(conn.execute('BACKUP DATABASE ['+database+'] TO DISK=? WITH COPY_ONLY,CHECKSUM',backup))
    complete(conn.execute('RESTORE VERIFYONLY FROM DISK=? WITH CHECKSUM',backup))
    conn.autocommit=False
    try:
        complete(conn.execute(OPTIONS))
        install_procedures(conn,database)
        after=snapshot(conn)
        if before!=after:
            raise RuntimeError('Business rows changed during procedure deployment')
        for name in RETIRED:
            if conn.execute('SELECT OBJECT_ID(?)','app.'+name).fetchval() is not None:
                raise RuntimeError('Retired procedure still installed: '+name)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
finally:
    conn.close()
result={'status':'PASSED','database':database,'captured_at':datetime.now(timezone.utc).isoformat(),
        'backup_verified':backup,'retired_procedures_removed':list(RETIRED),
        'business_before':before,'business_after':after,'business_rows_unchanged':True}
(Path(__file__).resolve().parent/'deployment.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print('PASS atomic procedure deployment; backup verified; all 20 business table row hashes unchanged')
