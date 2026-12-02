"""Read services: the HTTP layer never opens a database connection."""
import json
from datetime import date
from .db import unit_of_work
from .errors import require
from .services import text


def catalog():
    with unit_of_work('auth') as repo:
        return {'items':repo.run('catalog')}


def can_cancel(who, order, pending_settlement):
    allowed_actor = order['Channel']=='ONLINE' if who.kind=='CUSTOMER' else who.can('CASHIER')
    return (allowed_actor and not pending_settlement and order['Status'] in ('PENDING','PAID')
            and order['Revision'] is not None and order['Fulfillment']=='PICKUP' and order['MemberCouponID'] is None)


def orders(who):
    if who.kind!='CUSTOMER':
        who.demand('CASHIER')
    with unit_of_work(who.role()) as repo:
        rows = repo.run('orders')
        for row in rows:
            row['CanCancel'] = can_cancel(who,row,row['HasPendingSettlement'])
        return {'items':rows}


def order(who,oid):
    if who.kind!='CUSTOMER':
        who.demand('CASHIER')
    with unit_of_work(who.role()) as repo:
        row=repo.one('order_read',oid)
        require(row,'未找到订单','NOT_FOUND',404)
        payments = repo.run('payments',oid)
        row['CanCancel'] = can_cancel(who,row,any(p['Status'] in ('PENDING','VERIFYING') for p in payments))
        return {'order':row,'items':repo.run('items',oid),'payments':payments}


def points(who):
    require(who.kind=='CUSTOMER','仅会员可使用','FORBIDDEN',403)
    with unit_of_work('member') as repo:
        member = repo.one('member_summary')
        return {'member':member,'items':repo.run('points'), 'tier':'金卡' if member['Points']>=100 else '普通'}


def queue(who):
    who.demand('MAKE')
    with unit_of_work(who.role('MAKE')) as repo:
        return {'items':repo.run('queue')}


def lookup(who,data):
    who.demand('CASHIER')
    term=text(data.get('term'),'会员号或联系方式',80)
    with unit_of_work(who.role()) as repo:
        return {'items':repo.run('lookup_member',term)}


def management(who,resource,pid=None,dates=None):
    who.demand('MANAGE')
    mapping={'products':'products','ingredients':'ingredients','stock':'stock','stock-movements':'movements',
             'recipe':'recipe','categories':'categories','staff':'staff_list','restocks':'restocks','stock-audit':'stock_audit'}
    require(resource in mapping or resource=='sales','未找到页面','NOT_FOUND',404)
    with unit_of_work('manager') as repo:
        if resource=='sales':
            start, end = dates or (None,None)
            try:
                if (start is None) != (end is None):
                    raise ValueError('Both dates are required')
                start = date.fromisoformat(start) if start is not None else date(2000,1,1)
                end = date.fromisoformat(end) if end is not None else date.today()
            except ValueError:
                require(False,'请填写有效的起止日期','INVALID_INPUT',400)
            require(start<=end,'开始日期不能晚于结束日期','INVALID_INPUT',400)
            totals, daily, products = repo.run_sets('sales',start,end)
            return {'summary':totals[0],'items':daily,'products':products}
        rows = repo.run(mapping[resource],*([pid] if resource=='recipe' else []))
        if resource=='restocks':
            for row in rows:
                row['Lines'] = json.loads(row['Lines'])
        return {'items':rows}
