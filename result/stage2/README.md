# 第二阶段结果目录（第5—9周）

本目录按作业验收顺序组织设计、迁移、应用流程与测试结果。正式证据已集中到 migration/evidence 和 application/evidence，旧批次保存在[历史记录](history/README.md)。整理日期2026-10-29；本次整理没有重新运行实验。

| 要求 | 结果入口 | 内容 |
| --- | --- | --- |
| ER图、规范化分析 | [设计结果](../../docs/stage2/design/overview.md) | 迁移前后ER、应用增量ER及完整模型源、FD/异常/分解说明 |
| 迁移前后关键查询 | [迁移结果](migration/README.md) | 金额、销量、库存、关系、权限对照及95项回归原始输出 |
| 各角色完整业务与权限 | [应用流程与权限](application/README.md) | 会员/非会员、收银、制作、管理员的流程、角色矩阵和截图 |
| 应用正确与出错测试 | [应用测试结果](application/README.md#4-正确与出错测试结果) | 75项当前测试、正反例、回滚、独立连接及历史响应样例 |
| 完整解释与总结 | [阶段报告](../../docs/stage2/report.md) | 第5—9周设计、实验过程、迁移结果、安全测试及总结 |

## 证据版本与阅读规则

- 第五周：以docs/stage2/design为v0.1审查依据，首次现场连接失败事实保留。
- 第六周：以[20261014_Aligned](migration/evidence/README.md)的95项为最终关系迁移证据。
- 应用当前版：以[应用 v3 正式证据](application/evidence/README.md)的2026-10-21测试、页面和部署核验为准。
- v2的55项、升级记录和HTTP/日志样例是该批次历史，不代替v3权限修复的验收。
- 原始manifest和[历史整理清单](organization-manifest.json)记录对应批次的文件路径与摘要。

数据库快照、源码哈希、测试报告、截图分别承担不同证据作用，不能只凭页面图判断事务正确。95项与75项为不同实验，不相加宣称为单轮测试数。[第二阶段AI使用记录](../../docs/stage2/ailog.md)已按E-R图、关系修复和补充、前端Web构建整理，分别说明AI输出、人工修改依据及验证结论。

[目录整理清单](organization-manifest.json) · [历史归档](history/README.md)

## 文档整理后的唯一位置

设计细节位于[设计文档](../../docs/stage2/design/README.md)，应用手册与接口位于[应用文档](../../docs/stage2/application/manual.md)，设计图与图源集中于[图表目录](../../docs/stage2/diagrams)。历史审查包括[权限复查](history/application/recheck-20261014/README.md)、[字段冗余核对](history/application/redundancy-review/README.md)和[修复验收](../../docs/stage2/application/inventory-security.md)。
