# 第 15 周 · 构造和复现商品每日销量

[数据说明和交付文件](../../result/stage4/dataset/README.md) · [质量报告](../../result/stage4/dataset/quality.json)

在仓库根目录运行以下 PowerShell 命令。实测 Windows、Python 3.13.9、pyodbc 5.3.0、SQL Server 2025 Express。本地默认实例为 `.\SQLEXPRESS`，使用 Windows 身份验证、ODBC Driver 18 和本机证书信任。脚本不读取网站 .env。Python 依赖沿用 Web 项目，缺失时执行 `python -m pip install -r webapp/requirements.txt`。

## 直接检查交付数据

```powershell
python analysis/dataset/test_dataset.py -v
```

不连接数据库。校验 6 个 CSV 的文件摘要、训练集与测试集拼接结果、固定种子重放、销量及原料日结。另构造漏零、错误销量和错划日期三个反例，检查验证程序能否拒绝。

## 已有实验库时重新导出

以下命令用于尚未执行第 17 周收货的实验库。原库 `TeaShopTest_W15_20261227` 已收货，期末库存已改变。请使用下方全新副本或根目录的 analysis/replay.py。默认输出到 Git 忽略的 result/generated/week15，重跑会替换该目录中的同名导出文件。

```powershell
python analysis/dataset/export_dataset.py
```

## 从零生成独立副本

需要创建本地测试库的权限。下例使用新的数据库名，已存在时安装程序拒绝覆盖。每次成功建库后会保留数据库，供后续实验使用。

```powershell
$db = 'TeaShopTest_W15_Replay01'
python analysis/dataset/generate_history.py --database $db
python analysis/dataset/export_dataset.py --database $db --output result/generated/week15-replay
```

1. [生成程序](generate_history.py) 调用 [manage.init](../../webapp/manage.py)，复用原项目迁移、第三阶段菜单、配方和触发器。该安装程序会按项目原流程重新生成 sql/app/02-procedures.sql。种子订单的完成日是 9 月 9 日，位于实验范围之外。
2. [历史入库脚本](../../sql/stage4/load_history.sql) 接收 Python 传入的日历与订单 JSON。按单写入明细、现金支付、已消耗预留和库存变动，完成订单走 READY 到 COMPLETED 的状态转换。取消订单保留明细，不收款、不耗料。按天记录 9 种原料的期初、入库、耗用和期末量。
3. [数据集视图](../../sql/stage4/feature_dataset.sql) 先按完成日与商品聚合订单，再左连接完整日期与在售商品组合。库存仅用于检查配方原料覆盖，原料明细不直接连接销量汇总，避免一杯按多种原料重复计数。
4. [导出与校验](export_dataset.py) 在同一读事务内读取数据。以订单明细重新计算杯数，以配方重新计算原料消耗，核对库存变动及最终余额。导出后回读并计算 SHA-256。复跑时比较 quality.json 的 sha256 对象，数据库名可不同。

## 第 16 周读取入口

```sql
USE TeaShopTest_W15_20261227;
SELECT * FROM app.FeatureDataset WHERE Split='train' ORDER BY ProductID, SalesDate;
SELECT * FROM app.FeatureDataset WHERE Split='test' ORDER BY ProductID, SalesDate;
SELECT * FROM app.DailyStock WHERE StockDate='20261227' ORDER BY IngredientID;
```

视图反映库中当前订单与在售范围。开始变更商品、库存或补货前，保留原始快照，并用完整 CSV 的 SHA-256 标记数据版本。导出程序按第 15 周期末余额校验，后续入库会改变该余额。
