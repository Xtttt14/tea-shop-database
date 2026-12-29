# 茶序奶茶店数据库应用

**v3.0 · 数据库数据调用与补货应用**。在 SQL Server、Flask 和原生 HTML/CSS/JavaScript 网站基础上，新增自然语言查询实验和预测驱动的补货事务。预测与补货通过独立实验库的 Python 和 SQL 脚本演示。原网站保留模拟支付、会员、店长和店员操作。

[四阶段文档总览](docs/README.md) · [实验结果](result/README.md) · [课堂展示](result/stage4/demo.html) · [第四阶段报告](docs/stage4/report.md) · [课程总结](docs/reflections)

## v3.0 复现入口

解压完整项目后，从根目录使用 PowerShell。环境为 Windows、Python 3.13、SQL Server Express（实测 2025）、ODBC Driver 18 和有建库权限的 Windows 账号。数据库服务使用本机命名实例 `.\SQLEXPRESS`。展示页面可直接在浏览器离线打开，用方向键切换。

1. [第 14 周](analysis/nl2sql/README.md)整理脱敏模式与题目，生成、审阅、执行并对照两轮 SQL。重放已有查询不需要 API 密钥。重新生成时仅在本地配置 DeepSeek。
2. [第 15 周](analysis/dataset/README.md)构造交易并导出 CSV → [第 16 周](analysis/prediction/README.md)按商品训练与预测写回 → [第 17 周](result/stage4/restock/README.md)选择有效批次、事务入库、验证反馈。见[代码结构图与两条流程](docs/stage4/report.md)。

```powershell
python -m venv analysis/prediction/.venv
$py = 'analysis/prediction/.venv/Scripts/python.exe'
& $py -m pip install -r analysis/prediction/requirements.txt
& $py analysis/replay.py
```

已配置环境可跳过创建和安装。重放脚本在新临时库执行第 15—17 周，结束后清理本次创建的库，结果写入 result/generated 下的独立目录。初次安装依赖以外不需要外部 API。已入库的实验库请使用 [只读追溯查询](sql/stage4/inspect_restock.sql)；需要保留新库时按各周说明逐步执行。

## 第 1—17 周交付索引

