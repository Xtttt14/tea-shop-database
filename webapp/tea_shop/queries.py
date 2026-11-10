"""Read services: the HTTP layer never opens a database connection."""
from .db import unit_of_work
from .errors import require
from .services import text


def catalog():
    with unit_of_work('auth') as repo:
        return {'items':repo.run('catalog')}


def orders(who):
    if who.kind!='CUSTOMER':
        who.demand('CASHIER')
    with unit_of_work(who.role()) as repo:
        return {'items':repo.run('orders')}


def order(who,oid):
    if who.kind!='CUSTOMER':
        who.demand('CASHIER')
    with unit_of_work(who.role()) as repo:
        row=repo.one('order_read',oid)
        require(row,'未找到订单','NOT_FOUND',404)
        return {'order':row,'items':repo.run('items',oid),'payments':repo.run('payments',oid)}


def points(who):
    require(who.kind=='CUSTOMER','仅会员可使用','FORBIDDEN',403)
    with unit_of_work('member') as repo:
        return {'member':repo.one('member_summary'),'items':repo.run('points')}


def queue(who):
    who.demand('MAKE')
    with unit_of_work(who.role('MAKE')) as repo:
        return {'items':repo.run('queue')}


def lookup(who,data):
    who.demand('CASHIER')
    term=text(data.get('term'),'会员号或联系方式',80)
    with unit_of_work(who.role()) as repo:
        return {'items':repo.run('lookup_member',term)}


def management(who,resource,pid=None):
    who.demand('MANAGE')
    mapping={'products':'products','ingredients':'ingredients','stock':'stock','stock-movements':'movements','sales':'sales','recipe':'recipe'}
    require(resource in mapping,'未找到页面','NOT_FOUND',404)
    with unit_of_work('manager') as repo:
        return {'items':repo.run(mapping[resource],*([pid] if resource=='recipe' else []))}
