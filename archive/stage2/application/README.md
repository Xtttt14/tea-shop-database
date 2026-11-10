# 第7—9周应用验收结果

当前权限与原子操作修复版请看[v3证据](../../../result/stage2/application/evidence/README.md)和[修复说明](../../../docs/application/inventory-security.md)。v2的55项及下方初版40项保留为历史，不代替当前验收。原test-manifest曾由后续会话覆盖，原delivery-manifest不再用于核验该文件；当前源码与证据以v3清单为准。

本目录记录真实SQL Server集成测试及真实无头Chrome页面操作，不使用模拟测试截图。

| 证据 | 内容 |
| --- | --- |
| [pytest-initial.xml](pytest-initial.xml) | 首轮29项通过 |
| [pytest-final.xml](pytest-final.xml) | 扩展后40项真实数据库集成测试，查看tests/failures/errors计数 |
| [test-manifest.json](test-manifest.json) | 最终测试数据库、运行时间、依赖版本和Python源文件SHA-256 |
| [交付清单](delivery-manifest.json) | 最终交付源码、测试报告及对账文件SHA-256，校验结果PASSED |
| [browser/results.json](browser/results.json) | 三条成功业务、已付取消退款、管理页面及JavaScript错误收集结果 |
| [应用对账](app-reconciliation.txt) | 业务金额、库存、预留、积分及退款归属对账，含浏览器产生订单 |
| [原证据库只读核对](evidence-database-check.txt) | 原v1.0证据库未安装app增量，保留原订单数与库存 |

截图入口：[桌面菜单](browser/01-menu.png)、[订单](browser/02-orders.png)、[取消退款](browser/03-cancel-refund.png)、[会员积分](browser/04-member-points.png)、[商品配方](browser/05-product-recipe.png)、[库存](browser/06-stock.png)、[移动端菜单](browser/07-mobile-menu.png)。

初次浏览器检查发现订单详情模板语法错误，修正后重跑通过；diagnostic.png为修正前诊断，不作成功证据。首次安装数据库TeaShopApp_20261014_MVP保留为失败副本；成功实例使用MVP2，不在失败库覆盖重跑。

本期支付适配器只模拟SUCCESS/FAILED/VERIFYING及恢复，不发生真实资金流转。故障注入仅测试配置生效。pytest会保留测试中的待支付/制作中订单，因此不要求测试库所有预留为零；要求预留余额与有效预留记录一致。
