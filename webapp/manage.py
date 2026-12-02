"""Offline administrative CLI. Runtime processes never initialize/seed the DB."""
import argparse
import json
import os
from pathlib import Path
import re
import secrets
import hashlib
from datetime import datetime
import pyodbc
from werkzeug.security import generate_password_hash
from tea_shop.db import base_connection, OPTIONS
from tea_shop.repositories import QUERIES, ALL
from tea_shop.db_security import procedure_sql
from tea_shop.stock_sql import RETIRED

ROOT=Path(__file__).resolve().parents[1]


def complete(cursor):
    while cursor.nextset():
        pass
    cursor.close()


def install_procedures(conn,database):
    execute_file(conn,ROOT/'sql/app/03-security.sql',database)
    generated='-- Generated from tea_shop.repositories + db_security. Do not hand edit.\n'
    for name in RETIRED:
        statement=f'DROP PROCEDURE IF EXISTS app.{name};'
        complete(conn.execute(statement))
        generated+=statement+'\nGO\n'
    for name,query in QUERIES.items():
        statement='\n'.join(line.rstrip() for line in procedure_sql(name,query).splitlines())
        conn.execute(statement)
        generated+=statement+'\nGO\n'
        for role in ALL:
            conn.execute(f'REVOKE EXECUTE ON app.{name} FROM tea_app_role_{role}')
        for role in query.roles:
            grant=f'GRANT EXECUTE ON app.{name} TO tea_app_role_{role};'
            conn.execute(grant)
            generated+=grant+'\n'
        generated+='GO\n'
    (ROOT/'sql/app/02-procedures.sql').write_text(generated,encoding='utf-8')


def snapshot(conn):
    result={}
    for row in conn.execute("SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') ORDER BY name").fetchall():
        name=row[0]
        cursor=conn.execute('SELECT * FROM dbo.['+name.replace(']',']]')+']')
        fields=[c[0] for c in cursor.description]
        rows=sorted(json.dumps(dict(zip(fields,r)),sort_keys=True,default=str,ensure_ascii=False) for r in cursor.fetchall())
        result[name]={'rows':len(rows),'sha256':hashlib.sha256('\n'.join(rows).encode()).hexdigest()}
    return result


def upgrade(database):
    if not re.fullmatch(r'TeaShopApp_[A-Za-z0-9_]{1,60}',database):
        raise ValueError('Only dedicated TeaShopApp copies may be upgraded')
    conn=pyodbc.connect(base_connection(database),autocommit=True)
    try:
        conn.execute(OPTIONS)
        before=snapshot(conn)
        stamp=datetime.now().strftime('%Y%m%d_%H%M%S')
        backup=conn.execute("SELECT CONVERT(nvarchar(4000),SERVERPROPERTY('InstanceDefaultDataPath'))").fetchval()+database+'_v2_'+stamp+'.bak'
        cursor=conn.execute('BACKUP DATABASE ['+database+'] TO DISK=? WITH COPY_ONLY,CHECKSUM',backup)
        while cursor.nextset():
            pass
        cursor=conn.execute('RESTORE VERIFYONLY FROM DISK=? WITH CHECKSUM',backup)
        while cursor.nextset():
            pass
        execute_file(conn,ROOT/'sql/app/upgrade-v2.sql',database)
        after=snapshot(conn)
        if before!=after:
            raise RuntimeError('Business data changed during application upgrade')
        out=ROOT/'result/generated/application'
        out.mkdir(parents=True,exist_ok=True)
        (out/'upgrade.json').write_text(json.dumps({'status':'PASSED','database':database,'backup':backup,'business_before':before,'business_after':after},ensure_ascii=False,indent=2),encoding='utf-8')
    finally:
        conn.close()
    print('PASS v2 upgrade: all 20 business tables unchanged; backup verified')


