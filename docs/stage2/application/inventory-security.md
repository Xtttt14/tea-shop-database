# 预留、库存角色与标准测试模式修复

日期：2026-10-21。承接[当日核对](../../../result/stage2/history/application/check-20261021/live-read-check.json)与[此前复查](../../../result/stage2/history/application/recheck-20261014/README.md)的三项剩余问题。修复覆盖应用过程和调用链。

## 1. 限制会员预留操作

删除旧reserve、reservation_insert/delete/end等单边写入过程，运行用户无法再分开修改Stock.Reserved或StockReservation。

- reservations_sync只接受订单ID，由数据库从已保存的OrderItem和Recipe聚合需要量，不接受顾客传入的预留数量或差额。
- 锁定订单，验证应用订单、本人归属、线上渠道、PENDING状态、无待核对或成功支付；已付、制作中、待取餐、完成和取消订单拒绝同步。
- 按物料顺序锁库存，按新旧需要量计算差额，同事务更新汇总并替换预留明细，防止超卖。重复同步不会累加预留。
- reservations_release同事务减汇总、标记RELEASED并将订单置CANCELLED，避免释放后仍能付款；仅允许未支付取消，或已付且原支付同单同渠道等额退款成功的情况。不能用释放入口绕过退款。
- 改单先写入新明细，再按数据库明细同步预留；服务外层事务保证明细、预留、金额、版本和事件一起提交或回滚。

## 2. 限制制作流水类型并保证原子更新

删除旧stock_consume、movement、stock_receipt、stock_adjust单边过程。制作与管理分别使用：

| 过程 | 角色 | 数据来源与原子动作 |
| --- | --- | --- |
| start_production | MAKE制作能力的maker/manager | 验证PAID、成功实付、无待核对或成功退款、有效RESERVED预留；从预留取得耗量，从身份取得员工；同时扣OnHand/Reserved、写SALE负向流水、标记CONSUMED并转MAKING。 |
| inventory_change | MANAGE管理员连接 | 仅INBOUND/LOSS/ADJUST；验证数量和原因，锁库存计算差额，不低于Reserved；同事务更新OnHand和相应流水。 |

制作角色没有inventory_change执行权，也不再有通用movement入口，因此不能写ADJUST、LOSS或INBOUND。制作调用不接受自选流水类型、耗量或员工ID；重复启动不会再扣耗。通用order_status不再开放PAID→MAKING，必须经过完整制作动作。

四个库存过程在直接autocommit调用时自行开始并完成事务；在服务外层事务中使用保存点，不擅自提交调用者的事务。出现不可提交错误时交由外层回滚。DAO读取完后续结果，确保捕获返回行之后的错误和完成消息。

## 3. 标准测试模式与复现

在webapp目录使用：

```powershell
$env:TEA_TEST_INDEPENDENT='1'
python -m pytest tests -q --junitxml=../result/stage2/application/evidence/pytest.xml
python tests/browser_flow.py
```

测试fixture也默认独立连接：不设置开关不会回退到身份模拟；独立连接配置不满足时明确失败。只有显式TEA_TEST_INDEPENDENT=0才进入本地实验模拟模式，其独立连接专项用例跳过，不能替代正式权限验收。fixture读取本地配置后覆盖为独立新测试库，不使用应用库做故障注入。

## 4. 测试及部署结果

- 最终75项pytest全部通过、0失败/错误/跳过；这次特意未设置模式开关，test-manifest仍记录independent-contained-users，证明默认模式已更正。
- 新增20项独立角色专项测试，覆盖旧入口删除、5种非可编辑状态拒绝预留、他人/柜台订单拒绝、重复同步、制作管理权限、直接制作原子记账，以及同步/释放/制作/管理调整中途失败的完整回滚。
- 既有正常购买、编辑、退款核对、幂等、并发库存争抢、取消与制作竞争、故障回滚等55项同时通过。
- 部署前执行COPY_ONLY/CHECKSUM备份及VERIFYONLY；事务安装新过程、删除8个旧过程。部署前后原20张业务表的全行哈希一致，未改写历史交易或字段。
- 浏览器验收与部署后对账、身份和过程一致性见[v3证据](../../../result/stage2/application/evidence/README.md)。旧v2结果保留为历史版本，不覆盖为新测试结果。

本次关闭上述三项，不扩展到钱包、优惠、配送、兑换或真实支付，也不宣称低层所有其他过程已独立保证全部经营规则。更换原子过程不新增会员资料、库存或账本的第二套权威来源。
