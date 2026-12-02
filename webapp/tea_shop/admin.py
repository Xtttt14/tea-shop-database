from .services import text, number, integer, mutation, event, encoded
from .errors import require
from decimal import Decimal,InvalidOperation


def product_save(actor, data, key, pid=None):
    actor.demand('MANAGE')
    code, name = text(data.get('code'), '商品编码',20), text(data.get('name'),'商品名称',60)
    size, price = text(data.get('size'),'规格',10), number(data.get('price'),'价格')
    active = data.get('active',False)
    category = data.get('category_id')
    if category is not None:
        category = integer(category, '商品分类')
    require(type(active) is bool, '上架状态必须为布尔值','INVALID_INPUT',400)
    def work(repo):
        assigned_category = category
        if pid:
            current = repo.one('product_lock',pid)
            require(current, '商品不存在','NOT_FOUND',404)
            if 'category_id' not in data:
                assigned_category = current['CategoryID']
            if active:
                recipe=repo.run('recipe',pid)
                require(recipe and all(repo.one('stock_lock',r['IngredientID']) for r in recipe), '上架前请配置配方和物料库存')
        else:
            require(not active, '新商品请先下架保存、配置配方后上架','INVALID_INPUT',400)
        result=repo.one('product_save',pid,code,name,size,price,active,assigned_category)
        event(repo,actor,None,'PRODUCT_SAVE',reason=code)
        return result
    return mutation(actor,'manager','PRODUCT:'+str(pid),key,data,work)


def recipe_save(actor,pid,data,key):
    actor.demand('MANAGE')
    rows=data.get('items')
    require(isinstance(rows,list) and 1<=len(rows)<=50,'配方应有1至50项物料','INVALID_INPUT',400)
    validated=[]
    for row in rows:
        require(isinstance(row,dict),'配方格式错误','INVALID_INPUT',400)
        validated.append((integer(row.get('ingredient_id'),'物料编号'),number(row.get('quantity'),'耗用量',3,'999999999.999')))
    require(len({r[0] for r in validated})==len(validated),'配方不能重复列出物料','INVALID_INPUT',400)
    def work(repo):
        require(repo.one('product_lock',pid),'商品不存在','NOT_FOUND',404)
        require(not repo.one('recipe_busy',pid),'商品仍有待制作预留，暂不可改配方')
        for iid,qty in sorted(validated):
            require(repo.one('stock_lock',iid),'物料不存在或没有库存记录')
        repo.run('recipe_delete',pid)
        for iid,qty in sorted(validated):
            repo.run('recipe_insert',pid,iid,qty)
        event(repo,actor,None,'RECIPE_SAVE',reason=str(pid))
        return {'product_id':pid}
    return mutation(actor,'manager','RECIPE:'+str(pid),key,data,work)


def receipt(actor,data,key):
    actor.demand('MANAGE')
    iid=integer(data.get('ingredient_id'),'物料编号')
    qty=number(data.get('quantity'),'入库量',3,'999999999.999')
    note=text(data.get('note'),'入库原因',200)
    def work(repo):
        lines=encoded([{'ingredient_id':iid,'quantity':qty}])
        doc=repo.one('restock_create',note,lines)['RestockID']
        repo.one('restock_receive',doc)
        event(repo,actor,None,'STOCK_RECEIPT',reason=note)
        return {'ingredient_id':iid,'quantity':qty,'restock_id':doc}
    return mutation(actor,'manager','STOCK_RECEIPT',key,data,work)


def ingredient(actor,data,key):
    actor.demand('MANAGE')
    name,unit=text(data.get('name'),'物料名称',60),text(data.get('unit'),'单位',10)
    group=text(data.get('group','其他'),'原料品类',20)
    target=data.get('target',0)
    if target not in (0,'0'):
        target=number(target,'补货目标',3,'999999999.999')
    def work(repo):
        result=repo.one('ingredient_insert',name,unit,group,target)
        event(repo,actor,None,'INGREDIENT_CREATE',reason=name)
        return result
    return mutation(actor,'manager','INGREDIENT_CREATE',key,data,work)


def member_create(actor,data,key):
    actor.demand('CASHIER')
    phone,name=text(data.get('phone'),'联系方式',20),text(data.get('name'),'称呼',40)
    require(data.get('consent') is True,'请先取得顾客会员建档确认','INVALID_INPUT',400)
    def work(repo):
        require(not repo.one('member_phone',phone),'会员已存在，请核验后关联')
        member=repo.one('member_insert',phone,name)
        event(repo,actor,None,'MEMBER_CREATE',reason='柜台顾客确认建档')
        return member
    return mutation(actor,actor.role(),'MEMBER_CREATE',key,data,work)