def provision(database,enable_contained=False):
    if not re.fullmatch(r'TeaShop(?:App|Test)_[A-Za-z0-9_]{1,60}',database):
        raise ValueError('Dedicated application/test DB required')
    master=pyodbc.connect(base_connection('master'),autocommit=True)
    try:
        windows_only=master.execute("SELECT CONVERT(int,SERVERPROPERTY('IsIntegratedSecurityOnly'))").fetchval()
        if windows_only:
            raise RuntimeError('This instance accepts Windows authentication only. Contained password connections were rejected (18456). DBA must separately authorize mixed authentication and a SQL Server restart before provisioning; no users or credentials changed by this attempt.')
        enabled=master.execute("SELECT CONVERT(int,value_in_use) FROM sys.configurations WHERE name='contained database authentication'").fetchval()
        if not enabled:
            if not enable_contained:
                raise RuntimeError('Contained database authentication is disabled. DBA can provision with --enable-contained after confirming password authentication is accepted.')
            advanced=master.execute("SELECT CONVERT(int,value_in_use) FROM sys.configurations WHERE name='show advanced options'").fetchval()
            complete(master.execute("EXEC sp_configure 'show advanced options',1; RECONFIGURE; EXEC sp_configure 'contained database authentication',1; RECONFIGURE;"))
            if not advanced:
                complete(master.execute("EXEC sp_configure 'show advanced options',0; RECONFIGURE;"))
        complete(master.execute('ALTER DATABASE ['+database+'] SET CONTAINMENT=PARTIAL'))
    finally:
        master.close()
    conn=pyodbc.connect(base_connection(database),autocommit=True)
    connections={}
    try:
        for role in ALL:
            password=secrets.token_hex(24)+'aA!1'
            complete(conn.execute(f'DROP USER tea_app_{role}'))
            complete(conn.execute(f"CREATE USER tea_app_{role} WITH PASSWORD='{password}'; ALTER ROLE tea_app_role_{role} ADD MEMBER tea_app_{role};"))
            string=base_connection(database).replace('Trusted_Connection=yes;',f'UID=tea_app_{role};PWD={password};')
            check=pyodbc.connect(string,autocommit=True,timeout=5)
            try:
                identity=check.execute("SELECT USER_NAME(),IS_MEMBER('db_owner')").fetchone()
                if identity[0]!='tea_app_'+role or identity[1]:
                    raise RuntimeError('Unexpected privilege on contained user')
            finally:
                check.close()
            connections[role]=string
    finally:
        conn.close()
    return connections


def execute_file(conn,path,database):
    content=path.read_text(encoding='utf-8-sig').replace('TeaShopCourse',database)
    for batch in re.split(r'^\s*GO\s*$',content,flags=re.M|re.I):
        if batch.strip():
            cursor=conn.execute(batch)
            while cursor.nextset():
                pass


def install_stage3(conn, database):
    execute_file(conn, ROOT / 'sql/app/03-security.sql', database)
    folder = ROOT / 'sql/stage3'
    for name in ('schema.sql', 'function.sql', 'procedure.sql', 'order_transaction.sql',
                 'restock_transaction.sql', 'trigger.sql', 'catalog_seed.sql'):
        execute_file(conn, folder / name, database)
        print('PASS stage3', name)
    install_procedures(conn, database)
    conn.execute("INSERT app.Stage3Version(VersionCode) VALUES('v2.0')")


def upgrade_stage3(database):
    if not re.fullmatch(r'TeaShopApp_[A-Za-z0-9_]{1,60}', database):
        raise ValueError('Only a dedicated TeaShopApp database can be upgraded')
    conn = pyodbc.connect(base_connection(database), autocommit=True, timeout=5)
    try:
        conn.execute(OPTIONS)
        if conn.execute("SELECT OBJECT_ID('app.Stage3Version','U')").fetchval() is not None:
            raise ValueError('v2.0 is already installed')
        folder = conn.execute("SELECT CONVERT(nvarchar(4000),SERVERPROPERTY('InstanceDefaultBackupPath'))").fetchval()
        if not folder:
            folder = conn.execute("SELECT CONVERT(nvarchar(4000),SERVERPROPERTY('InstanceDefaultDataPath'))").fetchval()
        stamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        backup = folder.rstrip('\\/') + '\\' + database + '_before_stage3_' + stamp + '.bak'
        complete(conn.execute(f'BACKUP DATABASE [{database}] TO DISK=? WITH COPY_ONLY,CHECKSUM',backup))
        complete(conn.execute('RESTORE VERIFYONLY FROM DISK=? WITH CHECKSUM',backup))
        print('PASS stage3 backup verified:',backup)
        conn.autocommit = False
        install_stage3(conn, database)
        conn.commit()
        print('PASS v2.0 upgrade:',database)
    except BaseException:
        if not conn.autocommit:
            conn.rollback()
        raise
    finally:
        conn.close()


