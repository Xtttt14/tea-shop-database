import hashlib
import json
import secrets
from decimal import Decimal, InvalidOperation
from flask import current_app, g
from werkzeug.security import generate_password_hash, check_password_hash
from .db import unit_of_work
from .errors import Problem, require


SUGARS = {'无糖', '三分糖', '半糖', '全糖'}
TEMPS = {'热', '常温', '少冰', '正常冰'}


def text(value, label, length):
    require(isinstance(value, str) and 0 < len(value.strip()) <= length, f'{label}不能为空且不能超过{length}字', 'INVALID_INPUT', 400)
    return value.strip()


def integer(value, label, low=1, high=1000000000):
    require(type(value) is int and low <= value <= high, f'{label}必须为{low}至{high}的整数', 'INVALID_INPUT', 400)
    return value


def number(value, label, places=2, maximum='99999999.99'):
    try:
        require(type(value) in (str, int), f'{label}请使用十进制数值', 'INVALID_INPUT', 400)
        n = Decimal(value)
        require(n.is_finite() and 0 < n <= Decimal(maximum) and n == n.quantize(Decimal(10) ** -places),
                f'{label}必须为有效正数，最多{places}位小数', 'INVALID_INPUT', 400)
        return n
    except (InvalidOperation, ValueError, TypeError):
        raise Problem('INVALID_INPUT', f'{label}格式错误', 400)


def json_value(value):
    if isinstance(value, Decimal):
        return format(value, 'f')
    if hasattr(value, 'isoformat'):
        return value.isoformat()
    raise TypeError(type(value).__name__)


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), default=json_value)


def mutation(actor, role, op, key, payload, work):
    key = text(key, '请求标识', 80)
    digest = hashlib.sha256(encoded(payload).encode()).hexdigest()
    with unit_of_work(role) as repo:
        old = repo.one('dedup_lock', actor.id, op, key)
        if old:
            require(old['RequestHash'] == digest, '同一请求标识不能用于不同内容', 'IDEMPOTENCY_CONFLICT')
            return json.loads(old['ResultJson'])
        result = work(repo)
        repo.run('dedup_insert', actor.id, op, key, digest, encoded(result))
        return result


def event(repo, actor, order, op, before=None, after=None, reason=''):
    repo.run('event', actor.id, order, op, before, after, reason, getattr(g, 'request_id', 'cli'))


def fault(stage):
    if current_app.testing and current_app.config.get('FAIL_AT') == stage:
        raise Problem('TEST_FAULT', '测试故障注入', 500)


def enroll(data):
    login = text(data.get('login'), '账号', 80)
    phone = text(data.get('phone'), '联系方式', 20)
    display = text(data.get('name'), '称呼', 40)
    password = text(data.get('password'), '密码', 128)
    require(len(password) >= 10, '密码至少10位', 'INVALID_INPUT', 400)
    with unit_of_work('auth') as repo:
        require(not repo.one('account', login), '账号不可用', 'ACCOUNT_CONFLICT')
        require(not repo.one('member_phone', phone), '该联系方式需要通过门店核验后绑定', 'MEMBER_BIND_REQUIRED')
        repo.one('account_insert', login, generate_password_hash(password), 'CUSTOMER', None, None)
    return {'registered': True}


def login_account(data):
    login = text(data.get('login'), '账号', 80)
    password = text(data.get('password'), '密码', 128)
    portal = data.get('portal')
    require(portal is None or portal in ('member','manager','staff'), '请选择有效的登录入口', 'INVALID_INPUT', 400)
    with unit_of_work('auth') as repo:
        row = repo.one('account', login)
        require(row and check_password_hash(row['PasswordHash'], password), '账号或密码不正确', 'INVALID_CREDENTIALS', 401)
        require(row['IsActive'] and (row['AccountType'] != 'EMPLOYEE' or row['EmployeeActive']), '账号已停用', 'INVALID_CREDENTIALS', 401)
        if portal is not None:
            account_type = 'CUSTOMER' if portal == 'member' else 'EMPLOYEE'
            require(row['AccountType'] == account_type, '请使用此账号对应的登录入口', 'LOGIN_PORTAL_MISMATCH', 403)
            if portal == 'manager':
                permissions = {item['PermissionCode'] for item in repo.run('permissions', row['AccountID'])}
                require('MANAGE' in permissions, '请使用门店人员登录入口', 'LOGIN_PORTAL_MISMATCH', 403)
        locked = repo.one('account_lock', row['AccountID'])
        if row['AccountType'] == 'CUSTOMER' and locked['MemberID'] is None:
            require(data.get('phone') and data.get('name'), '首次登录请补充称呼和联系方式', 'MEMBER_PROFILE_REQUIRED', 400)
            phone, display = text(data['phone'],'联系方式',20),text(data['name'],'称呼',40)
            require(not repo.one('member_phone', phone), '联系方式需要门店核验，不能自动认领已有会员', 'MEMBER_BIND_REQUIRED')
            member = repo.one('member_insert', phone, display)['MemberID']
            repo.run('bind_member', row['AccountID'], member)
        return row['AccountID']


