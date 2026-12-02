import re


def classify(exc):
    """Return sanitized diagnostic facts; never return raw ODBC messages."""
    state=str(exc.args[0]) if exc.args else ''
    native=[int(n) for n in re.findall(r'\((\d+)\)',str(exc.args[1:]))]
    if 57205 in native:
        result=('NOT_FOUND','未找到订单',404,'foreign resource')
    elif 57202 in native:
        result=('UNAUTHENTICATED','登录身份已过期，请重试',401,'expired database capability')
    elif 57203 in native:
        result=('FORBIDDEN','没有执行此操作的权限',403,'database role or identity mismatch')
    elif any(n in native for n in (57301,57302)):
        result=('INVALID_INPUT','请检查输入的日期、数量和业务对象',400,'invalid business parameters')
    elif 57303 in native:
        result=('NOT_FOUND','未找到指定商品、物料或补货单',404,'missing business object')
    elif 57304 in native:
        result=('INSUFFICIENT_STOCK','可用库存不足',409,'insufficient stock')
    elif any(n in native for n in (57201,57204)):
        result=('BUSINESS_CONFLICT','当前数据状态不允许此操作',409,'database business guard')
    elif state=='40001' or any(n in native for n in (1205,3960)):
        result=('TRANSACTION_CONFLICT','操作发生冲突，请刷新后重试',409,'deadlock or serialization conflict')
    elif state.startswith('23') or any(n in native for n in (547,2601,2627)):
        result=('DATA_CONFLICT','数据已存在或关联状态不允许此操作',409,'foreign key, check or unique constraint')
    elif state.startswith('08') or state in ('IM002','IM003'):
        result=('DATABASE_UNAVAILABLE','系统暂时无法连接数据库，请稍后重试',503,'connection failure')
    elif state in ('HYT00','HYT01'):
        result=('DATABASE_TIMEOUT','操作超时，请稍后核对结果',504,'database timeout')
    elif any(n in native for n in (3930,3902,3903,3988)):
        result=('TRANSACTION_FAILED','操作未能提交，请核对后重试',500,'transaction failed')
    else:
        result=('DATABASE_ERROR','系统暂时无法完成操作',500,'database execution or configuration error')
    return (*result,state,native)
