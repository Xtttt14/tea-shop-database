import json
import logging
import os
import secrets
import traceback
from datetime import timedelta
from pathlib import Path
from flask import Flask, request, g, session
from werkzeug.exceptions import HTTPException
import pyodbc
from .errors import Problem
from .services import json_value
from .gateway import FakePaymentGateway
from .database_errors import classify


def load_env():
    path=Path(__file__).resolve().parents[1]/'.env'
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            if '=' in line and not line.strip().startswith('#'):
                k,v=line.split('=',1)
                os.environ.setdefault(k.strip(),v.strip())


def create_app(test_config=None):
    load_env()
    app=Flask(__name__)
    app.config.update(SECRET_KEY=os.environ.get('TEA_SECRET_KEY'),DEV_IMPERSONATE=os.environ.get('TEA_DEV_IMPERSONATE')=='1',
        CONNECTIONS={r:os.environ['TEA_CONNECTION_'+r.upper()] for r in ('auth','member','cashier','maker','manager') if os.environ.get('TEA_CONNECTION_'+r.upper())},
        SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=os.environ.get('TEA_COOKIE_SECURE')=='1',
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),MAX_CONTENT_LENGTH=64*1024,PAYMENT_GATEWAY=FakePaymentGateway())
    if test_config:
        app.config.update(test_config)
    if not app.config['SECRET_KEY'] or len(app.config['SECRET_KEY'])<32:
        raise RuntimeError('Configure a persistent TEA_SECRET_KEY of at least 32 characters')
    log_path=Path(os.environ.get('TEA_LOG_PATH', str(Path(__file__).resolve().parents[1]/'logs'/'app.log')))
    log_path.parent.mkdir(parents=True,exist_ok=True)
    handler=logging.FileHandler(log_path,encoding='utf-8')
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
    app.logger.addHandler(handler)
    app.logger.setLevel(logging.INFO)
    from .routes import bp
    app.register_blueprint(bp)

    @app.before_request
    def prepare():
        g.request_id=secrets.token_hex(12)
        g.business_role='UNRESOLVED' if session.get('account_id') else 'PUBLIC'
        if request.path.startswith('/api/') and request.method not in ('GET','HEAD','OPTIONS'):
            supplied=request.headers.get('X-CSRF-Token','')
            if not session.get('csrf') or not secrets.compare_digest(supplied,session['csrf']):
                raise Problem('CSRF_FAILED','页面已过期，请刷新后重试',403)
        if request.path.startswith('/api/') and session.get('account_id'):
            from .security import actor
            actor(optional=True)

    @app.after_request
    def response(response):
        response.headers['X-Request-ID']=getattr(g,'request_id','')
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
        response.headers['Cache-Control']='no-store'
        if request.path.startswith('/api/') and response.is_json:
            data=response.get_json()
            if not (isinstance(data,dict) and 'code' in data):
                response.set_data(json.dumps({'code':'OK','message':'操作成功','data':data,'request_id':g.request_id},ensure_ascii=False,default=json_value))
            app.logger.info('request=%s account=%s business_role=%s db_role=%s operation=%s method=%s status=%s code=%s',g.request_id,getattr(g,'actor_account_id',session.get('account_id')),getattr(g,'business_role','PUBLIC'),getattr(g,'db_role','public'),request.url_rule.rule if request.url_rule else 'unknown',request.method,response.status_code,response.get_json().get('code'))
        return response

    def error_payload(code,message,status):
        return {'code':code,'message':message,'data':None,'request_id':getattr(g,'request_id','')},status

    @app.errorhandler(Problem)
    def problem(exc):
        return error_payload(exc.code,exc.message,exc.status)

    @app.errorhandler(pyodbc.Error)
    def database_error(exc):
        code,message,status,cause,state,native=classify(exc)
        frames=[f'{Path(f.filename).name}:{f.lineno}:{f.name}' for f in traceback.extract_tb(exc.__traceback__)[-4:]]
        app.logger.error('request=%s account=%s business_role=%s db_role=%s sql_operation=%s database_sqlstate=%s native=%s cause=%s frames=%s',getattr(g,'request_id',''),session.get('account_id'),getattr(g,'business_role','PUBLIC'),getattr(g,'db_role','unknown'),getattr(g,'sql_operation','connect'),state,native,cause,frames)
        return error_payload(code,message,status)

    @app.errorhandler(HTTPException)
    def http_error(exc):
        return error_payload('HTTP_ERROR','请求无效或页面不存在',exc.code)

    @app.errorhandler(Exception)
    def unexpected(exc):
        frames=[f'{Path(f.filename).name}:{f.lineno}:{f.name}' for f in traceback.extract_tb(exc.__traceback__)[-4:]]
        app.logger.error('request=%s internal_error=%s frames=%s',getattr(g,'request_id',''),type(exc).__name__,frames)
        return error_payload('INTERNAL_ERROR','系统暂时无法完成操作',500)

    # Flask's JSON provider also serializes Decimal to strings by default; dates use ISO.
    app.json.default=json_value
    return app