def locked_order(repo, actor, order_id, *, editable=False):
    row = repo.one('order_lock', integer(order_id, '订单编号'))
    require(row and (actor.kind != 'CUSTOMER' or row['MemberID'] == actor.member), '未找到订单', 'NOT_FOUND', 404)
    require(row['Revision'] is not None and row['Fulfillment'] == 'PICKUP'
            and row['MemberCouponID'] is None, '历史或扩展业务订单仅支持查看', 'READ_ONLY_ORDER')
    if actor.kind == 'CUSTOMER' and editable:
        require(row['Channel'] == 'ONLINE', '柜台订单请由收银办理', 'FORBIDDEN', 403)
    return row


def validated_items(repo, items, old_items=()):
    require(isinstance(items, list) and 1 <= len(items) <= 30, '订单应有1至30项商品', 'INVALID_INPUT', 400)
    output = []
    old = {r['LineNumber']: r for r in old_items}
    # Read SKU/recipe locks in a stable order while keeping input line order in the snapshot.
    ids = sorted({integer(i.get('product_id'), '商品编号') for i in items if isinstance(i, dict)})
    products, recipes = {}, {}
    for pid in ids:
        p = repo.one('product_lock', pid)
        require(p and p['IsActive'], '商品不存在或已下架', 'PRODUCT_UNAVAILABLE')
        products[pid] = p
        recipes[pid] = repo.run('recipe', pid)
        require(recipes[pid], '商品尚未配置配方，暂不可售', 'RECIPE_MISSING')
    for i in items:
        require(isinstance(i, dict), '商品明细格式错误', 'INVALID_INPUT', 400)
        pid, qty = integer(i.get('product_id'), '商品编号'), integer(i.get('quantity'), '杯数', high=99)
        sugar, temp = i.get('sugar', '半糖'), i.get('temperature', '少冰')
        require(isinstance(sugar,str) and isinstance(temp,str) and sugar in SUGARS and temp in TEMPS, '糖度或温度不支持', 'INVALID_INPUT', 400)
        previous = None
        if 'line_number' in i:
            line = integer(i['line_number'], '原明细行号')
            previous = old.pop(line, None)
            require(previous and previous['ProductID'] == pid, '原明细不存在或商品不一致', 'INVALID_INPUT', 400)
        p = products[pid]
        output.append({'product': pid, 'quantity': qty, 'name': previous['ProductName'] if previous else p['ProductName'],
                       'size': previous['CupSize'] if previous else p['CupSize'], 'price': previous['UnitPrice'] if previous else p['Price'],
                       'sugar': sugar, 'temperature': temp})
    total = sum((r['price'] * r['quantity'] for r in output), Decimal(0))
    require(total <= Decimal('99999999.99'), '订单金额超出限制', 'INVALID_INPUT', 400)
    return output, total


def write_items(repo, oid, rows):
    for line, i in enumerate(rows, 1):
        repo.run('item_insert', oid, line, i['product'], i['name'], i['size'], i['quantity'], i['price'], i['sugar'], i['temperature'])


