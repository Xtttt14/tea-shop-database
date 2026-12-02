# 茶序 v2.0 第三阶段复现

v2.0 基于原 SQL Server 与 Flask 项目。网页入口为 `http://127.0.0.1:5000`。游客浏览茶单，会员在线自提并查看积分。店长和店员都从首页右下方的「门店人员登录」进入，系统按账号权限打开经营概览、收银台或制作工作台。登录时使用已有课程演示账号。

## 安装与启动

从仓库根目录进入 `webapp`，按主 README 安装 Python 依赖并准备 SQL Server。用实际实例和驱动填写 `.env` 的 `TEA_SERVER`、`TEA_DRIVER`、`TEA_DATABASE`、`TEA_SECRET_KEY`。Windows 本机课程版可使用受限身份模拟 `TEA_DEV_IMPERSONATE=1`。独立受限用户的配置沿用应用手册。

新库执行：

```powershell
python manage.py init --database TeaShopApp_MyRun
$env:TEA_DEMO_PASSWORD = 'Choose-A-Demo-Password!'
python manage.py seed --database TeaShopApp_MyRun
Remove-Item Env:TEA_DEMO_PASSWORD
python serve.py
```

已有 v1.0 应用库，在目标库执行 `python manage.py stage3 --database TeaShopApp_实际库名`，再重启服务。升级命令先创建 COPY_ONLY/CHECKSUM 备份并校验，再在事务内创建扩展表、对象与种子数据，完成后写入 `app.Stage3Version`。重复升级明确拒绝。现有会员积分、历史售价、订单及店员分工从原库继承。商品、原料及流水使用现有序列追加。先检查新增编码、物料名是否与本库已有自定义数据重复。

| 顺序 | 文件 | 内容 |
|---|---|---|
| 1 | `schema.sql` | 分类、补货、库存审计、价格快照和店员授权审计 |
| 2 | `function.sql`、`procedure.sql` | 折扣、补货量和销量汇总函数，日期统计和库存调整 |
| 3 | `order_transaction.sql`、`restock_transaction.sql` | 耗料、交付、积分发放、补货确认 |
| 4 | `trigger.sql`、`catalog_seed.sql` | 库存审计、订单规则、分类和新品基础数据 |
| 5 | `sql/app/02-procedures.sql` | 由安装器根据 Python 注册表生成，供 Web 受限账号调用 |
| 6 | `window_query.sql`、`recursive_query.sql` | 分析与层级示例，验收时读取结果 |

## 业务验收

- **订单。** 会员或收银下单 → 计算折扣并保存实付、折扣率、明细单价和积分预估 → 预留 → 模拟付款 → 制作时调用共同耗料过程 → 出餐 → 收银确认交付。交付在同一数据库事务里核对金额、支付和耗料，更新状态、发积分并写流水。试验中的待交付订单可由数据库过程按需耗料。
- **订单取消。** 在「我的订单」或「门店订单」的列表和详情中选择「取消订单」，填写原因。会员可取消自己的线上单，柜台单由有收银权限的员工或代班店长办理。制作开始后关闭取消入口。未付款直接释放预留，已付款按原金额、原渠道模拟退款，成功后释放预留。待核对时从详情选择「核对退款结果」。退款失败时订单及预留保留，可以重新办理。取消时间、原因和退款结果可在详情查看。
- **补货。** 店长打开「补货单」，录入一到多种物料数量并保存。到货后确认入库，锁定单据，按原料编号依次更新库存、增加流水和审计，再标为已入库。重复确认返回已处理。原料页的「登记入库」创建并立即确认单行补货单。
- **权限。** 收银操作柜台订单、收款、退款和交付。制作操作队列、制作和出餐。店长可以勾选或撤销每个店员的这两项能力，保存即写入授权表和变更审计。演示店长保留收银与制作代班能力。
- **积分。** 会员参与时，每满一元商品实付发 1 分，向下取整。柜台积分以顾客本单意愿为准。交付才入账，重复完成无新增。普通会员商品满 60 元 95 折，当前积分达到 100 分的金卡会员满 60 元 9 折。

## 重放第 10—13 周

在仓库根目录运行下列命令。脚本创建新的 `TeaShopTest_V20_...` 数据库，保留它供复查，本次输出写入 `result/generated/stage3/`。提交版见 [SQL 验证记录](../../result/stage3/sql-verification.json)。

```powershell
python sql/stage3/verify.py
Set-Location webapp
$env:TEA_TEST_INDEPENDENT='0'
python -m pytest tests -q --junitxml=../result/generated/stage3/web-regression.xml
```

本地模式使用 SQL Server 的受限模拟身份。已设置独立数据库级密码认证的环境可使用默认模式 `TEA_TEST_INDEPENDENT=1`。

手工重放时在 **专用测试库** 打开 A、B 查询窗口，用 `SELECT @@SPID` 确认是两个会话。运行 `concurrency/setup.sql`（首次创建 P、Q 样本）。`verify.py` 的 `Lab.order`、`Lab.doc`、`Lab.reset` 分别展示待完成订单、待入库单和恢复基线 SQL。每轮使用新的单据与订单，保持 P=10、Q=8。将脚本中 `{p}`、`{q}`、`{order}`、`{doc}`、`{employee}` 替换成对应编号，按步骤执行。额外查询窗口运行 `observe.sql` 采集锁和等待。

| 场景 | 顺序与预期 |
|---|---|
| 同行写入 | `lock_A` A1 → `lock_B` B1 等待 → A2 提交。P=13，订单完成。换新单据重置后 A3 回滚，P=15，订单回到 READY。 |
| 脏读对照 | `isolation_A` A1 → `isolation_B` B1 读到 15 → A2，库存回 10。重置后 B2 加 READCOMMITTEDLOCK，等待 A2 后读 10。 |
| 不可重复读 | `repeat_A` A1 → `lock_B` B1 提交 → A2 读 15 → A3。重置，A4 → B1 等待 → A2 读 10 → A3，随后 B 完成。 |
| 死锁 | `deadlock_A` A1 → `deadlock_B` B1 → A2 等待 → B2。B 为低优先级，收到 1205。A3 提交后 P=11、Q=9，B 的 +7 回滚。 |
| 改进 | 还原 P/Q，准备含 P/Q 的订单及补货单。`ordered_A` A1 → `ordered_B` B1 等待 → A2。两个真实过程按编号同序更新，P=13、Q=9。 |
| 库存竞争 | 两个不同订单各买 P×6。`race_A` A1 和 `race_B` B1 并发执行。一单完成，一单库存不足，P=4。 |

死锁复现使用同一批库存行上的简化更新，复现后恢复这两行的现存量。改进、锁等待和库存竞争运行真实事务过程。每轮结束执行 `cleanup.sql`，确认两会话 `@@TRANCOUNT=0`。结果中记录实例版本、RCSI、会话号、等待资源、锁模式及错误。SQL Server 对已持有 U 锁的会话升级 X 锁时可能显示 CONVERT。

浏览器回归使用可写的独立演示副本。启动应用后运行 `python tests/browser_flow.py`。可以设置 `TEA_BROWSER_URL`、`TEA_DEMO_PASSWORD` 和 `TEA_BROWSER_OUTPUT` 指定测试环境。

交付报告见 [第三阶段报告](../../docs/stage3_report.md)，组内分工见 [分工表](../../docs/stage3_team.md)，AI 辅助过程见 [AI 记录](../../docs/stage3_ailog.md)。
