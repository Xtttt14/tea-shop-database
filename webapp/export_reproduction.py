from pathlib import Path
import sys
import json
import xml.etree.ElementTree as ET
from importlib.metadata import distributions
from datetime import datetime,timezone,timedelta

out=Path(__file__).resolve().parents[1]/'result/generated/application'
test=json.loads((out/'test-manifest.json').read_text(encoding='utf-8'))
suite=ET.parse(out/'pytest.xml').getroot().find('testsuite')
assert sys.prefix!=sys.base_prefix,'Run this from the clean reproduction virtual environment'
venv_config=(Path(sys.prefix)/'pyvenv.cfg').read_text(encoding='utf-8').lower()
assert 'include-system-site-packages = false' in venv_config
assert suite.get('failures')=='0' and suite.get('errors')=='0'
result={'status':'PASSED','captured_at':datetime.now(timezone(timedelta(hours=8))).isoformat(),
        'python':sys.version,'executable':sys.executable,'virtual_prefix':sys.prefix,'base_prefix':sys.base_prefix,
        'system_site_packages':False,'install_method':'venv --without-pip; existing pip --python <venv> install requirements-lock.txt',
        'database':test['database'],'tests':int(suite.get('tests')),
        'packages':{d.metadata['Name']:d.version for d in distributions()},
        'boundary':'Independent Python environment and new SQL Server test DB on this computer; no claim that another teammate or another machine reproduced it.'}
(out/'reproduction.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print('PASS clean virtual environment:',suite.get('tests'),'tests;',test['database'])
