"""Verify runtime credentials independently, without recording credentials."""
import json
from datetime import datetime, timezone
from pathlib import Path
import pyodbc
from tea_shop import create_app
from tea_shop.db import base_connection

app = create_app()
assert app.config['DEV_IMPERSONATE'] is False
checks = []
for role, string in sorted(app.config['CONNECTIONS'].items()):
    conn = pyodbc.connect(string, autocommit=True, timeout=5)
    try:
        identity = conn.execute("SELECT DB_NAME(), USER_NAME(), IS_MEMBER('db_owner'), IS_SRVROLEMEMBER('sysadmin')").fetchone()
        assert identity[1] == 'tea_app_' + role and identity[2] == 0 and identity[3] in (0, None)
        try:
            conn.execute('SELECT TOP(1) * FROM dbo.Member').fetchall()
        except pyodbc.Error as exc:
            assert '229' in str(exc), 'Unexpected reason for direct-table rejection'
        else:
            raise AssertionError('Runtime identity has direct member-table access')
        checks.append({'role': role, 'database': identity[0], 'user': identity[1],
                       'db_owner': False, 'sysadmin': False, 'direct_member_select': 'DENIED'})
    finally:
        conn.close()
assert len(checks) == 5
admin = pyodbc.connect(base_connection('master'), autocommit=True)
try:
    mode = admin.execute("SELECT CONVERT(int,SERVERPROPERTY('IsIntegratedSecurityOnly'))").fetchval()
    contained = admin.execute("SELECT CONVERT(int,value_in_use) FROM sys.configurations WHERE name='contained database authentication'").fetchval()
finally:
    admin.close()
result = {'status': 'PASSED', 'captured_at': datetime.now(timezone.utc).isoformat(),
          'impersonation': False, 'windows_authentication_only': bool(mode),
          'contained_authentication_enabled': bool(contained), 'connections': checks}
out = Path(__file__).resolve().parents[1] / 'result/generated/application/independent-connections.json'
out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print('PASS five independent runtime identities; non-owner; direct table access denied')
