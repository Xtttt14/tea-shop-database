# 接口输入、处理与输出

所有接口响应为`{code,message,data,request_id}`。写入必须JSON对象和X-CSRF-Token；除登录/建档/退出及核对外，业务写入还需Idempotency-Key。所有服务端身份来自账号会话，页面不能指定业务角色、数据库用户或支付结果。

| 接口 | 输入/校验 | 业务处理 | data输出 |
| --- | --- | --- | --- |
| GET /api/me | 会话可空 | 校验账号/在职状态，读取能力 | actor或null、csrf_token |
| POST /api/auth/enroll | login≤80、password10—128、name≤40、phone≤20 | 验证账号及电话冲突；仅保存凭据，不复制会员资料 | registered |
| POST /api/auth/login | login、password；未绑定顾客另需name/phone | 验证哈希；首次成功认证原子创建会员并绑定；重建会话 | actor、csrf_token |
| POST /api/auth/logout | 空对象 | 清会话 | actor=null、csrf_token |
| GET /api/catalog | 无 | 在售SKU与配方可售判断，不暴露原料数量 | items商品列表 |
| POST /api/orders | items1—30行，每行product_id、quantity1—99、合法sugar/temperature；仅PICKUP | 会员身份由会话决定；汇总原料、保存价格/积分快照、预留 | order_id、PENDING |
| POST /api/staff/orders | 同上；member_id可空；points_opt_in必填布尔 | CASHIER；普通购买不建会员不计分；关联会员与意愿分离 | order_id、PENDING |
| GET /api/orders | 无 | 顾客只查本人，收银查门店；数据库身份再次限制范围 | items订单列表 |
| GET /api/orders/{id} | 正整数ID | 验证归属；返回明细及支付；历史订单只读 | order、items、payments |
| PUT /api/orders/{id}/items | revision、完整items；已有行带line_number | 仅PENDING且无待核对支付；旧行保留价格；调整预留与金额，版本+1 | order_id、status、revision |
| POST /api/orders/{id}/pay | 空对象 | 模拟外部支付或授权收银确认现金；保存请求、核对结果、转PAID | order_id、status、payment_status |
| POST /api/orders/{id}/cancel | reason≤200 | 制作前；未付关闭，已付同渠道整单模拟退款，成功后释放预留 | order_id、status、payment_status（如适用） |
| POST /api/orders/{id}/reconcile | 空对象 | 查询原参考号；不新开第二次付款/退款 | order_id、status、payment_status |
| POST /api/staff/orders/{id}/start | 空对象 | MAKE，PAID→MAKING；按预留耗料、写SALE、结束预留 | order_id、MAKING |
| POST /api/staff/orders/{id}/ready | 空对象 | MAKE，MAKING→READY | order_id、READY |
| POST /api/staff/orders/{id}/handover | 空对象 | CASHIER，确认交付READY→COMPLETED，符合意愿才一次EARN | order_id、COMPLETED |
| GET /api/staff/making-queue | 无 | MAKE，只返回制作所需字段 | items制作队列 |
| GET /api/me/points | 无 | 顾客本人当前积分与流水，不接受任意会员ID | member、items |
| POST /api/staff/member-lookup | term完整电话或会员号 | CASHIER精确识别，返回脱敏联系方式；顾客确认关联 | items最小会员资料 |
| POST /api/staff/members | phone、name、consent=true | CASHIER取得确认后建立Member；不建立网页登录密码 | MemberID |
| GET /api/admin/{products/ingredients/stock/stock-movements/sales} | 固定资源白名单 | MANAGE；经营统计只计COMPLETED，含历史 | items |
| POST /api/admin/products | code≤20、name≤60、size≤10、price正数最多2小数、active=false | 创建下架SKU，先配方再上架 | ProductID |
| PATCH /api/admin/products/{id} | 同字段，active布尔 | 上架前必须有有效配方/物料库存；不改成交快照 | ProductID |
| GET /api/admin/products/{id}/recipe | ID | MANAGE | items每杯配方 |
| PUT /api/admin/products/{id}/recipe | items1—50，每物料唯一，quantity正数最多3小数 | 有有效预留时拒绝改配方；原子替换 | product_id |
| DELETE /api/admin/products/{id} | reason≤200 | 已下架且无订单/活动引用才删除；同时清未使用配方；保留审计 | deleted、id |
| POST /api/admin/ingredients | name≤60、unit≤10 | 创建物料及零库存；数量必须经流水变化 | IngredientID |
| DELETE /api/admin/ingredients/{id} | reason≤200 | 仅现存/预留零且无配方、预留或历史流水时删物料及空库存 | deleted、id |
| POST /api/admin/stock/receipts | ingredient_id、quantity正数最多3小数、note≤200 | MANAGE，OnHand增加与INBOUND流水同事务 | ingredient_id、quantity |
| POST /api/admin/stock/adjustments | ingredient_id、kind=LOSS/ADJUST、note；LOSS用正quantity，ADJUST用非负target | 锁库存；算差额，不低于Reserved；写LOSS或ADJUST；无差额不写零流水 | ingredient_id、delta、changed |

## 错误码与定位

| 分类 | HTTP/代码 | 行为 |
| --- | --- | --- |
| 参数 | 400 INVALID_INPUT | 无错误业务写入 |
| 未登录/凭据 | 401 UNAUTHENTICATED/INVALID_CREDENTIALS | 不返回内部认证信息 |
| 无权限/CSRF | 403 FORBIDDEN/CSRF_FAILED | 页面隐藏不替代后端校验 |
| 不存在/非本人 | 404 NOT_FOUND | 不泄露他人资源存在性 |
| 业务冲突 | 409 BUSINESS_CONFLICT及具体码 | 状态、库存、请求摘要、版本冲突 |
| 约束 | 409 DATA_CONFLICT | 记录脱敏原生错误号，不将SQL原文返回用户 |
| 死锁/序列化 | 409 TRANSACTION_CONFLICT | 事务回滚；客户端核对状态后按同一业务请求重试 |
| 连接失败 | 503 DATABASE_UNAVAILABLE | 提示稍后重试，不泄露服务器地址 |
| 超时 | 504 DATABASE_TIMEOUT | 核对结果，不盲目重付 |
| 事务失败 | 500 TRANSACTION_FAILED | 不能将未提交操作当成功 |
| 其他数据库/系统失败 | 500 DATABASE_ERROR/INTERNAL_ERROR | 日志request_id、业务角色、DB角色、过程、SQLSTATE、原生号、脱敏原因和位置 |

实际成功及失败响应与对应日志见[archive/stage2/application/v2/responses.json](../../archive/stage2/application/v2/responses.json)及[response-logs.txt](../../archive/stage2/application/v2/response-logs.txt)。未认证请求记录PUBLIC；数据库不可用导致无法解析身份时如实记录UNRESOLVED，不伪造角色。
