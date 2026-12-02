"""Read-only check of generated ER entities/fields/keys/FKs against SQL Server."""
import argparse
import importlib.util
import json
from pathlib import Path
import pyodbc

p=argparse.ArgumentParser()
p.add_argument('--server',default=r'.\SQLEXPRESS')
p.add_argument('--driver',default='ODBC Driver 18 for SQL Server')
p.add_argument('--prefix',required=True)
p.add_argument('--output',required=True)
args=p.parse_args()
root=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('er_builder',root/'sql/tools/build-er.py')
er=importlib.util.module_from_spec(spec);spec.loader.exec_module(er)
report={}
for version,suffix in [('v01','v01'),('v1','v10')]:
    conn=pyodbc.connect('DRIVER={'+args.driver+'};SERVER='+args.server+';DATABASE='+args.prefix+'_'+suffix+';Trusted_Connection=yes;TrustServerCertificate=yes;')
    columns={}
    for row in conn.execute("SELECT t.name,c.name,ty.name,c.max_length,c.precision,c.scale FROM sys.tables t JOIN sys.columns c ON c.object_id=t.object_id JOIN sys.types ty ON ty.user_type_id=c.user_type_id WHERE t.schema_id=SCHEMA_ID('dbo') ORDER BY t.name,c.column_id"):
        table,col,typ,length,prec,scale=row
        if typ in ('varchar','nvarchar'): typ+=f'({length//2 if typ=="nvarchar" else length})'
        elif typ=='decimal':typ+=f'({prec},{scale})'
        elif typ=='datetime2':typ+=f'({scale})'
        columns.setdefault(table,[]).append((col,typ))
    expected={k:[(n,t) for n,t,u,f in v] for k,v in er.tables.items()}
    if version=='v1': expected['PointExchangeEvent']=[c for c in expected.pop('PointExchange') if c[0] not in ('MemberID','CouponID')]
    assert columns==expected, f'{version} field/type mismatch'
    pks={}
    for table,col in conn.execute("SELECT t.name,c.name FROM sys.tables t JOIN sys.indexes i ON i.object_id=t.object_id AND i.is_primary_key=1 JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id WHERE t.schema_id=SCHEMA_ID('dbo') ORDER BY t.name,ic.key_ordinal"):
        pks.setdefault(table,[]).append(col)
    expected_keys={k:list(v) for k,v in er.keys.items()}
    if version=='v1': expected_keys['PointExchangeEvent']=expected_keys.pop('PointExchange')
    assert pks==expected_keys,f'{version} primary key mismatch'
    actual_edges=[]
    for parent,child,cols in conn.execute("SELECT OBJECT_NAME(f.referenced_object_id),OBJECT_NAME(f.parent_object_id),STRING_AGG(CONVERT(nvarchar(max),c.name),',') WITHIN GROUP(ORDER BY fc.constraint_column_id) FROM sys.foreign_keys f JOIN sys.foreign_key_columns fc ON fc.constraint_object_id=f.object_id JOIN sys.columns c ON c.object_id=fc.parent_object_id AND c.column_id=fc.parent_column_id WHERE OBJECT_SCHEMA_NAME(f.parent_object_id)='dbo' GROUP BY f.object_id,f.referenced_object_id,f.parent_object_id"):
        actual_edges.append((parent,child,cols))
    expected_edges=[(p,c,f) for p,c,f,o in er.edges]
    if version=='v1':expected_edges=[('PointExchangeEvent' if p=='PointExchange' else p,'PointExchangeEvent' if c=='PointExchange' else c,f) for p,c,f in expected_edges if not(c=='PointExchange' and p in ('Member','Coupon'))]
    assert sorted(actual_edges)==sorted(expected_edges),f'{version} FK mismatch'
    report[version]={'status':'PASSED','tables':len(columns),'columns':columns,'primaryKeys':pks,'foreignKeys':sorted(actual_edges)}
    conn.close()
Path(args.output).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('PASS: both ER versions match actual database fields, types, primary keys and all foreign keys')
