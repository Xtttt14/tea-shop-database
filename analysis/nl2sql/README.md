# 第 14 周 · 自然语言转 SQL 复现

[实验结论与逐题核对](../../result/stage4/nl2sql/README.md) ｜ [题目](questions.txt) ｜ [脱敏模式](schema_context.md) ｜ [初版](prompt_v1.txt) ｜ [优化版](prompt_v2.txt)

在仓库根目录使用 PowerShell。实测环境为 Windows、Python、pyodbc 5.3.0、ODBC Driver 18、SQL Server 2025 Express 本机实例 `.\SQLEXPRESS`。使用 Windows 身份验证，需要创建及删除自建数据库的权限。脚本不读取 webapp/.env，也不操作应用库。若缺少 Python 依赖，运行 `python -m pip install pyodbc==5.3.0`。

## 先复核已提交的 SQL，无需 API

打开 [comparison.html](../../result/stage4/nl2sql/comparison.html)，点击题号查看原始 SQL。逐条核对字段、关联键、筛选时间、聚合粒度、排序和只读性。确认后再传入 `--reviewed`。该开关是执行前的确认，不能替代人工审阅。

```powershell
$base = 'result/stage4/nl2sql'
$out = 'result/generated/week14'
New-Item -ItemType Directory -Force $out
foreach ($r in 'round1','round2') {
    python analysis/nl2sql/evaluate_sql.py "$base/$r" --reviewed --output "$out/$r.json"
    python analysis/nl2sql/evaluate_sql.py "$base/$r" --reviewed --empty-day --output "$out/$r-empty.json"
}
```

每次执行创建随机命名的测试库，载入 sql 下的 01-schema.sql、constraint.sql、02-seed.sql 和 [边界样本](fixture.sql)，结束时清理该库。边界样本用于查询，未模拟完整支付和库存流水。模型查询切换为只有七张表 SELECT 权限的无登录用户，禁止恢复管理员身份。单条查询限制 10 秒，最多读取 501 行，当前题目最多返回 12 行。脚本的关键字过滤仅作辅助。

主测试先核对 [独立参考 SQL](reference.sql) 和 [按题号保存的预期值](expected.json)，再按行列顺序比对模型输出。忽略别名与数值末尾零。控制台两列布尔值分别表示执行成功、与预期相同。追加测试只改变订单 7、8 的完成日，要求 Q05 返回完整日历。

## 重新调用 DeepSeek

首次使用将 .env.example 复制到同目录 .env，仅在本地填写 DEEPSEEK_API_KEY。已有文件请勿覆盖。也可使用同名环境变量，优先于文件。默认模型 deepseek-flash，可通过 DEEPSEEK_MODEL 指定。按 [DeepSeek 接口说明](https://api-docs.deepseek.com/zh-cn/) 调用 chat/completions，每轮一次独立请求，温度 0，关闭思考模式，JSON 对象输出，上限 8192 tokens。调用可能产生费用。请求正文只含模型参数、提示、题目和脱敏模式。每轮需使用新目录，模型再生成的内容可能不同。

```powershell
$run = 'result/generated/week14/new'
python analysis/nl2sql/generate_sql.py 1 "$run/round1"
# 先检查 Q01.sql 至 Q15.sql，再执行
python analysis/nl2sql/evaluate_sql.py "$run/round1" --reviewed
python analysis/nl2sql/evaluate_sql.py "$run/round1" --reviewed --empty-day
# 分析首轮，核对优化模板，再对相同问题生成第二轮
python analysis/nl2sql/generate_sql.py 2 "$run/round2"
# 第二轮也须逐条检查
python analysis/nl2sql/evaluate_sql.py "$run/round2" --reviewed
python analysis/nl2sql/evaluate_sql.py "$run/round2" --reviewed --empty-day
python analysis/nl2sql/report.py $run
```

每轮 raw.txt 保存完整回复正文，run.json 保存请求参数、模型及用量，Q01.sql 至 Q15.sql 是原文拆分。results.json 和 empty_day.json 分别保存主测试和追加测试。对照页脚本检查每条 SQL 与原回复一致。需要修改时另存副本并记录原因，保留原始证据。
