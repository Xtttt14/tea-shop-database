# 第 16 周 · 复现线性回归与原料补货建议

[实测报告](../../result/stage4/prediction/README.md) · [商品对照页](../../result/stage4/prediction/forecast.html) · [数据库展示查询](../../sql/stage4/inspect_predictions.sql)

在仓库根目录使用 PowerShell。依赖 Python 3.13、ODBC Driver 18、本机 SQL Server Express 与 Windows 身份验证。默认连接 `.\SQLEXPRESS` 中的 `TeaShopTest_W15_20261227`。新机器先按[第 15 周说明](../dataset/README.md)建库，脚本只允许 TeaShopTest_W15_ 前缀的库名。首次写入需要在 app 架构建表的权限。

## 环境

本机已在 analysis/prediction/.venv 安装依赖，可跳过下面的初始化步骤。新环境运行以下命令。

```powershell
python -m venv analysis/prediction/.venv
analysis/prediction/.venv/Scripts/python.exe -m pip install -r analysis/prediction/requirements.txt
```

## 重放

```powershell
$py = 'analysis/prediction/.venv/Scripts/python.exe'
# 仅使用提交的 CSV，核对模型输出、时间边界、缺失值与取整
& $py analysis/prediction/test_prediction.py -v
# 单次运行，写入一个新批次并输出 RunID
& $py analysis/prediction/train_predict.py
# 独立的验收流程。新增成功、模拟失败、再次成功三条记录
& $py analysis/prediction/verify.py
& $py analysis/prediction/report.py result/generated/week16
```

如果已有同版本的成功批次，verify.py 可追加 `--first 1` 复用编号 1 作为首次结果，只再执行两次。提交材料按此方式生成。两个数据库脚本可用 `--database TeaShopTest_W15_Replay01` 选择复现库。verify.py 默认将 CSV 与 checks.json 写入 result/generated/week16，使用 `--output` 可改目录。预测后可在 SSMS 选择实验库并执行 [inspect_predictions.sql](../../sql/stage4/inspect_predictions.sql)。该查询仅读取数据。

## 数据流与写回

```mermaid
flowchart TD
    A[app.FeatureDataset] --> B[校验 810 行、日期、划分、版本]
    B --> C[按商品生成滞后特征]
    C --> D[前 72 天拟合，后 18 天逐日评估]
    D --> E[app.prediction_test]
    D --> F[全历史重新拟合与次日预测]
    F --> G[app.prediction_result]
    G --> H[app.prediction_material]
    I[dbo.Recipe] --> H
    H --> J[app.restock_suggestion]
    K[库存与原料策略] --> J
```

- [train_predict.py](train_predict.py) 先执行[增量建表](../../sql/stage4/prediction.sql)，单独提交 app.prediction_run 中的 RUNNING 记录。输入来自数据库，按第 15 周 CSV 相同顺序和编码计算 SHA-256，要求与 quality.json 一致。版本不匹配、缺日、负销量或样本不足时停止。当前脚本固定重放第 15 周快照和 2026-12-28 日历，不会把历史预测自动标成今天。
- 通过校验后，读取、训练、写入和[按配方汇总](../../sql/stage4/suggest.sql)在同一可串行化事务中执行。明细与 SUCCESS 一起提交。发生异常时先回滚明细，再独立写入 FAILED 和原因。每次创建新 RunID，不覆盖旧记录。数据库连接或建表本身失败时，尚无可用运行表，错误由命令行报告。
- [verify.py](verify.py) 独立重算误差、取整和原料需求，比较两次成功记录，核对失败批次四张明细表为空，并检查库存前后值。[report.py](report.py) 用导出的数据生成单文件 HTML。
- 第 17 周可通过 RunID、ProductID 和 IngredientID 从商品追溯到补货依据。本周只计算建议，未创建补货单。