| 周次 | 交付内容 | 位置 |
| --- | --- | --- |
| 1 | 需求、业务流程、角色与项目范围 | [需求说明](docs/stage1/business.md)、[第一阶段报告](docs/stage1/report.md) |
| 2 | 20 张关系表、键与约束、每表 2—3 条关联样例 | [数据字典](docs/stage1/data-dictionary.md)、[样例脚本](sql/week2-samples.sql)、[样例结果](result/stage1/week2-samples.txt) |
| 3 | 建库、DDL、初始数据和商品、库存、订单 CRUD | [建表](sql/01-schema.sql)、[种子](sql/02-seed.sql)、[CRUD](sql/crud.sql) |
| 4 | 查询、视图、完整性、最小权限与负例 | [查询](sql/query.sql)、[视图](sql/view.sql)、[权限与反例](sql/test.sql)、[第一阶段结果](result/stage1) |
| 5 | 可编辑 ER 图、键、联系基数、参与约束及问题清单 | [设计结果](docs/stage2/design/overview.md)、[关系与规则](docs/stage2/design/README.md) |
| 6 | 函数依赖、异常、3NF 分解、备份还原、迁移与回归 | [规范化](docs/stage2/normalization.md)、[95 项回归](result/stage2/migration/README.md) |
| 7—9 | 分层 Web、CRUD、角色界面、事务、正确与错误测试 | [阶段报告](docs/stage2/report.md)、[第二阶段结果](result/stage2/README.md) |
| 10 | 销量统计与库存过程、函数、数据库折扣与成交快照 | [第三阶段报告](docs/stage3/report.md#第-10-周-数据库编程)、[SQL 实测](result/stage3/sql-verification.json) |
| 11 | 库存审计与订单完成触发器、排名、累计、移动平均 | [窗口函数](sql/stage3/window_query.sql)、[触发器](sql/stage3/trigger.sql) |
| 12 | 递归层级查询、订单和补货事务、回滚与重复操作 | [递归查询](sql/stage3/recursive_query.sql)、[第三阶段报告](docs/stage3/report.md#第-12-周-层级与业务事务) |
| 13 | 两会话锁等待、隔离级别、死锁、统一加锁顺序与库存竞争 | [重放说明](sql/stage3/README.md#重放第-1013-周)、[第三阶段结果](result/stage3/README.md) |
| 14 | DeepSeek 自然语言转 SQL、两轮执行与结果核对 | [复现说明](analysis/nl2sql/README.md)、[实验分析](result/stage4/nl2sql/README.md)、[逐题对照](result/stage4/nl2sql/comparison.html) |
| 15 | 90 天合成订单、商品日销量及时间划分 | [生成与复现](analysis/dataset/README.md)、[数据说明](result/stage4/dataset/README.md)、[质量检查](result/stage4/dataset/quality.json) |
| 16 | 按商品线性回归、次日预测写回及原料建议 | [复现与结构图](analysis/prediction/README.md)、[实测报告](result/stage4/prediction/README.md)、[交互图表](result/stage4/prediction/forecast.html) |
| 17 | 预测驱动补货、回滚反馈与并发去重 | [补货事务](sql/stage4/restock_transaction.sql)、[实测证据](result/stage4/restock/README.md)、[阶段报告](docs/stage4/report.md) |

[阶段报告、分工与AI使用记录](docs/README.md)

Git 中第一阶段 v0.1 对应提交 `006c32d`，第二阶段 v1.0 对应提交 `e11dad1`。需要复现历史 Web 版本时，在独立检出目录中使用对应提交内的运行说明。

## 打开网站

本机已有配置时，在 [webapp](webapp) 双击 **打开网站.cmd**。服务默认地址为 [http://127.0.0.1:5000](http://127.0.0.1:5000)。

首次安装需要 Windows PowerShell、SQL Server、ODBC Driver、Python 和用于独立 SQL 复现的 sqlcmd。当前完整验收使用 SQL Server 2022。进入仓库中的 webapp 目录后执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

在 `.env` 中设置实际实例、驱动、库名和刚生成的 `TEA_SECRET_KEY`。例如默认实例使用 `TEA_SERVER=localhost`，仅安装了 ODBC Driver 17 时填写 `TEA_DRIVER=ODBC Driver 17 for SQL Server`。下面以新库 `TeaShopApp_Course` 为例：

```powershell
.\.venv\Scripts\python.exe manage.py init --database TeaShopApp_Course
$env:TEA_DEMO_PASSWORD='Choose-A-Demo-Password!'
.\.venv\Scripts\python.exe manage.py seed --database TeaShopApp_Course
Remove-Item Env:TEA_DEMO_PASSWORD
.\.venv\Scripts\python.exe serve.py
```

演示账号为 `member1`、`member2`、`cashier`、`maker` 和 `manager`，密码为初始化时设置的值。默认本机模式使用受限数据库身份模拟。独立账号配置、已有数据库升级和页面操作见[第三阶段运行说明](sql/stage3/README.md)。

## 验收复现

从仓库根目录执行。如果使用命名实例，将 `localhost` 换成实例名。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File sql/tools/verify.ps1 -Server localhost
powershell -NoProfile -ExecutionPolicy Bypass -File sql/tools/verify-week6.ps1 -Server localhost
.\webapp\.venv\Scripts\python.exe sql/stage3/verify.py
Set-Location webapp
$env:TEA_TEST_INDEPENDENT='0'
.\.venv\Scripts\python.exe -m pytest tests -q --junitxml=../result/generated/application/pytest.xml
```

复现脚本会创建独立测试库，输出放在 `result/generated/`。浏览器脚本 `tests/browser_flow.py` 对指定应用执行演示交易，请将 `TEA_BROWSER_URL` 配置为使用独立测试库的网站。正式交付证据见[结果总览](result/README.md)。

## 目录

- [docs](docs/README.md) 按阶段保存报告、分工、AI使用记录、数据字典、设计图源和应用手册，个人总结集中在[课程总结](docs/reflections)。
- [result](result/README.md) 按阶段保存验收证据、数据和展示材料。第二阶段的早期批次见[历史记录](result/stage2/history/README.md)。
- [analysis](analysis) 保存第四阶段自然语言查询、数据构造和销量预测脚本。
- [sql](sql) 保存基础库、查询、迁移、应用、[第三阶段程序对象与并发实验](sql/stage3)及[第四阶段 SQL](sql/stage4)。
- [webapp](webapp) 保存服务入口、应用、前端和测试。
