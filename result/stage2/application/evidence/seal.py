"""Seal final sources and evidence after tests, deployment, browser and verification."""
from pathlib import Path
from datetime import datetime,timezone
import json
import hashlib
import xml.etree.ElementTree as ET

root=Path(__file__).resolve().parents[3]
out=Path(__file__).resolve().parent
suite=ET.parse(out/'pytest.xml').getroot().find('testsuite')
assert int(suite.get('tests'))==75 and all(suite.get(k)=='0' for k in ('failures','errors','skipped'))
test=json.loads((out/'test-manifest.json').read_text(encoding='utf-8'))
assert test['connection_mode']=='independent-contained-users'
for name,digest in test['source_sha256'].items():
    assert hashlib.sha256((root/'webapp'/name).read_bytes()).hexdigest()==digest, name
browser=json.loads((out/'browser/results.json').read_text(encoding='utf-8'))
assert browser['status']=='PASSED' and not browser['javascript_errors']
deployment=json.loads((out/'deployment.json').read_text(encoding='utf-8'))
assert deployment['business_rows_unchanged'] and deployment['business_before']==deployment['business_after']
checks=json.loads((out/'final-check.json').read_text(encoding='utf-8'))
assert checks['status']=='PASSED' and checks['completed_order_reservation_rejected'] and checks['maker_adjustment_rejected']
paths=[]
paths.extend([root/'README.md',root/'result/week7-9/README.md'])
for directory in ('webapp','sql/app','docs/week7-9'):
    for path in (root/directory).rglob('*'):
        if path.is_file() and path.suffix in ('.py','.sql','.md','.html','.css','.js','.json','.svg','.mmd','.txt') and not any(p.startswith('.') or p in ('logs','__pycache__') for p in path.relative_to(root/directory).parts):
            paths.append(path)
evidence=[p for p in out.rglob('*') if p.is_file() and p.name!='delivery-manifest.json' and '__pycache__' not in p.parts]
record={'status':'PASSED','captured_at':datetime.now(timezone.utc).isoformat(),'tests':75,
        'connection_mode':'independent-contained-users','resolved':['F01_member_reservation_actions','F02_maker_inventory_movement','F03_standard_independent_testing'],
        'pending_for_requested_fixes':[],
        'source_sha256':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)},
        'evidence_sha256':{str(p.relative_to(out)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(evidence)}}
(out/'delivery-manifest.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
print('PASS sealed 75 independent-connection tests, browser flows, deployment, live denials and unchanged business rows')
