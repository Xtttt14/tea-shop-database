"""Read-only catalog/evidence audit plus explicitly rolled-back role probes.

Run from webapp with its configured Python. Never persists business changes.
"""
import hashlib
import json
import os
import re
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'webapp'))
import pyodbc
from tea_shop import load_env
from tea_shop.db import base_connection, OPTIONS
from tea_shop.repositories import QUERIES
from tea_shop.db_security import procedure_sql
from manage import snapshot

load_env()
root = Path(__file__).resolve().parents[3]
out = Path(__file__).resolve().parent
conn = pyodbc.connect(base_connection('TeaShopApp_20261014_MVP2'), autocommit=True)

def rows(sql, *params):
    cursor = conn.execute(sql, *params)
    return [dict(zip([c[0] for c in cursor.description], row)) for row in cursor.fetchall()]

result = {'captured_at': datetime.now(timezone.utc).isoformat(), 'database': 'TeaShopApp_20261014_MVP2'}
result['tables'] = rows("SELECT SCHEMA_NAME(t.schema_id) AS [schema],t.name,COUNT(c.column_id) AS columns FROM sys.tables t JOIN sys.columns c ON c.object_id=t.object_id WHERE SCHEMA_NAME(t.schema_id) IN('dbo','app') GROUP BY t.schema_id,t.name ORDER BY [schema],t.name")
result['foreign_keys'] = rows("SELECT SCHEMA_NAME(schema_id) AS [schema],COUNT(*) AS total FROM sys.foreign_keys WHERE SCHEMA_NAME(schema_id) IN('dbo','app') GROUP BY schema_id")
result['disabled_or_untrusted_constraints'] = rows("SELECT name,'FK' AS kind FROM sys.foreign_keys WHERE is_disabled=1 OR is_not_trusted=1 UNION ALL SELECT name,'CHECK' FROM sys.check_constraints WHERE is_disabled=1 OR is_not_trusted=1")
result['removed_fields_still_present'] = rows("SELECT OBJECT_NAME(object_id) AS [table],name FROM sys.columns WHERE (object_id=OBJECT_ID('app.AppAccount') AND name IN('Phone','DisplayName')) OR (object_id=OBJECT_ID('app.OrderContext') AND name IN('PointsDecisionSource','CreatedAt')) OR (object_id=OBJECT_ID('app.OperationEvent') AND name='EmployeeID')")
result['procedures'] = {'registry_count': len(QUERIES), 'actual_count': conn.execute("SELECT COUNT(*) FROM sys.procedures WHERE schema_id=SCHEMA_ID('app')").fetchval(), 'definition_mismatches': []}
def canonical_definition(value):
    return re.sub(r'^CREATE\s+(?:OR\s+ALTER\s+)?PROCEDURE', 'CREATE PROCEDURE', value or '', count=1, flags=re.I)
for name, query in QUERIES.items():
    actual = conn.execute('SELECT OBJECT_DEFINITION(OBJECT_ID(?))', 'app.' + name).fetchval()
    if canonical_definition(actual) != canonical_definition(procedure_sql(name, query)):
        result['procedures']['definition_mismatches'].append(name)

result['indexes'] = rows("SELECT SCHEMA_NAME(t.schema_id) AS [schema],t.name AS [table],i.name,i.is_unique,i.is_primary_key,i.type_desc,i.filter_definition,ic.key_ordinal,ic.is_descending_key,ic.is_included_column,c.name AS [column] FROM sys.tables t JOIN sys.indexes i ON i.object_id=t.object_id JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id WHERE SCHEMA_NAME(t.schema_id) IN('dbo','app') AND i.index_id>0 ORDER BY t.object_id,i.index_id,ic.index_column_id")
groups = {}
for row in result['indexes']:
    key = (row['schema'], row['table'], row['name'])
    groups.setdefault(key, []).append(row)
signatures = {}
for key, index in groups.items():
    first = index[0]
    signature = (key[:2], first['type_desc'], bool(first['is_unique']), first['filter_definition'],
                 tuple((r['column'], r['key_ordinal'], bool(r['is_descending_key']), bool(r['is_included_column'])) for r in index))
    signatures.setdefault(signature, []).append(key)
