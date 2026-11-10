# 第7—9周应用：实现、运行和操作手册

技术栈为Flask、HTML/CSS/JavaScript、pyodbc、SQL Server和pytest。源代码位于[webapp](../../webapp)，[阶段设计与实现](../stage2_report.md)保留设计依据，本页记录实际实现与边界。

当前为预留与库存权限修复版v3：[字段必要性/原模型缺失原因/唯一来源](data-design.md)、[实际结构与调用图](architecture.md)、[接口输入处理输出](api.md)、[完整阶段报告](../stage2_report.md)、[AI记录](../stage2_ailog.md)、[统一分工说明](../stage2_team.md)、[审查闭合表](../../result/stage2/reviews.md)、[最终证据](../../result/stage2/application/evidence/README.md)。原审查及v2的55项结果保留历史状态；本次三项修复以v3测试、浏览器及部署记录为准，见[修复说明](inventory-security.md)。

dbo/app范围实际模型为26表175列41外键（20张既有业务表、6张app表，archive/evidence元数据另计）；[完整模型](../diagrams/full-er.mmd)、[增量ER图](../diagrams/application-er.svg)。新增字段总计34个，已移除账号的称呼/电话、可推导积分来源、重复订单时间和事件员工副本。

## 1. 已实现的业务

- 非会员柜台购买：不建立会员，现金收款、制作、交付，不计分。
- 会员线上自提：首次登录自动建会员、订单预留、模拟外部支付、制作、交付、完成积分入账。
- 会员柜台购买：顾客确认关联会员，本单是否计分单独选择；普通购买可不关联。
- 多商品订单及原料聚合；待支付明细编辑、版本冲突检查和价格快照；待支付取消、已付制作前全额退款；支付失败/待核对及核对恢复。
- 店员收银/制作能力分开；管理员商品配方维护、物料建立、原料入库、库存流水和经营统计。
- 管理员损耗LOSS、盘点ADJUST差额及原因同事务留流水；未引用下架商品/零库存无历史物料安全删除。历史订单不硬删。
- 服务端参数化SQL、窄过程授权、统一异常、CSRF、密码哈希、幂等请求、状态条件、并发库存锁和操作记录。

只支持无优惠、自提、整单、单渠道交易。钱包/券/配送/兑换和制作后商家异常退款留待后续；原有表、样例和实验不删除。已存在的历史订单只读。款项均模拟，不接入任何真实支付服务。

本期政策P1：商品实付每满1元1分；线上自动参加，柜台独立确认积分意愿。提交订单即预留，两渠道一致；制作开始才消耗现存。待支付预留由会员/收银主动取消，不存在自动超时任务。

## 2. 本机已运行的实例

- 地址：`http://127.0.0.1:5000`（本机监听）。
- 数据库：`TeaShopApp_20261014_MVP2`，从既有SQL重建v1.0后安装应用增量。
- 已有第六周证据数据库未改动。第一次安装的`TeaShopApp_20261014_MVP`因积分主键映射错误中止，保留用于诊断；修正后在MVP2新库成功安装，无覆盖重试。
- 本机Anaconda的venv引导失败，额外服务/浏览器依赖安装在被忽略的`webapp/.runtime/python`中；未修改系统包。`serve.py`会识别该本地目录。正常环境按下面的虚拟环境步骤即可。

仅用于虚构课程数据的演示账号：

| 账号 | 身份/权限 |
| --- | --- |
| member1 | 测试会员甲，MemberID=1 |
| member2 | 测试会员乙，MemberID=2 |
| cashier | 收银，可柜台建单、现金收退款、会员识别和交付 |
| maker | 制作，只看制作队列、开始制作和出餐 |
| manager | 经营管理员，显式具有管理、收银和制作能力 |

本机演示密码统一为`TeaShopDemo2026!`。这些是专门创建的虚构演示账号，不得用于真实业务或公网部署。数据库存储密码哈希。

## 3. 从空环境复现

需要Python（本次实测3.13）、SQL Server Express/SQL Server、Microsoft ODBC Driver 18以及能够建库/安装对象的离线管理连接。先通过数据库客户端验证SQL Server连接；实例地址按实际安装调整。

在项目根目录进入webapp并安装已验证依赖：

```powershell
cd webapp
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
```

若本机Anaconda的ensurepip导致第一步失败，采用已验证的备用路径，不需要修改系统包：

```powershell
python -m venv --without-pip .venv
python -m pip --python .venv/Scripts/python.exe install -r requirements-lock.txt
```

本轮已在不继承系统包的`.runtime/repro`干净虚拟环境中安装全量锁定依赖、建立新测试库并通过55项测试；见[reproduction.json](../../archive/stage2/application/v2/reproduction.json)。这是本机独立Python环境验证，不冒充另一台电脑或成员人工复现。

