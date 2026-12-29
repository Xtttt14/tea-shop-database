# 三项修复后的验收证据（v3）

日期：2026-10-21。对应[修复说明](../../../../docs/stage2/application/inventory-security.md)。v2保留历史状态，本目录是当前预留/制作权限与标准测试模式的验收入口。

| 文件 | 含义 |
| --- | --- |
| pytest.xml | 最终75项、0失败/错误/跳过；含20项新独立角色专项测试 |
| test-manifest.json | 最终独立测试库、连接模式、依赖版本及Python源码哈希 |
| browser/results.json及截图 | 修复部署后的三类购买、退款、管理及移动端实际操作 |
| deployment.json | COPY_ONLY/CHECKSUM备份与校验位置、旧过程删除、20表全行哈希保持 |
| deploy.py | 离线部署脚本，先停止应用，事务刷新专用应用副本 |
| final-check.json | 部署后过程/权限、五个身份、库存/积分/订单对账 |
| delivery-manifest.json | 本版源码与验收文件哈希 |

专项失败测试仅在全新TeaShopTest库通过临时触发器制造中途错误，验证直接autocommit角色连接不会留下半笔预留、耗料或流水；不会在应用库或原证据库安装故障触发器。SQL Server序列回滚后允许出现编号空隙，不等于账本缺失业务。
