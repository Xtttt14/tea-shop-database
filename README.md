# 茶序奶茶店数据库课程作业（v0.1）

## 项目范围与业务流程

本项目将单门店奶茶经营转化为SQL Server关系数据库，覆盖柜台销售、自营线上商城订单、自提/配送、商品配方、库存、会员积分、优惠券和充值储值。只保存经营所需资料，全部样例姓名、联系方式、地址和支付编号均为虚构。真实商城界面、支付接口、GPS、多门店和自动采购不在本阶段范围。

业务主线：选择商品→创建订单及明细→按配方预留原料→付款→开始制作并耗料→自提或配送→完成订单并发积分。顾客只能在制作前主动取消；已支付取消记录退款并释放预留。店长异常退款与顾客主动取消分开演示。充值不计饮品销售收入。

## 角色与最小授权

| 数据库角色 | 业务岗位 | 授权范围 |
| --- | --- | --- |
| tea_customer | 顾客/会员 | 菜单、本人订单、本人余额与积分视图 |
| tea_cashier | 收银员 | 菜单、订单摘要、订单详情 |
| tea_maker | 制作员 | 制作队列，不含会员资金和配送地址 |
| tea_manager | 店长 | 经营统计、订单详情、库存概览；商品及优惠维护 |
| tea_rider | 骑手 | 本人分配的配送任务视图 |
| tea_stock | 库存管理员 | 原料、库存状态、库存流水 |
| tea_dba | 数据库管理员 | 结构查看、建表建视图、dbo结构维护、数据库用户与角色维护 |

角色实验使用9个WITHOUT LOGIN演示用户。顾客与骑手按`demo_customer_<会员ID>`、`demo_rider_<员工ID>`命名映射到受限视图；普通用户没有修改身份或读取相应基表的权限。DBA是高信任技术角色，不能分配给经营员工。多表资金和库存写入由课程管理连接演示，未开放任意余额修改。此权限实验不是生产应用身份认证系统。

## 提交文件

| 文件/目录 | 作业内容 |
| --- | --- |
| [docs/business.md](docs/business.md) | 第1周：业务流程、角色职能、数据边界 |
| [docs/data-dictionary.md](docs/data-dictionary.md) | 第2周：20表关系模式、字段域、码与样例 |
| [docs/stage-report.md](docs/stage-report.md) | 阶段报告：设计、实验、结果解释与总结 |
| [docs/ai_log.md](docs/ai_log.md) | ai_log：两段提示词、AI建议、人工输入和验证结论 |
| [docs/team.md](docs/team.md) | 组内分工和贡献分工 |
| sql/ | 建库建表、样例、CRUD、查询、视图、约束、授权及验证 |
| [result/README.md](result/README.md) | 结果目录索引：实际日志、双空库验证及截图 |
| sql/tools/ | 作业复现与结果截图工具 |

## 环境与一键复现

SQL Server 2019或更新版本（已使用SQL Server Express）、SSMS或sqlcmd、Windows PowerShell。脚本为T-SQL，使用GO，不能在MySQL运行。执行者需要创建课程数据库、对象及测试用户的权限。自动截图使用本机已安装的Chrome或Edge，无需下载浏览器。

从本项目根目录运行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File sql/tools/verify.ps1 -Server '.\SQLEXPRESS' -FinalizeSubmission
```

该命令创建两个新的`TeaShopVerify_<时间>_A/B`数据库，并依次执行全部SQL。遇到同名数据库停止，不清空或删除已有数据库。结果存入`result/runs/<前缀>/`。全部SQL通过后，浏览器对原始SQL日志页面生成真实PNG截图；截图来源标注为本地结果页面，不伪装成SSMS截图。数据库和主SQL脚本均保留。

只需验证SQL而不截图时，省略`-FinalizeSubmission`。截图失败后无需再次建库，可对已通过的运行目录单独执行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File sql/tools/export-results.ps1 -RunDirectory 'result/runs/<实际前缀>'
```

验收依据：每个SQL进程退出码0；`A-test.txt`和`B-test.txt`末尾为ALL TESTS PASSED；`manifest.json`为PASSED；两个库的初始快照相同，且每库演示前后快照相同；截图阶段另有`submission.json`及PNG文件。不能只凭一张截图判断成功。

## 手动执行顺序

| 顺序 | 脚本 | 内容 |
| --- | --- | --- |
| 1 | 00-create.sql | 创建不存在的TeaShopCourse数据库 |
| 2 | 01-schema.sql | 20张表、主码、外码、唯一性及默认值 |
| 3 | constraint.sql | CHECK约束；合法数据与DEFAULT成功；6项非法数据失败，演示回滚 |
| 4 | 02-seed.sql | 按依赖关系装载固定时间的样例 |
| 5 | view.sql | 创建10个视图，查询统计视图并断言结果 |
| 6 | role.sql | 7类角色、9个演示用户、正常操作、身份隔离及6项越权失败 |
| 7 | crud.sql | 商品、库存、订单及明细完整增查改删，前后输出并回滚 |
| 8 | services.sql | 充值、用券、余额支付、配送、积分和店长异常退款 |
| 9 | cancellation.sql | 制作前取消释放、制作中拒绝顾客取消 |
| 10 | query.sql | 11组业务查询，JOIN、聚合、HAVING、标量及相关子查询 |
| 11 | test.sql | 汇总对账、21项非法写入及角色复核 |

`inspect.sql`和`snapshot.sql`由复现工具额外调用，分别输出对象/数据概览和结构、权限、全表数据签名。

手动运行示例：

```powershell
sqlcmd -S '.\SQLEXPRESS' -E -C -b -f 65001 -i sql/00-create.sql
sqlcmd -S '.\SQLEXPRESS' -E -C -b -f 65001 -i sql/01-schema.sql
```

继续按表中顺序运行。结构和装载脚本只面向空库，不在已有同版本库重复建表。SSMS可打开每次运行生成的`A-*.sql`，其中USE已替换为对应验证库；不要只切换工具栏数据库却保留脚本里的旧USE语句。inspect/snapshot没有USE，需要选择正确数据库。

## 样例结果与现场演示

20张表、10个视图、7类角色。样例为6单7杯，商品原额100元、优惠4.80元、配送费9元、实收104.20元。会员甲余额88元、积分45；会员乙余额0元、积分24。茶汤8600毫升、牛奶9050毫升、杯具993套，当前预留为0。

现场建议依次展示：对象概览→CRUD前后结果→订单多表连接→销量HAVING筛选→统计视图→约束正反例→店长/制作员权限对比→顾客/骑手本人数据视图→双空库结果。详细设计和解释见阶段报告。