以下命令以已安装依赖的Python为准；虚拟环境用户可把`python`替换成`.\.venv\Scripts\python.exe`。如无需浏览器测试，可只安装requirements.txt和requirements-dev.txt。

管理连接安装全新数据库，名称必须以TeaShopApp_或TeaShopTest_开头。工具遇到同名库即停止，不删除或覆盖：

```powershell
$env:TEA_SERVER='.\SQLEXPRESS'
$env:TEA_TRUST_CERTIFICATE='yes'
python manage.py init --database TeaShopApp_MyRun
$env:TEA_DEMO_PASSWORD='Choose-A-Demo-Password!'
python manage.py seed --database TeaShopApp_MyRun
Remove-Item Env:TEA_DEMO_PASSWORD
```

安装顺序为原schema/constraint/seed/view/role → week6-baseline → migration → 第六周regression → app增量、序列、短时身份和过程/授权。精确结构/角色快照的历史回归在安装app之前运行；应用之后使用新的应用回归。`sql/app/02-procedures.sql`由静态repository及db_security生成并保留审阅副本，运行时只调用预安装过程。

升级旧应用副本使用`python manage.py upgrade --database <TeaShopApp_名称>`，先完整备份/VERIFYONLY并核对副本一致，再删除重复字段和记录版本。已有未绑定旧账号须先完成建档，旧副本矛盾会拒绝迁移；不自动覆盖。新安装无需再执行upgrade。仅刷新生成过程使用`python manage.py refresh --database <名称>`。

复制`.env.example`为`.env`，填写数据库名、服务器、驱动、证书设置；生成至少32字符的持久会话密钥，不把真实配置提交Git：

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

在.env中填写`TEA_DATABASE=TeaShopApp_MyRun`及生成的`TEA_SECRET_KEY`。

本机当前运行五个独立数据库级受限用户，`TEA_DEV_IMPERSONATE=0`，分别配置`TEA_CONNECTION_AUTH/MEMBER/CASHIER/MAKER/MANAGER`。每个连接验证USER_NAME为对应tea_app_*，无db_owner/sysadmin权限，直接会员表读取被拒绝。随机密码仅保存在被Git忽略的本地.env中，不打印。当前身份与拒绝检查见[independent-connections.json](../../archive/stage2/application/v2/independent-connections.json)。

新环境由DBA先确认实例接受SQL密码认证且启用contained database authentication，然后执行`python manage.py provision --database <名称>`。若contained开关未启用，获得明确授权后才可加`--enable-contained`；若实例仅Windows认证，需另行授权切换混合模式并重启SQL Server，工具不会自动执行这两步。本机上述变更已获用户明确授权并完成；[微软认证模式说明](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/change-server-authentication-mode?view=sql-server-ver17)。

仅在未配置独立连接的本地实验环境，可以明确设置`TEA_DEV_IMPERSONATE=1`，使用受信任Windows连接后立即EXECUTE AS USER；这是受限身份模拟，需要高信任管理连接，不能将它称为独立低权限登录。部署时使用独立连接、HTTPS及`TEA_COOKIE_SECURE=1`。

所有业务数据库调用仍须使用认证服务签发的短时凭据，数据库复核账号、角色、归属和状态；会员查询没有all开关。该短时凭据不返回浏览器或写日志。

启动服务：

```powershell
python serve.py
```

服务由Waitress运行，不启用Flask调试器。关闭终端或按Ctrl+C停止；重新执行可启动。默认只监听127.0.0.1:5000。

## 4. 各角色操作

### 顾客

1. 未登录可查看菜单。非会员到柜台购买，由收银办理，不支持游客线上下单。
2. 新顾客选择“会员/员工登录 → 新顾客建档”，设置凭据；首次登录成功后才创建Member。已有电话不可自动认领；存量会员请通过受控门店核验绑定，本期未开放自助绑定/短信服务。
3. 会员登录后选择商品、杯数、糖度温度，提交自提订单。系统预留原料；详情显示待支付。
4. 点击“模拟付款”；成功后待制作。未制作前可整单取消，已付取消会生成全额同渠道退款记录并释放预留。
5. “我的订单”查看进度；“我的积分”查看完成后累计的积分。

### 收银

1. 登录cashier，柜台点单。非会员选择“不关联会员”；已有会员精确查找会员号或联系方式，核验并确认关联。本单累计积分必须另选同意/不同意。
2. 提交后点击“确认收到现金”，这代表模拟人工确认实际收款的操作。
3. 顾客取餐时，在门店订单核对订单和全部饮品，再“确认顾客已取餐”。此时订单完成，符合资格才发积分。
4. 在门店订单办理制作前取消、现金退款或待支付遗留订单取消。支付待核对先核对结果，不能盲目重付。

