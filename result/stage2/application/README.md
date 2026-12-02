# 应用完整流程、角色权限与测试结果

当前验收批次为2026-10-21的[应用v3](evidence/README.md)。页面使用虚构课程数据和模拟支付。以下流程、截图及结果来自已有运行，本次整理未新增交易或重跑测试。

## 1. 业务完整流程

| 场景 | 页面操作及角色衔接 | 数据结果与证据 |
| --- | --- | --- |
| 非会员柜台 | 收银选“不关联会员”→建单→现金收款；制作员开始/出餐；收银交付 | MemberID为空、完成不发分；浏览器nonmember counter completed |
| 会员线上自提 | 会员登录→菜单选商品→建单→模拟付款；制作→交付；会员查积分 | 本人ONLINE订单，完成后一次EARN；member online completed |
| 会员柜台 | 收银核验会员→独立选择是否积分→建单/现金；制作→交付 | opt-out完成不发分；member counter opt-out completed；opt-in另见集成测试 |
| 制作前取消退款 | 会员本人或收银办理；未付直接取消，已付先退款成功再释放 | 退款同原支付、同渠道、等额；paid cancellation refunded |
| 待支付编辑/支付异常 | 会员或收银改明细；检查版本并同步预留；失败/待核对先核对后继续 | 不覆盖他人新版本，不重复付款/预留；由集成测试覆盖 |
| 商品配方与库存 | 管理员下架建商品→配方→上架；建立物料→入库→损耗/盘点 | 汇总/流水同事务，不低于Reserved；页面与测试均覆盖 |
| 安全删除 | 管理员删除未使用下架商品/零库存无历史物料 | 有历史引用者拒绝，历史订单不硬删；页面与测试均覆盖 |

订单状态：PENDING→PAID→MAKING→READY→COMPLETED。下单预留，制作消耗现存并写SALE流水，完成才发分。CANCELLED与退款分支须检查支付及制作状态；制作后拒绝顾客取消。

详细操作、账号、安装及启动见[应用手册](../../../docs/application/manual.md)，输入/输出及校验见[接口合同](../../../docs/application/api.md)。浏览器步骤的实际订单编号见[results.json](evidence/browser/results.json)，不用示例编号代替真实运行记录。

## 2. 角色权限差异

| 角色 | 本人订单/积分 | 柜台收款/交付 | 制作 | 商品/库存管理 |
| --- | --- | --- | --- | --- |
| 游客/非会员 | 无账号订单入口，柜台由收银办理 | 否 | 否 | 否 |
| 会员 | 仅本人 | 否 | 否 | 否 |
| 收银 | 按门店订单业务授权；不开放会员资金账本 | 是 | 否 | 否 |
| 制作 | 仅制作队列及必要明细 | 否 | 是 | 否，不得写INBOUND/LOSS/ADJUST |
| 管理员 | 按管理及业务授权 | 是，显式CASHIER | 是，显式MAKE | 是，MANAGE |

数据库auth连接签发短时身份，不是业务角色；member/cashier/maker/manager各连接接受数据库能力、账号启用、归属和状态复核。[final-check.json](evidence/final-check.json)保留五个实际身份、非db_owner、四原子动作授权、旧过程不存在、越权拒绝和对账结果。

原数据库还定义骑手、库存管理员和DBA：骑手/配送留在历史SQL实验，Web未开放；本期库存由管理员承担；DBA走离线安装/维护。钱包、优惠、配送、兑换、制作后异常退款不在当前网页闭环中，不能用历史SQL结果冒充网页已支持。

## 3. 页面流程截图

### 菜单与下单

![菜单](evidence/browser/01-menu.png)

### 订单与角色交接

![订单](evidence/browser/02-orders.png)

### 制作前取消退款

![取消退款](evidence/browser/03-cancel-refund.png)

### 会员积分

![会员积分](evidence/browser/04-member-points.png)

### 管理员商品配方

![商品配方](evidence/browser/05-product-recipe.png)

### 库存与损耗/盘点