def adjust_stock(actor,data,key):
    actor.demand('MANAGE')
    iid=integer(data.get('ingredient_id'),'物料编号')
    kind=data.get('kind')
    require(kind in ('LOSS','ADJUST'),'请选择损耗或盘点','INVALID_INPUT',400)
    reason=text(data.get('note'),'调整原因',200)
    if kind=='LOSS':
        value=number(data.get('quantity'),'损耗量',3,'999999999.999')
    else:
        raw=data.get('target')
        require(type(raw) in (str,int),'盘点量格式错误','INVALID_INPUT',400)
        try:value=Decimal(raw)
        except InvalidOperation:value=Decimal('-1')
        require(value.is_finite() and 0<=value<=Decimal('999999999.999') and value==value.quantize(Decimal('.001')),'盘点量必须非负且最多3位小数','INVALID_INPUT',400)
    def work(repo):
        row=repo.one('stock_lock',iid)
        require(row,'物料不存在','NOT_FOUND',404)
        require(row['OnHand']-value>=row['Reserved'] if kind=='LOSS' else value>=row['Reserved'],
                '调整后现存不能低于已预留量','INSUFFICIENT_STOCK')
        result=repo.one('inventory_change',iid,kind,value,reason)
        if result['Changed']:
            event(repo,actor,None,'STOCK_'+kind,reason=reason)
        return {'ingredient_id':iid,'delta':result['Delta'],'changed':bool(result['Changed'])}
    return mutation(actor,'manager','STOCK_'+kind,key,data,work)


def delete_unused(actor,kind,identity,data,key):
    actor.demand('MANAGE')
    reason=text(data.get('reason'),'删除原因',200)
    def work(repo):
        if kind=='product':
            row=repo.one('product_lock',identity)
            require(row,'商品不存在','NOT_FOUND',404)
            require(not row['IsActive'],'商品请先下架')
            require(repo.one('product_references',identity)['ReferencesCount']==0,'商品已被订单或活动引用，只能下架')
            repo.run('product_delete',identity)
        else:
            row=repo.one('stock_lock',identity)
            require(row,'物料不存在','NOT_FOUND',404)
            require(row['OnHand']==0 and row['Reserved']==0,'仅零库存且无预留的物料可以删除')
            require(repo.one('ingredient_references',identity)['ReferencesCount']==0,'物料已有配方或业务流水，不能删除')
            repo.run('ingredient_delete',identity)
        event(repo,actor,None,kind.upper()+'_DELETE',reason=f'{identity}: {reason}')
        return {'deleted':True,'id':identity}
    return mutation(actor,'manager',kind.upper()+'_DELETE:'+str(identity),key,data,work)


def staff_permissions(actor, staff_id, data, key):
    actor.demand('MANAGE')
    require(set(data)=={'cashier','make'} and all(type(v) is bool for v in data.values()),
            '请分别选择收银与制作权限', 'INVALID_INPUT', 400)
    return mutation(actor,'manager',f'STAFF:{staff_id}',key,data,
                    lambda repo: repo.one('staff_permissions_set',staff_id,data['cashier'],data['make']))


def restock_create(actor, data, key):
    actor.demand('MANAGE')
    note = text(data.get('note'), '补货备注', 200)
    rows = data.get('items')
    require(isinstance(rows,list) and 1<=len(rows)<=50, '补货单应包含1至50项物料', 'INVALID_INPUT', 400)
    lines = []
    for row in rows:
        require(isinstance(row,dict), '物料格式无效', 'INVALID_INPUT', 400)
        lines.append({'ingredient_id':integer(row.get('ingredient_id'),'物料编号'),
                      'quantity':number(row.get('quantity'),'补货量',3,'999999999.999')})
    require(len({row['ingredient_id'] for row in lines})==len(lines), '同一物料只能出现一次', 'INVALID_INPUT', 400)
    return mutation(actor,'manager','RESTOCK_CREATE',key,data,
                    lambda repo: repo.one('restock_create',note,encoded(lines)))


def restock_receive(actor, doc, data, key):
    actor.demand('MANAGE')
    return mutation(actor,'manager',f'RESTOCK_RECEIVE:{doc}',key,data,
                    lambda repo: repo.one('restock_receive',doc))


def product_stock_adjust(actor, product, data, key):
    actor.demand('MANAGE')
    quantity = integer(data.get('quantity'),'调整杯数',low=-100000,high=100000)
    require(quantity!=0,'调整杯数不能为零','INVALID_INPUT',400)
    note = text(data.get('note'),'调整原因',200)
    def work(repo):
        result = repo.run('product_stock_adjust',product,quantity,note)
        event(repo,actor,None,'PRODUCT_STOCK_ADJUST',reason=note)
        return {'items':result}
    return mutation(actor,'manager',f'PRODUCT_STOCK:{product}',key,data,work)
