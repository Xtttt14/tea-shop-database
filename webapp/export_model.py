"""Export the real SQL Server schema as editable Mermaid and an application ER SVG."""
from pathlib import Path
import json
import html
import pyodbc
from tea_shop import load_env
from tea_shop.db import base_connection

load_env()
root=Path(__file__).resolve().parents[1]
out=root/'docs/stage2/diagrams'
out.mkdir(parents=True,exist_ok=True)
conn=pyodbc.connect(base_connection(),autocommit=True)
try:
    rows=conn.execute("""SELECT s.name,t.name,c.name,ty.name,c.max_length,c.precision,c.scale,c.is_nullable,
    CASE WHEN EXISTS(SELECT 1 FROM sys.indexes i JOIN sys.index_columns ic ON i.object_id=ic.object_id AND i.index_id=ic.index_id
    WHERE i.object_id=t.object_id AND i.is_primary_key=1 AND ic.column_id=c.column_id) THEN 1 ELSE 0 END IsPK
    FROM sys.schemas s JOIN sys.tables t ON s.schema_id=t.schema_id JOIN sys.columns c ON c.object_id=t.object_id
    JOIN sys.types ty ON ty.user_type_id=c.user_type_id WHERE s.name IN('dbo','app') ORDER BY s.name,t.name,c.column_id""").fetchall()
    foreign=conn.execute("""SELECT OBJECT_SCHEMA_NAME(f.parent_object_id),OBJECT_NAME(f.parent_object_id),COL_NAME(c.parent_object_id,c.parent_column_id),
    OBJECT_SCHEMA_NAME(f.referenced_object_id),OBJECT_NAME(f.referenced_object_id),COL_NAME(c.referenced_object_id,c.referenced_column_id),f.name
    FROM sys.foreign_keys f JOIN sys.foreign_key_columns c ON f.object_id=c.constraint_object_id
    WHERE OBJECT_SCHEMA_NAME(f.parent_object_id) IN('dbo','app') ORDER BY f.name,c.constraint_column_id""").fetchall()
finally:conn.close()
tables={}
for schema,table,column,typ,length,precision,scale,nullable,pk in rows:
    if typ in ('varchar','nvarchar','binary'):
        typ+=f'({"max" if length==-1 else length//2 if typ=="nvarchar" else length})'
    elif typ in ('decimal','numeric'):typ+=f'({precision},{scale})'
    elif typ=='datetime2':typ+=f'({scale})'
    tables.setdefault(schema+'.'+table,[]).append({'name':column,'type':typ,'nullable':bool(nullable),'pk':bool(pk)})
refs=[{'child':r[0]+'.'+r[1],'column':r[2],'parent':r[3]+'.'+r[4],'parent_column':r[5],'constraint':r[6]} for r in foreign]
(out/'schema.json').write_text(json.dumps({'tables':tables,'foreign_keys':refs},ensure_ascii=False,indent=2),encoding='utf-8')
mmd=['erDiagram']
for name,cols in tables.items():
    mmd.append('    '+name.replace('.','_')+' {')
    for col in cols:
        flags=['PK'] if col['pk'] else []
        if any(r['child']==name and r['column']==col['name'] for r in refs):flags.append('FK')
        mmd.append('        '+col['type'].replace(',','_')+' '+col['name']+(' '+','.join(flags) if flags else ''))
    mmd.append('    }')
groups={}
for r in refs:groups.setdefault(r['constraint'],[]).append(r)
for group in groups.values():
    r=group[0];cols=[c for c in tables[r['child']] if c['name'] in [x['column'] for x in group]]
    optional=any(c['nullable'] for c in cols)
    one_to_one=(r['child'] in ('dbo.Stock','dbo.Delivery','dbo.OrderPromotionUsage','app.OrderContext')
                or (r['child']=='app.AppAccount' and r['column'] in ('MemberID','EmployeeID')))
    mmd.append(f'    {r["parent"].replace(".","_")} {"o|" if optional else "||"}--{"o|" if one_to_one else "o{"} {r["child"].replace(".","_")} : "'+','.join(x['column'] for x in group)+'"')
(out/'full-er.mmd').write_text('\n'.join(mmd)+'\n',encoding='utf-8')
positions={'dbo.Member':(35,90),'dbo.Employee':(410,90),'dbo.SalesOrder':(785,90),
           'app.AppAccount':(35,340),'app.AccountPermission':(410,340),'app.OrderContext':(785,340),
           'app.AccessTicket':(35,710),'app.RequestDedup':(410,710),'app.OperationEvent':(785,710)}
svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1170" height="1120" viewBox="0 0 1170 1120">',
     '<rect width="1170" height="1120" fill="#f6f4ed"/>',
     '<style>text{font-family:Microsoft YaHei,Segoe UI,sans-serif;fill:#25392f}.title{font-size:24px}.head{font-size:17px;font-weight:600}.field{font-size:12px}.note{font-size:13px;fill:#667466}</style>',
     '<text x="35" y="39" class="title">应用增量关系 · 六张 app 表与业务锚点</text>',
     '<text x="35" y="65" class="note">FK 显式标注权威来源；账号不复制会员资料。完整 26 表与实际约束见 full-er.mmd / schema.json。</text>']
for name,(x,y) in positions.items():
    cols=tables[name]
    if name.startswith('dbo.'):
        cols=[c for c in cols if c['name'] in ('MemberID','DisplayName','Phone','EmployeeID','EmployeeName','Job','OrderID','MemberID','Channel','Status','CreatedAt')]
    height=64+len(cols)*27
    svg+=[f'<rect x="{x}" y="{y}" width="345" height="{height}" rx="8" fill="#fffef9" stroke="#bbc8b4"/>',
          f'<rect x="{x}" y="{y}" width="345" height="39" rx="8" fill="{"#193c32" if name.startswith("app.") else "#596f50"}"/>',
          f'<text x="{x+13}" y="{y+26}" class="head" style="fill:white">{html.escape(name)}</text>']
    for index,col in enumerate(cols):
        ref=next((r for r in refs if r['child']==name and r['column']==col['name']),None)
        label=('PK ' if col['pk'] else '')+col['name']+' : '+col['type']
        svg.append(f'<text x="{x+13}" y="{y+61+27*index}" class="field">{html.escape(label)}</text>')
        if ref:
            svg.append(f'<text x="{x+345-12}" y="{y+61+27*index}" class="field" text-anchor="end" style="fill:#a16e30">→ {html.escape(ref["parent"].split(".")[1])}</text>')
svg.append('<text x="35" y="1090" class="note">业务锚点为摘要；app 卡片含全部字段。身份映射不可换人，操作主体由 AccountID 关联取得。</text></svg>')
(out/'application-er.svg').write_text('\n'.join(svg),encoding='utf-8')
print('PASS actual model:',len(tables),'tables;',len(groups),'FK constraints;',sum(len(c) for c in tables.values()),'columns')