result['exact_duplicate_indexes'] = [v for v in signatures.values() if len(v)>1]
result['aggregate_mismatches'] = rows("SELECT 'stock_on_hand' AS check_name,COUNT(*) AS mismatches FROM dbo.Stock s WHERE s.OnHand<>COALESCE((SELECT SUM(Delta) FROM dbo.StockMovement m WHERE m.IngredientID=s.IngredientID),0) UNION ALL SELECT 'stock_reserved',COUNT(*) FROM dbo.Stock s WHERE s.Reserved<>COALESCE((SELECT SUM(ReservedQuantity) FROM dbo.StockReservation r WHERE r.IngredientID=s.IngredientID AND r.Status='RESERVED'),0) UNION ALL SELECT 'member_points',COUNT(*) FROM dbo.Member m WHERE m.Points<>COALESCE((SELECT SUM(Delta) FROM dbo.PointLedger p WHERE p.MemberID=m.MemberID),0) UNION ALL SELECT 'order_goods',COUNT(*) FROM dbo.SalesOrder o WHERE o.GoodsAmount<>COALESCE((SELECT SUM(LineAmount) FROM dbo.OrderItem i WHERE i.OrderID=o.OrderID),0) UNION ALL SELECT 'coupon_usage_source',COUNT(*) FROM dbo.OrderPromotionUsage u JOIN dbo.SalesOrder o ON o.OrderID=u.OrderID WHERE ISNULL(u.MemberCouponID,-1)<>ISNULL(o.MemberCouponID,-1) OR u.DiscountAmount<>o.DiscountAmount")
result['schema_vs_reference'] = {}
for query_name, query in {
    'columns': "SELECT t.name,c.column_id,c.name,TYPE_NAME(c.user_type_id) AS type,c.max_length,c.precision,c.scale,c.is_nullable,c.is_identity,c.is_computed FROM sys.tables t JOIN sys.columns c ON c.object_id=t.object_id WHERE SCHEMA_NAME(t.schema_id)='dbo' ORDER BY t.name,c.column_id",
    'foreign_keys': "SELECT OBJECT_NAME(f.parent_object_id),pc.name,OBJECT_NAME(f.referenced_object_id),rc.name FROM sys.foreign_key_columns f JOIN sys.columns pc ON pc.object_id=f.parent_object_id AND pc.column_id=f.parent_column_id JOIN sys.columns rc ON rc.object_id=f.referenced_object_id AND rc.column_id=f.referenced_column_id WHERE OBJECT_SCHEMA_NAME(f.parent_object_id)='dbo' ORDER BY 1,2,3,4"
}.items():
    current = [tuple(r) for r in conn.execute(query).fetchall()]
    reference = pyodbc.connect(base_connection('TeaShopWeek6_20261014_Aligned_v10'), autocommit=True)
    try:
        original = [tuple(r) for r in reference.execute(query).fetchall()]
    finally:
        reference.close()
    result['schema_vs_reference'][query_name] = {'matches': current==original, 'count': len(current)}

manifest = json.loads((root/'result/week7-9/v2/delivery-manifest.json').read_text(encoding='utf-8'))
result['delivery_manifest'] = {'connection_mode': manifest['db_connection_mode'], 'pending': manifest['pending'], 'mismatched_files': []}
for section, prefix in [('source_sha256', root), ('evidence_sha256', root/'result/week7-9/v2')]:
    for name, digest in manifest[section].items():
        path = prefix/name
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            result['delivery_manifest']['mismatched_files'].append(name)

result['independent_connections'] = []
for role in ('auth','member','cashier','maker','manager'):
    check = pyodbc.connect(os.environ['TEA_CONNECTION_'+role.upper()], autocommit=True, timeout=5)
    try:
        identity = check.execute("SELECT USER_NAME(),IS_MEMBER('db_owner')").fetchone()
        try:
            check.execute('SELECT TOP(1) * FROM dbo.Member').fetchall()
            denied = False
        except pyodbc.Error as exc:
            denied = '229' in str(exc)
        result['independent_connections'].append({'role':role,'user':identity[0],'db_owner':bool(identity[1]),'direct_member_select_denied':denied})
    finally:
        check.close()

# Each probe runs on a separate connection with rollback and before/after full-row hashes.
before = snapshot(conn)
result['rollback_probes'] = []
oid = conn.execute("SELECT TOP 1 o.OrderID FROM dbo.SalesOrder o JOIN app.OrderContext x ON x.OrderID=o.OrderID WHERE o.MemberID=1 AND o.Status='COMPLETED' AND o.Channel='ONLINE' ORDER BY o.OrderID DESC").fetchval()
for title, role, account, statement, params in [
    ('member_can_reserve_on_completed_order', 'member', 1, 'EXEC app.reserve ?,?,?', (1, 1, oid)),
    ('maker_can_insert_non_sale_stock_movement', 'maker', 4, "EXEC app.movement 1,'ADJUST',1,NULL,3,N'audit rollback probe'", ()),
]:
    probe = pyodbc.connect(base_connection('TeaShopApp_20261014_MVP2'), autocommit=False)
    token = secrets.token_hex(32)
    try:
        probe.execute(OPTIONS)
        probe.execute('EXEC app.issue_ticket ?,?', account, token)
        probe.execute("EXEC sys.sp_set_session_context @key=N'tea_ticket',@value=?", token)
        probe.execute("EXECUTE AS USER='tea_app_"+role+"'")
        try:
            cursor = probe.execute(statement, *params)
            affected = cursor.fetchone()[0] if cursor.description else None
            result['rollback_probes'].append({'name':title,'accepted':True,'affected':affected,'expected':'DENIED','rolled_back':True})
        except pyodbc.Error as exc:
            result['rollback_probes'].append({'name':title,'accepted':False,'sqlstate':exc.args[0],'expected':'DENIED','rolled_back':True})
        finally:
            probe.execute('REVERT')
    finally:
        probe.rollback()
        probe.close()
result['business_rows_unchanged_after_probes'] = before == snapshot(conn)
result['sequence_caveat'] = 'Rollback restores business rows, not sequence allocation. The movement probe may consume a StockMovement sequence value and leave a normal ID gap; this is not a claim of zero database-state changes.'
conn.close()
(out/'database-review.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
print('Captured catalog, redundancy, source/evidence checks and rolled-back role probes')
print(json.dumps({k:result[k] for k in ('aggregate_mismatches','rollback_probes','business_rows_unchanged_after_probes','schema_vs_reference','delivery_manifest')},ensure_ascii=False))
