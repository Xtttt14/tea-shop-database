# 实际结构和调用关系

```text
webapp/
  manage.py                  离线建库、升级、过程刷新、用户配置
  serve.py                   本机Waitress入口，禁用调试器
  export_model.py            从实际数据库导出26表模型
  export_samples.py          真实响应/脱敏日志样例
  tea_shop/
    __init__.py              配置、请求准备、统一响应/异常和日志
    routes.py                仅HTTP解析与业务调用，无连接和SQL
    queries.py               所有查询业务服务
    services.py              账号、订单、支付、制作、交付与事务编排
    admin.py                 商品、配方、入库、损耗、盘点、安全删除
    security.py              账号状态/能力及短时DB身份签发
    db.py                    连接、身份上下文、UnitOfWork和释放
    repositories.py          固定参数化SQL/过程注册表
    db_security.py           自动生成数据库角色、归属、状态前置检查
    stock_sql.py             预留同步/释放、制作耗料、管理调整原子过程
    database_errors.py       脱敏原生错误分类
    gateway.py               可替换的模拟支付适配器
    templates/index.html     页面外壳
    static/css/app.css       响应式门店界面
    static/js/app.js         菜单、账号、订单、制作、管理交互
    static/js/maintenance.js 损耗、盘点和安全删除交互
  tests/
    conftest.py              每轮独立SQL Server测试库
    test_flows.py            原交易/权限/并发/回滚测试
    test_v2.py               去重、数据库身份、调整/删除/错误分类
    test_inventory_actions.py 真实独立角色、原子操作、越权与中途失败回滚
    browser_flow.py          真实页面业务和移动端验收
sql/app/
  01-schema.sql              精简后的app核心五表
  03-security.sql            第六张短时凭据表及身份函数/触发器
  02-procedures.sql          由源码生成的过程与最小授权
  upgrade-v2.sql             既有应用的事务精简迁移
  regression-app.sql         业务汇总及退款归属对账
```

```mermaid
flowchart LR
  UI[HTML / JavaScript] --> HTTP[routes: 请求解析]
  HTTP --> SVC[queries / services / admin: 业务层]
  SVC --> UOW[db: 事务边界与身份上下文]
  UOW --> DAO[repositories: 参数化过程]
  DAO --> DB[(SQL Server: 表/约束/视图/身份检查)]
  AUTH[security: 已认证账号] --> TICKET[auth连接签发短时凭据]
  TICKET --> UOW
  SVC --> GATEWAY[模拟支付适配器]
  HTTP -.异常.-> ERR[统一错误处理与脱敏日志]
  SVC -.异常.-> ERR
  UOW -.异常.-> ERR
```

查询例：我的订单→GET /api/orders→queries.orders→UnitOfWork→app.orders→数据库从短时身份导出本人MemberID→响应。

修改例：损耗登记→POST /api/admin/stock/adjustments→admin.adjust_stock→校验MANAGE→锁Stock并验证不低于预留→更新现存、写LOSS及OperationEvent/幂等结果→一次commit。任一步异常rollback。

图中的数据库检查是角色/归属/动作前置防线，完整跨表事务仍由业务层编排，不能把低层过程调用等同于数据库已独立实现全部经营事务。