![库存](evidence/browser/06-stock.png)

![损耗盘点](evidence/browser/08-adjustment.png)

[移动端菜单截图](evidence/browser/07-mobile-menu.png)另附。截图辅助展示界面，事务及越权结果应结合下面的测试报告和数据核验判断。

## 4. 正确与出错测试结果

当前[pytest.xml](evidence/pytest.xml)：**75项，0失败、0错误、0跳过**。[test-manifest](evidence/test-manifest.json)记录真实独立SQL Server测试库、连接模式、版本与Python源码哈希；[delivery-manifest](evidence/delivery-manifest.json)记录本批次来源。新增20项独立角色专项与原55项共同通过。

| 类型 | 正确输入/操作 | 出错输入/故障与预期行为 | 实际证据入口 |
| --- | --- | --- | --- |
| 认证/会话 | 合法登录、首次认证建会员、重新登录 | CSRF缺失、电话冒领、停用员工、注入式登录输入被拒绝 | [交易与安全测试](../../../webapp/tests/test_flows.py) |
| 角色/归属 | 会员本人订单，授权员工动作 | 他人订单、错角色、未签发身份、不可换人映射、非法状态拒绝 | [v2专项测试](../../../webapp/tests/test_v2.py)及当前pytest |
| 预留 | 按已保存明细同步，多次同步不累加 | 非PENDING、他人/柜台订单、越权和旧单边过程拒绝；中途失败完整回滚 | [当前库存专项](../../../webapp/tests/test_inventory_actions.py) |
| 制作与库存 | 开始制作同步扣耗/流水；管理入库/LOSS/ADJUST | 制作员管理调整拒绝；自选数量/身份、重复制作、低于预留及中途错误拒绝/回滚 | 当前库存专项及[部署核验](evidence/final-check.json) |
| 幂等/并发 | 同键同内容重放首次结果，合法编辑 | 同键异内容、旧Revision、末库存争抢不超卖、取消制作竞争 | 交易与安全测试 |
| 支付/退款 | 模拟成功及已付制作前全额退款 | 失败/待核对不直接推进；制作后取消拒绝；落库失败可核对恢复 | 交易与安全测试 |
| 管理/对账 | 安全删除未使用对象、库存/积分/金额一致 | 历史引用删除、非法数量拒绝；失败不留下半笔业务 | v2专项、交易测试及final-check |

出错用例通过的含义是“按预期拒绝且数据状态正确”，不是把错误当成功。故障触发器只注入新测试库，不进入应用库/证据库；直接autocommit的角色专项用于检验数据库原子动作，不能只靠业务层rollback掩盖过程缺陷。

### 响应、日志与异常处理结果

[v2的8组真实HTTP样例](../../../archive/stage2/application/v2/responses.json)及[脱敏日志](../../../archive/stage2/application/v2/response-logs.txt)保留成功和出错反馈，按request_id关联。它们只证明v2样例，不冒充v3新导出。当前异常实现见[统一处理](../../../webapp/tea_shop/__init__.py)和[数据库错误分类](../../../webapp/tea_shop/database_errors.py)。

参数化访问由固定注册表加占位符绑定完成。业务、数据库、HTTP和未知异常统一反馈code/message/request_id；不返回原始SQL/连接/堆栈。日志区分约束、事务、超时和连接失败，脱敏保存定位信息。密码、连接串、手机号及原始SQL参数不进入样例日志。

## 5. 复现与证据边界

[验收复现](../../../README.md#验收复现)提供当前测试命令，第二阶段独立连接配置参见[应用手册](../../../docs/application/manual.md)。浏览器测试会在目标应用生成模拟订单，pytest 会创建独立测试库。

本次整理后的说明文件哈希见[整理清单](../organization-manifest.json)，不更新旧测试批次的哈希以假装文档在当时已存在。后续补充的AI辅助过程见[第二阶段AI使用记录](../../../docs/stage2_ailog.md)；该记录于2026-10-28整理，不属于10月21日的原始验收文件。
