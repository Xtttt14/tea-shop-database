# 迁移前后查询与数据库回归结果

正式批次：TeaShopWeek6_20261014_Aligned，日期2026-10-14。基线库后缀_v01，迁移副本后缀_v10；95项通过。以下数值来自该批次，不与后续应用产生的新订单混算。

## 1. 关键查询对照

| 项目 | 迁移前 | 迁移后 | 核对含义 |
| --- | --- | --- | --- |
| 原20关系 | 原始行数/全部属性 | 全行、行数相同 | 兑换以兼容视图恢复原列，不重编号 |
| 订单明细及杯数 | 6行、7杯 | 6行、7杯 | 保持数量和历史成交快照 |
| 原额/优惠/配送/实收 | 100/4.80/9/104.20元 | 相同 | 充值不计饮品收入 |
| 商品1/2/3销量 | 4/1/2杯 | 相同 | 商品原额48/16/36元 |
| 茶汤/牛奶/杯具库存 | 8600/9050/993，预留0 | 相同 | 库存与有效预留、流水一致 |
| 会员甲/乙 | 88元45分/0元24分 | 相同 | 无重复发券或扣分 |
| 兑换/会员券 | 1/4 | 新事件1、会员券4 | 归档副本不计第二次兑换 |
| 权限/角色成员 | 原显式授权及成员 | 全量比较相同 | 原7类角色、9示例用户隔离保持 |

## 2. 原始查询、脚本与回归证据

| 步骤 | 原始文件 | 应查看的结果 |
| --- | --- | --- |
| 基线审查 | [v01-week5-audit.txt](evidence/v01-week5-audit.txt) | 原结构及规则异常候选 |
| 备份/还原 | [01-backup-restore.txt](evidence/01-backup-restore.txt) | COPY_ONLY/CHECKSUM、VERIFYONLY及新副本保持 |
| 迁移前查询 | [02-baseline.txt](evidence/02-baseline.txt) | 原关系及业务视图、金额/销量/库存基线 |
| 正式迁移 | [09-migration.txt](evidence/09-migration.txt) | 数据投影装载、外键重接、归档与兼容保护 |
| 迁移后查询/回归 | [10-regression.txt](evidence/10-regression.txt) | 95项Expected/Actual/Passed及末尾明细/销量/库存 |
| 无测试残留 | [回归前快照](evidence/v10-before-regression.txt)、[回归后快照](evidence/v10-after-regression.txt) | 试验写入回滚、结构及数据保持 |
| 模型及来源 | [er-schema-check.json](evidence/er-schema-check.json)、[manifest.json](evidence/manifest.json) | ER与实际结构、SQL来源哈希 |

实现脚本：[migration.sql](../../../sql/migration.sql)、[regression.sql](../../../sql/regression.sql)、[一键验证](../../../sql/tools/verify-week6.ps1)。备份文件位置及其哈希见[批次说明](evidence/README.md)；.bak被Git忽略，若通过Git分发，备份二进制不随仓库自动分发，可按复现步骤重新生成。

## 3. 出错与恢复结果

| 故障 | 预期/已有结果 | 证据 |
| --- | --- | --- |
| 兑换归属矛盾 | 56013拒绝，不静默改写数据 | [冲突拒绝](evidence/04-conflict-rejected.txt) |
| 禁用CHECK造成基线漂移 | 56020拒绝，恢复后方可迁移 | [漂移拒绝](evidence/05b-baseline-drift-rejected.txt) |
| 中途DDL失败 | 56015，旧表/外键恢复，新事件不残留 | [失败](evidence/07-rollback-rejected.txt)、[恢复](evidence/08-rollback-check.txt) |
| 成功后再次执行 | 56011拒绝 | [重复执行](evidence/11-repeat-rejected.txt) |

这四类由外部工具另外验证，不算入95项。新增16项数据检查中Expected=Actual=0不代表新增持续约束；无退款数据时相关检查可能空集通过。

## 4. 应用升级与部署结果

[v2精简升级](../../../archive/stage2/application/v2/upgrade.json)记录备份校验、删除5字段和20业务表全行保持；[v3部署](../application/evidence/deployment.json)记录当前原子库存过程安装、8个旧过程移除和20业务表保持。[v3最终核验](../application/evidence/final-check.json)记录当前身份/过程与库存、积分、金额对账。两次应用部署不替代第六周迁移回归。
