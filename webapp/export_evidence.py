"""Validate saved acceptance outputs and fingerprint the delivered source files."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import hashlib
import json
import xml.etree.ElementTree as ET

root=Path(__file__).resolve().parents[1]
out=root/'result/generated/application'
suite=ET.parse(out/'pytest.xml').getroot().find('testsuite')
assert suite is not None and suite.get('errors')=='0' and suite.get('failures')=='0'
browser=json.loads((out/'browser/results.json').read_text(encoding='utf-8'))
assert browser['status']=='PASSED' and not browser['javascript_errors']
assert 'PASSED' in (out/'app-reconciliation.txt').read_text(encoding='utf-8-sig')
paths=[]
for directory in ('webapp','sql/app','docs/stage2/application','docs/stage2/design','docs/stage2/diagrams'):
    for path in (root/directory).rglob('*'):
        if path.is_file() and path.suffix in ('.py','.html','.css','.js','.sql','.md','.txt','.svg','.mmd','.json') and not any(
            part.startswith('.') or part in ('logs','__pycache__') for part in path.relative_to(root/directory).parts):
            paths.append(path)
config=(root/'webapp/.env').read_text(encoding='utf-8')
independent='TEA_DEV_IMPERSONATE=0' in config and all('TEA_CONNECTION_'+r+'=' in config for r in ('AUTH','MEMBER','CASHIER','MAKER','MANAGER'))
manifest={'status':'AUTOMATED_CHECKS_PASSED','captured_at':datetime.now(timezone(timedelta(hours=8))).isoformat(),
          'application_database':'TeaShopApp_20261014_MVP2','pytest_tests':int(suite.get('tests')),
          'db_connection_mode':'independent-contained-users' if independent else 'restricted-impersonation-pending-instance-authorization',
          'team_division':'suggested-responsibilities-delivered',
          'pending':[] if independent else ['independent_password_connections_require_mixed_mode_and_restart'],
          'browser_steps':browser['steps'],
          'source_sha256':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)},
          'evidence_sha256':{str(p.relative_to(out)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
                             [out/'pytest.xml',out/'test-manifest.json',out/'browser/results.json',out/'app-reconciliation.txt',out/'upgrade.json',out/'reproduction.json',out/'responses.json',out/'response-logs.txt']+
                             [p for p in (out/'connection-status.json',out/'independent-connections.json') if p.exists()]}}
(out/'delivery-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print('PASSED:',manifest['pytest_tests'],'SQL Server tests; browser flows; reconciliation;',len(paths),'source files fingerprinted')
