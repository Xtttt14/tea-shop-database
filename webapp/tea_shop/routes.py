from flask import Blueprint, request, session, render_template
from . import services, admin, queries, assistant
from .security import actor, csrf_token
from .errors import require

bp=Blueprint('web',__name__)


def body():
    data=request.get_json(silent=True)
    require(isinstance(data,dict),'请求必须为JSON对象','INVALID_INPUT',400)
    return data


def key():
    return request.headers.get('Idempotency-Key','')


@bp.get('/')
def index():
    return render_template('index.html')


@bp.get('/api/me')
def me():
    who=actor(optional=True)
    return {'actor':None if not who else {'id':who.id,'name':who.name,'kind':who.kind,'member_id':who.member,'permissions':sorted(who.permissions)},'csrf_token':csrf_token()}


@bp.post('/api/auth/enroll')
def enroll():
    return services.enroll(body()),201


@bp.post('/api/auth/login')
def login():
    account=services.login_account(body())
    session.clear()
    session['account_id']=account
    return me()


@bp.post('/api/auth/logout')
def logout():
    session.clear()
    return me()


@bp.get('/api/catalog')
def catalog():
    return queries.catalog()


@bp.get('/api/orders')
def orders():
    return queries.orders(actor())


@bp.get('/api/orders/<int:oid>')
def order(oid):
    return queries.order(actor(),oid)


@bp.post('/api/orders')
def create():
    return services.create_order(actor(),body(),key()),201


@bp.put('/api/orders/<int:oid>/items')
def edit(oid):
    return services.edit_order(actor(),oid,body(),key())


@bp.post('/api/orders/<int:oid>/pay')
def pay(oid):
    data=body()
    require(not data,'付款结果和渠道由系统确定','INVALID_INPUT',400)
    return services.payment_operation(actor(),oid,'PAY',data,key())


@bp.post('/api/orders/<int:oid>/cancel')
def cancel(oid):
    return services.payment_operation(actor(),oid,'REFUND',body(),key())


@bp.post('/api/orders/<int:oid>/reconcile')
def reconcile(oid):
    require(not body(),'核对结果由系统确定','INVALID_INPUT',400)
    return services.reconcile(actor(),oid)


@bp.get('/api/me/points')
def points():
    return queries.points(actor())


@bp.post('/api/staff/ask')
def ask():
    return assistant.ask(actor(), body())


@bp.post('/api/staff/orders')
def counter_order():
    return services.create_order(actor(),body(),key(),counter=True),201


@bp.get('/api/staff/making-queue')
def queue():
    return queries.queue(actor())


@bp.post('/api/staff/orders/<int:oid>/<action>')
def action(oid,action):
    data=body()
    require(not data,'此操作不接受额外参数','INVALID_INPUT',400)
    return services.order_action(actor(),oid,action,data,key())


@bp.post('/api/staff/member-lookup')
def lookup():
    return queries.lookup(actor(),body())


@bp.post('/api/staff/members')
def member():
    return admin.member_create(actor(),body(),key()),201


@bp.get('/api/admin/<resource>')
def admin_read(resource):
    return queries.management(actor(),resource,dates=(request.args.get('start'),request.args.get('end')))


@bp.put('/api/admin/staff/<int:staff_id>/permissions')
def permissions(staff_id):
    return admin.staff_permissions(actor(),staff_id,body(),key())


@bp.post('/api/admin/restocks')
def create_restock():
    return admin.restock_create(actor(),body(),key()),201


@bp.post('/api/admin/restocks/<int:doc>/receive')
def receive_restock(doc):
    return admin.restock_receive(actor(),doc,body(),key())


@bp.post('/api/admin/products/<int:pid>/stock-adjustment')
def product_stock_adjust(pid):
    return admin.product_stock_adjust(actor(),pid,body(),key())


@bp.get('/api/admin/products/<int:pid>/recipe')
def recipe_read(pid):
    return queries.management(actor(),'recipe',pid)


@bp.post('/api/admin/products')
def product_create():
    return admin.product_save(actor(),body(),key()),201


@bp.patch('/api/admin/products/<int:pid>')
def product_edit(pid):
    return admin.product_save(actor(),body(),key(),pid)


@bp.put('/api/admin/products/<int:pid>/recipe')
def recipe_edit(pid):
    return admin.recipe_save(actor(),pid,body(),key())


@bp.post('/api/admin/ingredients')
def ingredient_create():
    return admin.ingredient(actor(),body(),key()),201


@bp.post('/api/admin/stock/receipts')
def receipt():
    return admin.receipt(actor(),body(),key())


@bp.post('/api/admin/stock/adjustments')
def stock_adjustment():
    return admin.adjust_stock(actor(),body(),key())


@bp.delete('/api/admin/products/<int:pid>')
def product_delete(pid):
    return admin.delete_unused(actor(),'product',pid,body(),key())


@bp.delete('/api/admin/ingredients/<int:iid>')
def ingredient_delete(iid):
    return admin.delete_unused(actor(),'ingredient',iid,body(),key())
