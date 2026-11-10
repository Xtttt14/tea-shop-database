"""Local server entry. Install requirements first; never enables Flask debugger."""
from pathlib import Path
import sys

local_packages=Path(__file__).resolve().parent/'.runtime/python'
if local_packages.exists():
    sys.path.insert(0,str(local_packages))

from waitress import serve
from tea_shop import create_app

if __name__=='__main__':
    serve(create_app(),host='127.0.0.1',port=5000,threads=6)