def init(database):
    if not re.fullmatch(r'TeaShop(?:App|Test)_[A-Za-z0-9_]{1,60}',database):
        raise ValueError('Refusing DB name: use TeaShopApp_* or TeaShopTest_*')
    master=pyodbc.connect(base_connection('master'),autocommit=True,timeout=5)
    try:
        if master.execute('SELECT DB_ID(?)',database).fetchval() is not None:
            raise ValueError('Database already exists; no overwrite is allowed')
        master.execute('CREATE DATABASE ['+database+']')
    finally:
        master.close()
    conn=pyodbc.connect(base_connection(database),autocommit=True,timeout=5)
    try:
        conn.execute(OPTIONS)
        for filename in ('01-schema.sql','constraint.sql','02-seed.sql','view.sql','role.sql','week6-baseline.sql','migration.sql','regression.sql'):
            execute_file(conn,ROOT/'sql'/filename,database)
            print('PASS',filename)
        execute_file(conn,ROOT/'sql/app/01-schema.sql',database)
        for table in ('Product','Ingredient','Member','SalesOrder','StockReservation','StockMovement','Payment','PointLedger'):
            col={'StockReservation':'ReservationID','StockMovement':'MovementID','SalesOrder':'OrderID','PointLedger':'PointID'}.get(table,table+'ID')
            start=conn.execute(f'SELECT COALESCE(MAX({col}),0)+1 FROM dbo.{table}').fetchval()
            conn.execute(f'CREATE SEQUENCE app.Seq{table} AS int START WITH {start} INCREMENT BY 1')
        for role in ALL:
            conn.execute(f'CREATE ROLE tea_app_role_{role}; CREATE USER tea_app_{role} WITHOUT LOGIN; ALTER ROLE tea_app_role_{role} ADD MEMBER tea_app_{role};')
        conn.autocommit = False
        install_stage3(conn,database)
        conn.commit()
        print('PASS application schema/procedures/role grants',database)
    finally:
        conn.close()


def seed(database,password):
    if not re.fullmatch(r'TeaShop(?:App|Test)_[A-Za-z0-9_]{1,60}',database):
        raise ValueError('Use a dedicated application/test database')
    conn=pyodbc.connect(base_connection(database),autocommit=False)
    try:
        accounts=[('member1','CUSTOMER',1,None,'TEST-PHONE-001','测试会员甲',()),
                  ('member2','CUSTOMER',2,None,'TEST-PHONE-002','测试会员乙',()),
                  ('cashier','EMPLOYEE',None,2,None,None,('CASHIER',)),
                  ('maker','EMPLOYEE',None,3,None,None,('MAKE',)),
                  ('manager','EMPLOYEE',None,1,None,None,('MANAGE','CASHIER','MAKE'))]
        for login,kind,member,employee,phone,name,permissions in accounts:
            aid=conn.execute('INSERT app.AppAccount(LoginName,PasswordHash,AccountType,MemberID,EmployeeID) OUTPUT inserted.AccountID VALUES(?,?,?,?,?)',
                             login,generate_password_hash(password),kind,member,employee).fetchval()
            for p in permissions:
                conn.execute('INSERT app.AccountPermission VALUES(?,?)',aid,p)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()
    print('PASS demo accounts: member1, member2, cashier, maker, manager (password supplied via environment)')


def main():
    from tea_shop import load_env
    load_env()
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['init','seed','upgrade','stage3','provision','refresh'])
    parser.add_argument('--database',required=True)
    parser.add_argument('--enable-contained',action='store_true')
    args=parser.parse_args()
    if args.command=='init':
        init(args.database)
    elif args.command=='upgrade':
        upgrade(args.database)
        upgrade_stage3(args.database)
    elif args.command=='stage3':
        upgrade_stage3(args.database)
    elif args.command=='refresh':
        if not re.fullmatch(r'TeaShop(?:App|Test)_[A-Za-z0-9_]{1,60}',args.database):
            raise ValueError('Dedicated app/test database required')
        conn=pyodbc.connect(base_connection(args.database),autocommit=False)
        try:
            if conn.execute("SELECT OBJECT_ID('app.Stage3Version','U')").fetchval() is None:
                raise ValueError('Install stage3 before refreshing the v2.0 web procedures')
            install_procedures(conn,args.database)
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:conn.close()
        print('PASS refreshed generated procedure guards')
    elif args.command=='provision':
        connections=provision(args.database,args.enable_contained)
        path=Path(__file__).with_name('.env')
        old=path.read_text(encoding='utf-8').splitlines() if path.exists() else []
        lines=[line for line in old if not line.startswith(('TEA_CONNECTION_','TEA_DEV_IMPERSONATE=','TEA_DATABASE='))]
        lines+=['TEA_DATABASE='+args.database,'TEA_DEV_IMPERSONATE=0']
        if not any(line.startswith('TEA_SECRET_KEY=') and len(line.split('=',1)[1])>=32 for line in lines):
            lines=[line for line in lines if not line.startswith('TEA_SECRET_KEY=')]+['TEA_SECRET_KEY='+secrets.token_hex(32)]
        lines+=['TEA_CONNECTION_'+role.upper()+'='+value for role,value in connections.items()]
        path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
        print('PASS five contained, non-owner users; private .env updated; credentials not printed')
    else:
        password=os.environ.get('TEA_DEMO_PASSWORD')
        if not password or len(password)<10:
            raise ValueError('Set TEA_DEMO_PASSWORD (10+ characters); do not pass credentials in CLI arguments')
        seed(args.database,password)


if __name__=='__main__':
    main()
