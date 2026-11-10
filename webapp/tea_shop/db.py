import os
from contextlib import contextmanager
import pyodbc
from flask import current_app, g
from .repositories import Repository


ROLES = {'auth', 'member', 'cashier', 'maker', 'manager'}
# Request identity is read-only on its physical connection. Do not pool that context.
pyodbc.pooling=False
OPTIONS = '''SET QUOTED_IDENTIFIER ON; SET ANSI_NULLS ON; SET ANSI_PADDING ON;
 SET ANSI_WARNINGS ON; SET CONCAT_NULL_YIELDS_NULL ON; SET ARITHABORT ON;
 SET NUMERIC_ROUNDABORT OFF; SET XACT_ABORT ON; SET NOCOUNT ON;'''


def base_connection(database=None):
    driver = os.environ.get('TEA_DRIVER', 'ODBC Driver 18 for SQL Server')
    server = os.environ.get('TEA_SERVER', '.\\SQLEXPRESS')
    database = database or os.environ.get('TEA_DATABASE', '')
    if not database:
        raise RuntimeError('TEA_DATABASE is required')
    return f'DRIVER={{{driver}}};SERVER={server};DATABASE={database};Trusted_Connection=yes;Encrypt=yes;TrustServerCertificate={os.environ.get("TEA_TRUST_CERTIFICATE", "no")}'


@contextmanager
def unit_of_work(role):
    if role not in ROLES:
        raise ValueError('Unknown connection role')
    g.db_role=role
    connections = current_app.config.get('CONNECTIONS', {})
    impersonate = current_app.config['DEV_IMPERSONATE']
    connection_string = connections.get(role)
    if not connection_string and not impersonate:
        raise RuntimeError('Least privileged connection must be configured for ' + role)
    conn = pyodbc.connect(connection_string or base_connection(), autocommit=False, timeout=5)
    conn.timeout = 10
    try:
        conn.execute(OPTIONS)
        if impersonate:
            conn.execute("EXECUTE AS USER='tea_app_" + role + "'")
        identity = conn.execute('SELECT USER_NAME()').fetchval()
        if identity != 'tea_app_' + role:
            raise RuntimeError('Unexpected database execution identity')
        if role!='auth':
            conn.execute("EXEC sys.sp_set_session_context @key=N'tea_ticket',@value=?,@read_only=1",getattr(g,'access_ticket',''))
        yield Repository(conn)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        try:
            if impersonate:
                conn.execute('REVERT')
                conn.commit()
        finally:
            conn.close()
