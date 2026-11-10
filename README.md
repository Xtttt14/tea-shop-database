# 茶序奶茶店数据库应用 v1.0：第二阶段（第5—9周）

本次提交包含第五周ER与规则审查、第六周函数依赖/规范化/迁移回归、第7—9周可操作Web应用。技术栈为SQL Server + Flask + HTML/CSS/JavaScript + pyodbc。v1.0是阶段数据库版本，应用验收批次 v3 集中在 result/stage2/application/evidence；v2 等旧批次位于 archive。

## 1. 提交材料与要求对应

| 要求 | 提交位置 | 重点 |
| --- | --- | --- |
| 完整阶段报告 | [阶段报告](docs/stage2_report.md) | 第5—9周设计思路、实验过程与实验总结 |
| ER、依赖、异常、范式及分解 | [设计结果](result/stage2/design/README.md)、[20表规范化分析](result/stage2/design/normalization.md) | 原结构问题、无损连接、依赖保持、保留/拆分/合并理由 |
| 数据库迁移 | [migration.sql](sql/migration.sql)、[基线捕获](sql/week6-baseline.sql) | 结构、数据转换与装载、主外码及约束、归档和回滚 |
| 数据库测试 | [regression.sql](sql/regression.sql)、[应用对账](sql/app/regression-app.sql) | 数据关系、金额、销量、库存与权限 |
| Web及应用测试代码 | [webapp](webapp)、[tests](webapp/tests) | 登录、商品/库存/订单、角色界面、参数化查询和异常处理 |
| 结果目录 | [第二阶段结果总览](result/stage2/README.md) | 设计、迁移前后查询、角色流程、正确及出错结果 |
| 操作手册与复现 | 本页第4—6节、[详细手册](docs/application/manual.md) | 环境、安装、账号、角色操作、测试与日志 |
| 项目结构 | 本页第3节、[实际调用关系](docs/application/architecture.md) | 页面→HTTP→业务→DAO→数据库 |
| 分工说明 | [阶段分工](docs/stage2_team.md) | 第5—6周贡献登记、第7—9周建议安排 |
| AI log | [第二阶段AI使用记录](docs/stage2_ailog.md) | E-R图、关系修复和补充、前端Web构建；记录AI输出、人工修改依据与验证结论 |

## 2. 设计与功能范围

第五周v0.1基线为20表143列34外键；第六周分解兑换归属冗余后，活跃业务结构为20表141列32外键。应用增加6张app表后，dbo/app共26表175列41外键；archive/evidence归档与核验对象另计。

旧PointExchange重复保存MemberID、CouponID、MemberCouponID，存在非码依赖`MemberCouponID → MemberID,CouponID`。新PointExchangeEvent保存事件，会员及券规则从已有MemberCoupon取得；积分外码重接，旧表归档、旧名只读兼容。成交价、名称、地址等历史快照保留；计算列由数据库维护；库存/资产汇总由事务与流水对账维护。完整证明及逐表分析见报告与[规范化分析](result/stage2/design/normalization.md)。

Web覆盖非会员柜台、会员线上自提、会员柜台独立选择积分三条路径，以及待支付编辑、预留、模拟支付、制作耗料、交付发分、制作前取消退款、商品配方、入库、损耗/盘点和安全删除。仅开放无优惠、自提、整单、单渠道交易；钱包、券、配送、兑换及制作后异常退款保留数据库历史成果，未开放网页流程。所有支付均模拟。

## 3. 项目结构与调用关系

```text
tea-shop-database/
  README.md                       第二阶段总入口
  docs/
    stage2_report.md              第5—9周完整报告
    stage2_team.md                分工说明
    design/                       实体/联系、规则、问题与设计依据
    application/                  应用手册、接口、架构及库存权限设计
    diagrams/                     全部ER图、模型源与结构快照
  sql/
    week6-baseline.sql            迁移前基线
    migration.sql                 v0.1→v1.0迁移
    regression.sql                数据库回归
    app/                          应用增量、过程、权限与对账
    tools/verify-week6.ps1         迁移一键复现
  webapp/
    manage.py / serve.py           离线管理与Waitress入口
    tea_shop/                     HTTP、业务、权限、DAO及页面
    tests/                        集成、独立角色及浏览器测试
  result/
    stage2/                       第二阶段正式结果
      design/                     设计结果与规范化分析
      migration/evidence/         最终迁移SQL、日志与快照
      application/evidence/       当前75项测试、页面与部署核验
    generated/                    复跑输出（忽略，不覆盖正式证据）
  archive/
    stage1/                       第一阶段报告与实验结果
    stage2/                       旧迁移批次、应用版本与历史审查
```

```mermaid
flowchart LR
  UI[HTML与JavaScript] --> HTTP[routes 请求解析]
  HTTP --> SVC[queries/services/admin 业务层]
  SVC --> UOW[db 连接与事务]
  UOW --> DAO[repositories 参数化过程]
  DAO --> DB[(SQL Server)]
  SVC --> PAY[模拟支付适配器]
  HTTP -.失败反馈.-> ERR[统一异常与脱敏日志]
  UOW -.失败反馈.-> ERR
```

routes不直接连接数据库；查询经queries，写入经services/admin。每次业务事务共用一条连接，成功提交、异常回滚并释放。预留同步/释放、开始制作、库存调整使用数据库原子过程，耗用数量和操作者从受信任记录取得。文件职责及请求例子见[结构说明](docs/application/architecture.md)。

## 4. 运行环境与复现

需要Windows PowerShell、SQL Server 2019或更新版本（已有证据使用Express）、sqlcmd、ODBC Driver 18、Python（已有应用证据使用3.13）；浏览器测试需要本机Chrome或Edge。