def create_order(actor, data, key, counter=False):
    if counter:
        actor.demand('CASHIER')
        member = data.get('member_id')
        if member is not None:
            integer(member, '会员编号')
        require(type(data.get('points_opt_in')) is bool, '请明确选择本单是否累计积分', 'INVALID_INPUT', 400)
        opt = data['points_opt_in']
        require(member is not None or not opt, '非会员订单不能累计积分', 'INVALID_INPUT', 400)
    else:
        require(actor.kind == 'CUSTOMER' and actor.member, '仅已登录会员可线上下单', 'FORBIDDEN', 403)
        member, opt = actor.member, True
        require('member_id' not in data and 'points_opt_in' not in data, '线上会员身份和积分资格由系统确定', 'INVALID_INPUT', 400)
    require(not any(k in data for k in ('coupon_id','member_coupon_id','payment_channel')) and data.get('fulfillment','PICKUP') == 'PICKUP',
            '本期支持门店自提，会员折扣由系统自动计算', 'UNSUPPORTED_OPERATION', 400)
    def work(repo):
        rows, total = validated_items(repo, data.get('items'))
        oid = repo.one('order_insert', member, actor.employee if counter else None, 'COUNTER' if counter else 'ONLINE', total)['OrderID']
        repo.run('context_insert', oid, actor.id, opt, 0)
        write_items(repo, oid, rows)
        price = repo.one('price_order', oid)
        fault('items')
        repo.run('reservations_sync', oid)
        fault('reserve')
        event(repo, actor, oid, 'CREATE', None, 'PENDING')
        return {'order_id': oid, 'status': 'PENDING', 'payable': price['Payable'], 'discount': price['DiscountAmount']}
    return mutation(actor, actor.role(), 'CREATE_COUNTER' if counter else 'CREATE', key, data, work)


def require_no_pending(payments):
    require(not any(p['Status'] in ('PENDING','VERIFYING') for p in payments), '支付或退款正在核对，请稍后处理', 'PAYMENT_VERIFYING')


def edit_order(actor, oid, data, key):
    if actor.kind != 'CUSTOMER':
        actor.demand('CASHIER')
    def work(repo):
        order = locked_order(repo, actor, oid, editable=True)
        require(order['Status'] == 'PENDING', '仅待支付订单可编辑')
        require_no_pending(repo.run('payments', oid))
        require(integer(data.get('revision'), '订单版本') == order['Revision'], '订单已被更新，请刷新后重试', 'REVISION_CONFLICT')
        rows, _ = validated_items(repo, data.get('items'), repo.run('items', oid))
        previous = repo.run('reservations', oid)
        require(all(r['Status'] == 'RESERVED' for r in previous), '预留状态不一致')
        repo.run('item_delete', oid)
        write_items(repo, oid, rows)
        repo.run('price_order', oid)
        repo.run('reservations_sync', oid)
        require(repo.one('context_update', oid, order['Revision'])['Affected'] == 1, '订单版本冲突')
        event(repo, actor, oid, 'EDIT', 'PENDING', 'PENDING')
        return {'order_id': oid, 'status':'PENDING', 'revision':order['Revision']+1}
    return mutation(actor, actor.role(), 'EDIT:'+str(oid), key, data, work)


def order_action(actor, oid, action, data, key):
    permission = 'MAKE' if action in ('start','ready') else 'CASHIER'
    actor.demand(permission)
    transitions = {'start': ('PAID','MAKING'), 'ready':('MAKING','READY'), 'handover':('READY','COMPLETED')}
    require(action in transitions, '操作不存在', 'NOT_FOUND', 404)
    before, after = transitions[action]
    def work(repo):
        order = locked_order(repo, actor, oid)
        if order['Status'] == after:
            return {'order_id':oid,'status':after}
        require(order['Status'] == before, '订单状态已改变，请刷新')
        payments = repo.run('payments', oid)
        require_no_pending(payments)
        require(any(p['Kind']=='PAY' and p['Status']=='SUCCESS' and p['Amount']==order['Payable'] for p in payments), '缺少成功支付记录')
        require(not any(p['Kind']=='REFUND' and p['Status']=='SUCCESS' for p in payments), '订单已退款')
        if action == 'start':
            require(repo.one('start_production', oid)['Affected']==1, '库存预留不一致')
            fault('consume')
        elif action == 'handover':
            require(repo.one('complete_pickup', oid)['Changed'], '订单状态冲突')
            fault('points')
        else:
            require(repo.one('order_status', oid, before, after)['Affected']==1, '订单状态冲突')
        event(repo, actor, oid, action.upper(), before, after)
        return {'order_id':oid,'status':after}
    return mutation(actor, actor.role(permission), action.upper()+':'+str(oid), key, data, work)


