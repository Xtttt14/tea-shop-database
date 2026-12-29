# v2精简与补齐验收

| 证据 | 内容 |
| --- | --- |
| [upgrade.json](upgrade.json) | COPY_ONLY/CHECKSUM备份、VERIFYONLY后升级，20业务表前后行数/全行哈希完全一致 |
| [pytest.xml](pytest.xml) | 55项真实SQL Server测试，0失败0错误；包括去重、DB身份/角色/归属、调整/删除和错误分类 |
| [test-manifest.json](test-manifest.json) | 独立测试库、依赖版本及Python源文件哈希 |
| [reproduction.json](reproduction.json) | 不继承系统包的干净虚拟环境，锁定依赖、新数据库和全部测试通过；不冒称其他机器或人工复现 |
| [browser/results.json](browser/results.json) | 三条购买、退款、管理、LOSS/ADJUST、安全删除、移动端，无JS错误 |
| [responses.json](responses.json)、[response-logs.txt](response-logs.txt) | 8组实际成功/错误响应，request_id与脱敏日志对应 |
| [app-reconciliation.txt](app-reconciliation.txt) | 最新应用数据金额、库存、预留、积分与退款归属对账 |
| [evidence-database-check.txt](evidence-database-check.txt) | 原第六周证据库仍无app模式，6订单及原库存保留 |
| [delivery-manifest.json](delivery-manifest.json) | 最终来源和证据哈希；自动检查通过与待确认项分开记录 |

模型由实际库导出：[26表175列41FK元数据](../../../../../docs/stage2/diagrams/schema.json)、[完整ER源](../../../../../docs/stage2/diagrams/full-er.mmd)、[应用增量SVG](../../../../../docs/stage2/diagrams/application-er.svg)。

新增管理截图：[损耗与盘点表单](browser/08-adjustment.png)。其余截图保留在本目录browser。旧结果目录是原版历史验收，不作为本次修复已经成功的替代证据。

用户明确授权切换混合认证并重启实例后，已完成五个独立受限连接，应用关闭身份模拟。权限与身份见[independent-connections.json](independent-connections.json)，变更前状态见[auth-mode-before.json](auth-mode-before.json)，当前状态见[connection-status.json](connection-status.json)。本轮pytest和浏览器验收使用独立连接重新执行。建议分工已交付，不将缺少个人贡献历史列为本次未完成项。