### 4.1 独立复现数据库迁移

从仓库根目录执行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File sql/tools/verify-week6.ps1 -Server '.\SQLEXPRESS'
```

工具建立独立v0.1基线→旧测试及规则审查→COPY_ONLY/CHECKSUM备份与VERIFYONLY→还原新副本→捕获迁移前查询→失败恢复试验→迁移→回归及快照核对。同名数据库/目录拒绝覆盖，需管理连接建库、备份及还原权限。结果写入`result/generated/migration/<运行前缀>/`。

已有v0.1库须先备份并还原为新名称副本，再明确指定副本执行`week6-baseline.sql`、`migration.sql`、`regression.sql`。成功迁移不可重复运行；提交后恢复应另还原新库并切回连接。

### 4.2 从空环境安装Web应用

```powershell
cd webapp
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
$env:TEA_SERVER='.\SQLEXPRESS'
$env:TEA_TRUST_CERTIFICATE='yes'
.\.venv\Scripts\python.exe manage.py init --database TeaShopApp_MyRun
$env:TEA_DEMO_PASSWORD='Choose-A-Demo-Password!'
.\.venv\Scripts\python.exe manage.py seed --database TeaShopApp_MyRun
Remove-Item Env:TEA_DEMO_PASSWORD
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

在.env填写实例、`TEA_DATABASE=TeaShopApp_MyRun`、生成的持久`TEA_SECRET_KEY`及驱动/证书设置。init已依次安装原结构、样例、v1.0迁移/回归与当前app对象，不需重复迁移。

由DBA先准备SQL密码认证及contained database authentication，再配置五个独立受限连接：

```powershell
.\.venv\Scripts\python.exe manage.py provision --database TeaShopApp_MyRun
.\.venv\Scripts\python.exe serve.py
```

实例认证设置及服务重启前提见[详细手册](docs/application/manual.md)，provision不会自动替代这些准备。本机已有部署采用独立连接、关闭身份模拟。服务默认地址`http://127.0.0.1:5000`，不启用调试器。venv替代安装办法、旧应用升级及配置细节见详细手册。

## 5. 应用操作手册

全新安装密码为seed时设置的值；已有本机演示密码见[详细手册](docs/application/manual.md)。

| 角色/账号 | 完整操作顺序 | 权限差异 |
| --- | --- | --- |
| 游客/非会员 | 查看菜单→柜台由收银建单及收款→制作→取餐 | 无游客线上下单；不建立会员、不发分 |
| 会员member1/member2 | 登录→选择商品/杯数/糖温→提交→模拟付款→查看进度与积分；制作前可取消 | 只查本人订单及积分，不能操作他人订单或库存 |
| 收银cashier | 柜台点单→不关联或核验会员→独立确认积分意愿→确认现金→交付；制作前可取消退款 | 收款、交付；无制作、库存管理能力 |
| 制作maker | 制作工作台→开始制作→标记待取餐 | 按有效预留耗料；无入库/盘点/损耗、收退款权限 |
| 管理员manager | 建下架商品→配置配方→上架；建物料→入库→损耗/盘点→查看统计 | 显式具有管理、收银及制作能力；只能安全删除未使用对象 |

状态主线为`PENDING → PAID → MAKING → READY → COMPLETED`。提交即预留、制作才耗用、完成才发分。未付取消释放预留；已付制作前取消须成功等额同渠道退款；制作后拒绝顾客取消。历史订单不硬删。

原SQL中的骑手、库存管理员、DBA保留历史权限实验；本期库存管理由管理员承担，DBA用于离线维护，配送/骑手未开放Web入口。各角色流程、权限矩阵与截图见[应用结果](result/stage2/application/README.md)。

## 6. 测试、结果与验收

在webapp目录、具备独立建库和配置测试用户权限的环境运行：

```powershell
New-Item -ItemType Directory -Force ../result/generated/application | Out-Null
$env:TEA_TEST_INDEPENDENT='1'
.\.venv\Scripts\python.exe -m pytest tests -q --junitxml=../result/generated/application/pytest.xml
.\.venv\Scripts\python.exe tests/browser_flow.py
```

pytest建立并保留独立TeaShopTest新库；浏览器访问本机应用并产生模拟交易。复跑写入 result/generated/application，不覆盖正式证据；该目录已被 Git 忽略。首次运行前按上述命令创建输出目录。对账脚本`sql/app/regression-app.sql`须明确选择应用库执行。

| 已有验收 | 结果 | 证据 |
| --- | --- | --- |
| 第六周，2026-10-14 | 95项通过，数据、金额、销量、库存与权限保持 | [迁移前后对照](result/stage2/migration/README.md) |
| 当前应用，2026-10-21 | 75项，0失败/错误/跳过，含20项独立角色专项测试 | [pytest](result/stage2/application/evidence/pytest.xml)、[测试清单](result/stage2/application/evidence/test-manifest.json) |
| 页面及部署 | 三条购买、退款、管理、移动端；身份权限及对账通过 | [浏览器结果](result/stage2/application/evidence/browser/results.json)、[最终核验](result/stage2/application/evidence/final-check.json) |

按“ER/规范化→迁移前后查询→角色业务流程→正确与出错结果”验收。原始证据按批次保留，本次文档整理不代表新一轮运行。统一错误反馈含code/message/request_id；日志默认在被忽略的`webapp/logs/app.log`，不返回原始SQL/连接/堆栈。安全设计和测试解释见[阶段报告](docs/stage2_report.md)。

第一阶段另见[历史报告](archive/stage1/docs/stage1_report.md)及[第一阶段结果](archive/stage1/results)，不计入第5—9周新增成果。