def payment_operation(actor, oid, kind, data, key):
    """Persist request -> call restart-safe simulator -> atomically apply result.

    Cancellation holds the same order lock as production. Pending refund blocks production.
    """
    if actor.kind != 'CUSTOMER':
        actor.demand('CASHIER')
    role = actor.role()
    default_reason = '顾客制作前取消' if actor.kind=='CUSTOMER' else '店员办理制作前取消'
    reason = text(data.get('reason', default_reason), '取消原因', 200) if kind == 'REFUND' else ''
    op = kind+':'+str(oid)
    def accept(repo):
        order = locked_order(repo, actor, oid, editable=True)
        payments = repo.run('payments', oid)
        if kind == 'REFUND' and order['Status']=='CANCELLED':
            return {'order_id':oid,'status':'CANCELLED'}
        if kind == 'PAY' and order['Status']=='PAID':
            return {'order_id':oid,'status':'PAID'}
        require(order['Status'] in (('PENDING',) if kind=='PAY' else ('PENDING','PAID')), '当前状态不允许付款或取消')
        pending = [p for p in payments if p['Status'] in ('PENDING','VERIFYING')]
        require(not pending, '已有支付或退款待核对，请使用核对入口', 'PAYMENT_VERIFYING')
        if kind == 'REFUND' and order['Status']=='PENDING':
            require(not any(p['Kind']=='PAY' and p['Status']=='SUCCESS' for p in payments), '支付状态不一致')
            release(repo, oid)
            event(repo, actor, oid, 'CANCEL', 'PENDING', 'CANCELLED', reason)
            return {'order_id':oid,'status':'CANCELLED'}
        original = None
        channel = 'EXTERNAL' if order['Channel']=='ONLINE' else 'CASH'
        if kind=='PAY' and channel=='CASH':
            actor.demand('CASHIER')
        if kind=='REFUND':
            original = next((p for p in payments if p['Kind']=='PAY' and p['Status']=='SUCCESS'), None)
            require(original and original['Amount']==order['Payable'] and original['Channel'] in ('CASH','EXTERNAL'), '原支付不符合退款条件')
            channel = original['Channel']
            if channel == 'CASH':
                actor.demand('CASHIER')
        reference = ('PAY-' if kind=='PAY' else 'REF-') + secrets.token_hex(16)
        pid = repo.one('payment_insert', oid, kind, channel, order['Payable'], reference, original['PaymentID'] if original else None)['PaymentID']
        event(repo, actor, oid, kind+'_REQUEST', order['Status'], order['Status'], reason)
        return {'order_id':oid, 'payment_id':pid, 'reference':reference, 'kind':kind, 'channel':channel, 'reason':reason}
    accepted = mutation(actor, role, op, key, data, accept)
    if 'payment_id' not in accepted:
        return accepted
    return settle_payment(actor, oid, accepted, role)


def release(repo, oid):
    require(repo.one('reservations_release', oid)['Affected']==1, '预留释放失败')


def settle_payment(actor, oid, accepted, role):
    gateway = current_app.config['PAYMENT_GATEWAY']
    result = gateway.result(accepted['reference'], testing=current_app.testing, outcome=current_app.config.get('PAYMENT_OUTCOME'))
    with unit_of_work(role) as repo:
        order = locked_order(repo, actor, oid, editable=True)
        payment = next((p for p in repo.run('payments', oid) if p['PaymentID']==accepted['payment_id']), None)
        require(payment, '支付记录不存在', 'NOT_FOUND', 404)
        if payment['Status'] in ('SUCCESS','FAILED'):
            return {'order_id':oid,'status':order['Status'],'payment_status':payment['Status']}
        kind = payment['Kind']
        require(order['Status']==('PENDING' if kind=='PAY' else 'PAID'), '订单支付状态不一致')
        repo.one('payment_result', payment['PaymentID'], result)
        after = order['Status']
        if result == 'SUCCESS':
            after = 'PAID' if kind=='PAY' else 'CANCELLED'
            if kind=='REFUND':
                release(repo, oid)
            else:
                require(repo.one('order_status', oid, order['Status'], after)['Affected']==1, '订单状态冲突')
        fault('payment_result')
        event(repo, actor, oid, kind+'_'+result, order['Status'], after, accepted.get('reason',''))
        return {'order_id':oid,'status':after,'payment_status':result}


def reconcile(actor, oid):
    if actor.kind != 'CUSTOMER':
        actor.demand('CASHIER')
    with unit_of_work(actor.role()) as repo:
        locked_order(repo, actor, oid, editable=True)
        payments = repo.run('payments', oid)
        pending = next((p for p in payments if p['Status'] in ('PENDING','VERIFYING')), None)
        require(pending, '没有待核对记录')
        if pending['Channel']=='CASH':
            actor.demand('CASHIER')
        accepted = {'payment_id':pending['PaymentID'],'reference':pending['ReferenceNo'],'reason':'支付结果核对'}
    return settle_payment(actor, oid, accepted, actor.role())
