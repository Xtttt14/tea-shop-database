"""Run weeks 10–13 against a disposable SQL Server database and save observed evidence."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
from pathlib import Path
import re
import sys
import time
from uuid import uuid4

import pyodbc

ROOT = Path(__file__).resolve().parents[2]
SQL = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'webapp'))
from manage import init, seed
from tea_shop import load_env
from tea_shop.db import OPTIONS, base_connection

EVIDENCE = {}


def execute(connection, sql, *parameters):
    cursor = connection.cursor()
    try:
        cursor.execute(sql, *parameters)
        sets = []
        while True:
            if cursor.description:
                columns = [column[0] for column in cursor.description]
                sets.append([dict(zip(columns, row)) for row in cursor.fetchall()])
            if not cursor.nextset():
                return sets
    finally:
        cursor.close()


def scalar(connection, sql, *parameters):
    return next(iter(execute(connection, sql, *parameters)[0][0].values()))


def batches(connection, path):
    result = []
    for batch in re.split(r'^\s*GO\s*$', path.read_text(encoding='utf-8-sig'), flags=re.M | re.I):
        if batch.strip():
            result.extend(execute(connection, batch))
    return result


def check(title, expected, actual):
    EVIDENCE[title] = {'expected': expected, 'actual': actual}
    if expected != actual:
        raise AssertionError(f'{title}: expected {expected!r}, received {actual!r}')
    print('PASS', title, flush=True)


def failed(connection, native, sql, *parameters):
    try:
        connection.timeout = 15
        execute(connection, sql, *parameters)
    except pyodbc.Error as error:
        assert re.search(rf'\({native}\)', str(error.args)), error.args
        return {'native': native, 'message': str(error.args[1])}
    raise AssertionError(f'Expected SQL Server error {native}')


def connect(database):
    conn = pyodbc.connect(base_connection(database), autocommit=True, timeout=6)
    execute(conn, OPTIONS)
    execute(conn, 'SET LOCK_TIMEOUT 12000')
    conn.timeout = 15
    return conn


class Lab:
    def __init__(self, database, connection):
        self.database = database
        self.conn = connection
        setup = batches(connection, SQL/'concurrency/setup.sql')[0][0]
        self.p, self.q = setup['P'], setup['Q']
        self.product_p, self.product_q, self.employee = setup['ProductP'], setup['ProductQ'], setup['EmployeeID']
        EVIDENCE['fixture IDs'] = setup

    def stock(self):
        return [int(row['OnHand']) for row in execute(self.conn, '''
            SELECT OnHand FROM dbo.Stock WHERE IngredientID IN(?,?) ORDER BY IngredientID''', self.p, self.q)[0]]

    def reset(self):
        for iid, target in ((self.p, 10), (self.q, 8)):
            execute(self.conn, '''
                DECLARE @iid int=?,@target int=?,@employee int=?;
                DECLARE @delta decimal(12,3)=@target-(SELECT OnHand FROM dbo.Stock WHERE IngredientID=@iid);
                IF @delta<>0 BEGIN TRAN;
                IF @delta<>0 BEGIN
                  EXEC app.ApplyStockDelta @iid,@delta,N'Lab reset',@employee;
                  COMMIT;
                END;
                ''', iid, target, self.employee)
        assert self.stock() == [10, 8]

    def order(self, qty=2, q_qty=0, member=None, detail=True):
        rows = [(self.product_p, qty), (self.product_q, q_qty)]
        amount = sum(n*price for (_, n),price in zip(rows,(12,15)))
        order_id = scalar(self.conn, 'SELECT NEXT VALUE FOR app.SeqSalesOrder')
        execute(self.conn, '''
            INSERT dbo.SalesOrder(OrderID,OrderNo,MemberID,EmployeeID,Channel,Fulfillment,Status,GoodsAmount)
            VALUES(?,?,?,?,'COUNTER','PICKUP','READY',?)''', order_id, f'LAB-{order_id}', member, self.employee, amount)
        execute(self.conn, '''
            INSERT app.OrderContext(OrderID,CreatedByAccountID,PointsOptIn,PointsAwardSnapshot)
            SELECT ?,AccountID,?,? FROM app.AppAccount WHERE LoginName='manager'
            ''', order_id, member is not None, amount if member else 0)
        if detail:
            for line, (pid, units) in enumerate(rows, 1):
                if units:
                    execute(self.conn, '''
                     INSERT dbo.OrderItem(OrderID,LineNumber,ProductID,ProductName,CupSize,Quantity,UnitPrice,Sugar,Temperature)
                     SELECT ?,?,ProductID,ProductName,CupSize,?,Price,N'半糖',N'少冰' FROM dbo.Product WHERE ProductID=?
                     ''', order_id, line, units, pid)
        execute(self.conn, '''
            INSERT dbo.Payment(PaymentID,OrderID,Kind,Channel,Amount,Status,ReferenceNo)
            VALUES(NEXT VALUE FOR app.SeqPayment,?,'PAY','CASH',?,'SUCCESS',?)''', order_id, amount, f'LAB-PAY-{order_id}')
        return order_id

    def doc(self, qty=5, q_qty=0):
        rows = [{'ingredient_id': iid, 'quantity': n}
                for iid, n in ((self.p, qty),(self.q,q_qty)) if n]
        return scalar(self.conn, '''
            BEGIN TRAN;
            EXEC app.CreateRestock ?,N'Week 12/13 lab',?;
            COMMIT;
            ''', self.employee, json.dumps(rows, indent=2))

    def order_status(self, order):
        return scalar(self.conn, 'SELECT Status FROM dbo.SalesOrder WHERE OrderID=?', order)

    def doc_status(self, doc):
        return scalar(self.conn, 'SELECT Status FROM app.Restock WHERE RestockID=?', doc)

    def snapshot(self, order=None, doc=None):
        row = execute(self.conn, '''
            SELECT (SELECT COUNT(*) FROM app.StockAudit WHERE IngredientID IN(?,?)) AuditCount,
              (SELECT COUNT(*) FROM dbo.StockMovement WHERE IngredientID IN(?,?)) MovementCount,
              (SELECT COUNT(*) FROM dbo.StockReservation WHERE OrderID=?) Reservations,
              (SELECT COUNT(*) FROM dbo.PointLedger WHERE OrderID=?) AwardCount,
              (SELECT Points FROM dbo.Member WHERE MemberID=1) Points,
              (SELECT COUNT(*) FROM dbo.OrderItem WHERE OrderID=?) Items,
              (SELECT COUNT(*) FROM dbo.Payment WHERE OrderID=?) Payments,
              (SELECT COUNT(*) FROM app.RestockLine WHERE RestockID=?) RestockLines,
              (SELECT SUM(Quantity) FROM app.RestockLine WHERE RestockID=?) RestockQuantity,
              (SELECT CompletedAt FROM dbo.SalesOrder WHERE OrderID=?) CompletedAt,
              (SELECT ReceivedAt FROM app.Restock WHERE RestockID=?) ReceivedAt
              ''', self.p,self.q,self.p,self.q,order,order,order,order,doc,doc,order,doc)[0][0]
        return dict(row, stock=self.stock(), order_status=self.order_status(order) if order else None,
                    restock_status=self.doc_status(doc) if doc else None)

    def step(self, conn, name, step, **values):
        source = (SQL/'concurrency'/f'{name}.sql').read_text(encoding='utf-8-sig')
        steps = re.split(r'^-- STEP (\w+)\s*$', source, flags=re.M)
        sql = dict(zip(steps[1::2], steps[2::2]))[step]
        entry = {'script':name,'step':step,'parameters':values,
                 'started_at':datetime.now().isoformat(timespec='milliseconds')}
        EVIDENCE.setdefault('W13 executed steps', []).append(entry)
        try:
            return execute(conn, sql.format(p=self.p,q=self.q,employee=self.employee,**values))
        finally:
            entry['ended_at'] = datetime.now().isoformat(timespec='milliseconds')

    def wait(self, blocker, waiter, step):
        until = time.monotonic()+6
        while time.monotonic()<until:
            requests, locks = batches(self.conn, SQL/'concurrency/observe.sql')
            matches = [row for row in requests if row['session_id']==waiter and row['blocking_session_id']==blocker]
            if matches:
                result={'step':step, 'requests':matches,
                        'locks':[row for row in locks if row['request_session_id'] in (blocker,waiter)]}
                assert any(row['request_status'] in ('WAIT','CONVERT') for row in result['locks']), result
                return result
            time.sleep(0.05)
        raise AssertionError(f'No observed lock wait at {step}: {waiter} behind {blocker}')


def weekly_checks(lab):
    c = lab.conn
    stats = execute(c,"EXEC app.SalesStatistics '2026-09-09','2026-09-09'")
    totals = stats[0][0]
    check('W10 inclusive sales totals',[6,7,'104.20'],
          [totals['OrderCount'],totals['SalesQuantity'],str(totals['ReceiptTotal'])])
    EVIDENCE['W10 normal sales result sets'] = stats
    check('W10 empty sales counts',[0,0],[scalar(c,"EXEC app.SalesStatistics '2001-01-01','2001-01-01'"),
          len(execute(c,"SELECT * FROM app.ProductSalesSummary('2001-01-01','2001-01-01')")[0])])
    EVIDENCE['W10 date rejection'] = [failed(c,57301,'EXEC app.SalesStatistics ?,?',start,end)
                                      for start,end in [(None,'2026-09-09'),('2026-10-01','2026-09-09')]]
    check('W10 reorder target, already enough, wrong SKU, NULL',[5,0,None,None],
          list(execute(c,'SELECT app.ReorderQuantity(?,15) shortage, app.ReorderQuantity(?,5) enough, app.ReorderQuantity(-1,5) missing, app.ReorderQuantity(?,NULL) invalid',
                       lab.product_p,lab.product_p,lab.product_p)[0][0].values()))
    discounts = []
    for member, total in ((None,60),(1,59),(1,60),(9999,60),(1,-1),(1,None)):
        discounts.append(execute(c,'SELECT * FROM app.MemberDiscount(?,?)',member,total)[0])
    check('W10 discount values and invalid parameters',['0.00','0.00','3.00',None,None,None],
          [str(result[0]['DiscountAmount']) if result else None for result in discounts])
    check('W10 sales TVF from SELECT',3,scalar(c,"SELECT COUNT(*) FROM app.ProductSalesSummary('2026-09-09','2026-09-09')"))
    lab.reset()
    EVIDENCE['W10 adjustment input']={'product':lab.product_p,'quantity':2,'reason':'Lab positive','employee':lab.employee}
    execute(c,'EXEC app.AdjustProductStock ?,2,N\'Lab positive\',?',lab.product_p,lab.employee)
    check('W10 positive cup-equivalent stock adjustment',[12,8],lab.stock())
    before=lab.snapshot()
    EVIDENCE['W10 adjustment errors']=[
        failed(c,native,"EXEC app.AdjustProductStock ?,?,N'Lab invalid',?",pid,qty,lab.employee)
        for native,pid,qty in [(57303,-1,2),(57302,lab.product_p,0),(57302,lab.product_p,None),(57304,lab.product_p,-99)]
    ]
    check('W10 rejected adjustments preserve all rows',before,lab.snapshot())
    lab.reset()
    check('W11 stock audit includes multi-row INSERT',2,scalar(c,'''
      SELECT COUNT(*) FROM app.StockAudit WHERE IngredientID IN(?,?) AND Operation='INSERT' ''',lab.p,lab.q))
    execute(c,'BEGIN TRAN')
    try:
        last=scalar(c,'SELECT MAX(AuditID) FROM app.StockAudit')
        execute(c,"""DECLARE @id int=NEXT VALUE FOR app.SeqIngredient;
            INSERT dbo.Ingredient VALUES(@id,N'实验单行审计',N'份');
            INSERT dbo.Stock VALUES(@id,0,0);""")
        check('W11 one-row stock insert audited',1,scalar(c,"SELECT COUNT(*) FROM app.StockAudit WHERE AuditID>? AND Operation='INSERT'",last))
        execute(c,'UPDATE dbo.Stock SET OnHand=OnHand+1 WHERE IngredientID=?',lab.p)
        execute(c,'UPDATE dbo.Stock SET OnHand=OnHand+2 WHERE IngredientID IN(?,?)',lab.p,lab.q)
        audits=execute(c,'SELECT * FROM app.StockAudit WHERE AuditID>? ORDER BY AuditID',last)[0]
        check('W11 one insert plus one-row and two-row update audits',4,len(audits))
        EVIDENCE['W11 audit details']=audits
    finally:
        execute(c,'ROLLBACK')
    check('W11 audit and stock roll back together',0,scalar(c,'SELECT COUNT(*) FROM app.StockAudit WHERE AuditID>?',last))
    windows=batches(c, SQL/'window_query.sql')
    check('W11 rank values and 3-calendar-day average',[1,2,3,'34.733333'],
          [*[r['SalesRank'] for r in windows[0]],str(windows[1][8]['ThreeDayAverage'])])
    EVIDENCE['W11 window results']=windows
    trees=batches(c, SQL/'recursive_query.sql')
    check('W12 root, intermediate, leaf and absent nodes',[5,2,1,0],[len(tree) for tree in trees])
    EVIDENCE['W12 CTE results']=trees
    lab.reset()
    order=lab.order(2,1,member=1)
    order_before=lab.snapshot(order=order)
    EVIDENCE['W12 order mid-write failure']=failed(c,57309,'EXEC app.CompleteOrder ?,?,1,1',order,lab.employee)
    check('W12 rollback restores order, details, payment, stock, audit, movements and points',order_before,lab.snapshot(order=order))
    changed=execute(c,'EXEC app.CompleteOrder ?,?,0,1',order,lab.employee)
    after=lab.snapshot(order=order)
    check('W12 order commit status, stock, flows, award and balance',
          ['COMPLETED',[8,7],2,2,1,order_before['Points']+39],
          [after['order_status'],after['stock'],after['MovementCount']-order_before['MovementCount'],after['AuditCount']-order_before['AuditCount'],after['AwardCount'],after['Points']])
    EVIDENCE['W12 order initial, call and committed']={'order':order,'before':order_before,'call':changed,'after':after}
    check('W12 repeated completion reports unchanged',False,execute(c,'EXEC app.CompleteOrder ?,?,0,1',order,lab.employee)[0][0]['Changed'])
    check('W12 repeated completion has no repeated writes',after,lab.snapshot(order=order))
    EVIDENCE['W11 repeated status UPDATE rejected']=failed(c,57204,"UPDATE dbo.SalesOrder SET Status='COMPLETED' WHERE OrderID=?",order)
    empty=lab.order(detail=False)
    EVIDENCE['W11 completion trigger rejects invalid paid order']=failed(c,57204,
        "UPDATE dbo.SalesOrder SET Status='COMPLETED',CompletedAt=SYSDATETIME() WHERE OrderID=?",empty)
    EVIDENCE['W12 order input rejections']=[
        failed(c,57205,'EXEC app.CompleteOrder -1,?,0,1',lab.employee),
        failed(c,57204,'EXEC app.CompleteOrder ?,?,0,1',empty,lab.employee),
        failed(c,57304,'EXEC app.CompleteOrder ?,?,0,1',lab.order(99),lab.employee)]
    lab.reset()
    doc=lab.doc(5,2)
    before=lab.snapshot(doc=doc)
    EVIDENCE['W12 restock mid-write failure']=failed(c,57309,'EXEC app.ReceiveRestock ?,?,1',doc,lab.employee)
    check('W12 failed receipt leaves document, lines, audit and stock unchanged',before,lab.snapshot(doc=doc))
    changed=execute(c,'EXEC app.ReceiveRestock ?,?',doc,lab.employee)
    after=lab.snapshot(doc=doc)
    check('W12 receipt commit stock and status',[[15,10],'RECEIVED',2,2],
          [after['stock'],after['restock_status'],after['AuditCount']-before['AuditCount'],after['MovementCount']-before['MovementCount']])
    assert after['ReceivedAt'] is not None
    EVIDENCE['W12 restock initial, call and committed']={'doc':doc,'before':before,'call':changed,'after':after}
    check('W12 repeated receipt reports unchanged',False,execute(c,'EXEC app.ReceiveRestock ?,?',doc,lab.employee)[0][0]['Changed'])
    check('W12 repeated receipt has no repeated writes',after,lab.snapshot(doc=doc))
    EVIDENCE['W12 nonpositive restock invalid']=failed(c,57302,"BEGIN TRAN; EXEC app.CreateRestock ?,N'Invalid',?; COMMIT;",
        lab.employee,json.dumps([{'ingredient_id':lab.p,'quantity':0}]))
    execute(c,'IF @@TRANCOUNT>0 ROLLBACK')
    EVIDENCE['W12 restock JSON must be an array']=failed(c,57302,
        "BEGIN TRAN; EXEC app.CreateRestock ?,N'Invalid',?; COMMIT;",
        lab.employee,json.dumps({'ingredient_id':lab.p,'quantity':1}))
    execute(c,'IF @@TRANCOUNT>0 ROLLBACK')

def concurrency_checks(lab):
    with connect(lab.database) as a, connect(lab.database) as b, ThreadPoolExecutor(max_workers=2) as pool:
        sa, sb = scalar(a,'SELECT @@SPID'), scalar(b,'SELECT @@SPID')
        check('W13 two distinct SPIDs',True,sa!=sb)
        EVIDENCE['W13 environment'] = execute(lab.conn,'''
          SELECT CONVERT(varchar(40),SERVERPROPERTY('ProductVersion')) ProductVersion,
            CONVERT(int,is_read_committed_snapshot_on) RCSI FROM sys.databases WHERE database_id=DB_ID()
          ''')[0][0] | {'A':sa,'B':sb,'observer':scalar(lab.conn,'SELECT @@SPID')}
        try:
            for finish, expected in (('A2',13),('A3',15)):
                lab.reset()
                order,doc=lab.order(),lab.doc()
                lab.step(a,'lock_A','A1',order=order)
                receive=pool.submit(lab.step,b,'lock_B','B1',doc=doc)
                EVIDENCE[f'W13 lock wait {finish}']=lab.wait(sa,sb,'B1 waits on order P')
                lab.step(a,'lock_A',finish)
                result=receive.result(timeout=15)
                check(f'W13 wait and release {finish}',
                      [expected,'COMPLETED' if finish=='A2' else 'READY','RECEIVED'],
                      [lab.stock()[0],lab.order_status(order),lab.doc_status(doc)])
                EVIDENCE[f'W13 released {finish} result']=result
            lab.reset()
            lab.step(a,'isolation_A','A1',doc=lab.doc())
            dirty=lab.step(b,'isolation_B','B1')[0][0]['OnHand']
            lab.step(a,'isolation_A','A2')
            check('W13 dirty read before rollback then restored',[15,10],[int(dirty),lab.stock()[0]])
            lab.step(a,'isolation_A','A1',doc=lab.doc())
            pending=pool.submit(lab.step,b,'isolation_B','B2')
            EVIDENCE['W13 read committed lock wait']=lab.wait(sa,sb,'B2 READ COMMITTED + READCOMMITTEDLOCK on P')
            lab.step(a,'isolation_A','A2')
            check('W13 read committed sees persisted stock',10,int(pending.result(timeout=15)[0][0]['OnHand']))
            lab.reset()
            before=lab.step(a,'repeat_A','A1')[0][0]['OnHand']
            lab.step(b,'lock_B','B1',doc=lab.doc())
            after=lab.step(a,'repeat_A','A2')[0][0]['OnHand']
            lab.step(a,'repeat_A','A3')
            check('W13 nonrepeatable read READ COMMITTED',[10,15],[int(before),int(after)])
            lab.reset()
            before=lab.step(a,'repeat_A','A4')[0][0]['OnHand']
            pending=pool.submit(lab.step,b,'lock_B','B1',doc=lab.doc())
            EVIDENCE['W13 repeatable read lock wait']=lab.wait(sa,sb,'B1 waits on P read lock')
            after=lab.step(a,'repeat_A','A2')[0][0]['OnHand']
            lab.step(a,'repeat_A','A3')
            pending.result(timeout=15)
            check('W13 repeatable read and released B',[10,10,15],[int(before),int(after),lab.stock()[0]])
            lab.reset()
            baseline=lab.snapshot()
            lab.step(a,'deadlock_A','A1')
            lab.step(b,'deadlock_B','B1')
            pending=pool.submit(lab.step,a,'deadlock_A','A2')
            EVIDENCE['W13 deadlock first edge']=lab.wait(sb,sa,'A holds P and waits on Q held by B')
            try:
                lab.step(b,'deadlock_B','B2')
            except pyodbc.Error as error:
                assert '(1205)' in str(error.args), error.args
                EVIDENCE['W13 deadlock victim']={'A':sa,'B':sb,'victim':sb,'native':1205,'message':str(error.args[1]),
                        'cycle':'A owns Stock(P), wants Stock(Q); B owns Stock(Q), wants Stock(P)'}
            else:
                raise AssertionError('Reverse order did not produce deadlock 1205')
            pending.result(timeout=15)
            lab.step(a,'deadlock_A','A3')
            after=lab.snapshot()
            check('W13 victim rollback (B +7 removed from Q), surviving writes',[[11,9],2,0],
                    [after['stock'],after['AuditCount']-baseline['AuditCount'],scalar(b,'SELECT @@TRANCOUNT')])
            # The didactic raw updates above intentionally do not write business movements.
            # Restore them before applying stock/ledger reconciliation.
            execute(lab.conn,'UPDATE dbo.Stock SET OnHand=CASE WHEN IngredientID=? THEN 10 ELSE 8 END WHERE IngredientID IN(?,?)',
                    lab.p,lab.p,lab.q)
            lab.reset()
            order,doc=lab.order(2,1),lab.doc(5,2)
            lab.step(a,'ordered_A','A1',order=order)
            pending=pool.submit(lab.step,b,'ordered_B','B1',doc=doc)
            EVIDENCE['W13 ordered business lock wait']=lab.wait(sa,sb,'Both business cursors use IngredientID ASC; B waits on P')
            lab.step(a,'ordered_A','A2')
            pending.result(timeout=15)
            check('W13 ordered transactions both commit',[[13,9],'COMPLETED','RECEIVED'],
                 [lab.stock(),lab.order_status(order),lab.doc_status(doc)])
            lab.reset()
            order1,order2=lab.order(6),lab.order(6)
            fa=pool.submit(lab.step,a,'race_A','A1',order=order1)
            fb=pool.submit(lab.step,b,'race_B','B1',order=order2)
            results=[]
            for order,future in ((order1,fa),(order2,fb)):
                try:
                    future.result(timeout=15)
                    results.append({'order':order,'result':'COMPLETED'})
                except pyodbc.Error as error:
                    assert '(57304)' in str(error.args),error.args
                    results.append({'order':order,'result':'INSUFFICIENT_STOCK','native':57304})
            EVIDENCE['W13 competing orders on P']=results
            check('W13 competing orders do not oversell',[[4,8],['COMPLETED','READY'],1],
              [lab.stock(),sorted((lab.order_status(order1),lab.order_status(order2))),
               scalar(lab.conn,"SELECT COUNT(*) FROM dbo.StockMovement WHERE OrderID IN(?,?) AND Kind='SALE'",order1,order2)])
            check('W13 all business stock reconciles with movements',0,scalar(lab.conn,'''
              SELECT COUNT(*) FROM dbo.Stock s WHERE s.OnHand<>COALESCE((SELECT SUM(Delta)
               FROM dbo.StockMovement WHERE IngredientID=s.IngredientID),0)'''))
        finally:
            check('W13 both sessions closed all transactions',[0,0],
                  [lab.step(conn,'cleanup','C1')[0][0]['OpenTransactions'] for conn in (a,b)])


def main():
    load_env()
    database = f'TeaShopTest_V20_{datetime.now():%Y%m%d_%H%M%S}_{uuid4().hex[:6]}'
    started=datetime.now().isoformat(timespec='seconds')
    out=ROOT/'result/generated/stage3/sql-verification.json'
    status='FAILED'
    try:
        init(database)
        seed(database,uuid4().hex)
        with connect(database) as conn:
            lab=Lab(database,conn)
            weekly_checks(lab)
            concurrency_checks(lab)
        status='PASSED'
    finally:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({'status':status,'database':database,'started':started,
            'finished':datetime.now().isoformat(timespec='seconds'),'results':EVIDENCE},
            ensure_ascii=False,indent=2,default=str)+'\n',encoding='utf-8')
        print(status, database, out)


if __name__=='__main__':
    main()