### 制作

1. 登录maker，进入“制作工作台”。
2. 点击“开始制作”，系统将订单预留转耗用并写库存流水。
3. 制作完成后标为待取餐；交付由收银确认。制作员无资产查询/现金收款/入库权限。

### 管理员

1. 商品先下架新增，配置每杯物料和耗用量，再上架。
2. 改名改价不修改已有明细成交快照；有效预留订单引用该SKU时不能改配方。
3. 新增物料时零库存，随后“登记入库”同时更新库存和写流水；“登记损耗/盘点”保存LOSS或ADJUST差额和原因，不能低于预留；没有直接覆盖预留数量入口。
4. 经营概览沿用已完成订单统计，包含原有历史业务；不能将累计实收误认为本轮新增交易额。
5. 商品编辑中的“安全删除未使用商品”仅允许已下架、无订单/活动引用记录；库存表“安全删除”仅允许零库存、无配方/预留/流水物料。历史或已使用对象只能保留。

## 5. 分层与请求示例

| 层 | 主要文件 |
| --- | --- |
| 页面与HTTP | tea_shop/templates/index.html、static/css/app.css、static/js/app.js、routes.py |
| 业务 | queries.py、services.py、admin.py、security.py、gateway.py |
| 数据访问 | repositories.py、db.py |
| 数据库 | 原sql脚本、sql/app/01-schema.sql、02-procedures.sql、regression-app.sql |

查询例：我的订单 → GET /api/orders → queries.orders → DAO → 订单过程从已签发身份导出MemberID → SQL Server → 统一JSON → 页面。

修改例：开始制作 → POST /api/staff/orders/{id}/start → MAKE能力检查 → 订单锁及状态判断 → 同连接耗料/流水/预留状态/订单状态/事件/幂等结果 → 一次commit → 页面反馈。

每个业务事务共用一条连接，异常rollback并显式close。所有用户值参数绑定；运行账号只获必要过程EXECUTE，无业务表直接修改权。预留同步/释放、制作耗料、管理员入库/损耗/盘点均通过原子过程维护汇总及明细/流水；旧单边写入过程已删除。行级归属由受信任后端核对，数据库连接不是每位Web顾客身份，不宣称实现了独立数据库用户行级隔离。

## 6. 测试与日志

```powershell
$env:TEA_TEST_INDEPENDENT='1'
New-Item -ItemType Directory -Force ../result/generated/application | Out-Null
python -m pytest tests -q --junitxml=../result/generated/application/pytest.xml
python tests/browser_flow.py
```

pytest每轮建立新的TeaShopTest_<时间>_<随机值>库，保留用于复查。需要可建库的测试连接，不对真实应用库或证据库运行故障注入。浏览器测试使用独立无头Chrome，只访问本机演示实例，会产生真实模拟订单；默认使用本页演示密码，可通过TEA_DEMO_PASSWORD覆盖，通过TEA_BROWSER指定Chrome/Edge路径。

数据库只读对账：

```powershell
sqlcmd -S '.\SQLEXPRESS' -E -C -b -d TeaShopApp_MyRun -i ../sql/app/regression-app.sql
```

结果入口：[实际测试与截图](../../result/stage2/application/README.md)。测试覆盖真实HTTP到SQL Server、三条购买路径、支付退款及核对、幂等、并发、回滚、权限、参数及历史价格快照。

日志默认在被忽略的`webapp/logs/app.log`，可用TEA_LOG_PATH修改。请求响应含request_id；日志含时间、账号、业务角色和数据库角色、操作、错误码、SQL操作名/SQLSTATE、原生错误号、脱敏原因和调用位置。事务冲突/失败、超时、连接失败与约束冲突分开。页面无原始SQL/连接/堆栈；日志不保存密码、连接字符串、原始SQL参数或手机号。成功操作另在app.OperationEvent中与业务同事务保存。

## 7. AI辅助与人工边界

用户指定技术栈、角色和“以已有设计为基础”的范围并授权实施。代码、界面、应用增量及自动化测试由AI工具辅助生成和执行；工具验证记录保存在结果目录。首次安装主键映射错误及浏览器模板错误均已修正，失败副本/诊断记录保留。不把自动化验收改写为组员人工验收，不编造新周次个人分工；第六周报告、AI记录、分工保持原范围。

标准验收显式设置`TEA_TEST_INDEPENDENT=1`；未设置时也默认独立连接，配置不满足即失败，不自动退回身份模拟。仅本地实验可显式设置`TEA_TEST_INDEPENDENT=0`，该模式会跳过要求真实独立连接的专项用例，不作为最终权限验收。pytest与浏览器新证据写入v3，保留v2历史结果。
