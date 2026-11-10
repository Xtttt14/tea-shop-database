# ER与规范化设计结果

本页集中展示第5—9周设计成果。设计图与模型源统一保存于docs/diagrams，本页直接引用唯一文件，来源哈希记录于[整理清单](../organization-manifest.json)。未重新导出数据库或生成测试成功证据。

## 1. 迁移前后ER

### v0.1：迁移前业务模型

![迁移前ER](../../../docs/diagrams/er-v01.svg)

来源：docs/diagrams/er-v01.svg。第五周重做审查的权威实体/联系及完整属性图见[第五周图册](../../../docs/design/diagrams.md)、[20表实体清单](../../../docs/design/entities.md)及[34联系清单](../../../docs/design/relationships.md)；本图作前后总览，完整语义以清单为准。

### v1.0：迁移后业务模型

![迁移后ER](../../../docs/diagrams/er-v1.svg)

来源：docs/diagrams/er-v1.svg。旧PointExchange以PointExchangeEvent替代，会员/券规则由MemberCoupon取得，PointLedger外键重接；旧表归档、旧名只读兼容。活跃业务20表141列32外键。[ER说明及可编辑图源](../../../docs/er-model.md)保留完整基数、条件和归档范围。

## 2. 应用增量与完整结构

![应用增量ER](../../../docs/diagrams/application-er.svg)

来源：docs/diagrams/application-er.svg。本图展示app增量，不代表只存在6张表。dbo/app完整结构为26表175列41外键；[完整Mermaid源](../../../docs/diagrams/full-er.mmd)、[原始元数据快照](../../../docs/diagrams/schema.json)覆盖原业务及增量，archive/evidence另计。

## 3. 规范化分析结果

| 内容 | 本阶段结论 | 详细依据 |
| --- | --- | --- |
| 候选码、函数依赖与异常 | 覆盖原20表；不从样例唯一性推出FD，不把过滤唯一当全局候选码 | [逐表规范化分析](normalization.md) |
| 主要3NF反例 | MemberCouponID→MemberID,CouponID在旧兑换事件表中为非码决定非主属性 | [阶段报告第2节](../../../docs/stage2_report.md#2-设计重点er依赖范式与结构调整) |
| 分解 | PointExchangeEvent保留事件；复用MemberCoupon归属，不另建重复映射 | [无损连接/依赖保持证明](normalization.md#4-分解方案无损连接与依赖保持) |
| 冗余取舍 | 历史快照、计算列、汇总缓存分别解释；资金/库存/支付事件不合成大表 | [保留与不合并理由](normalization.md#5-保留的冗余语义与维护方式) |
| 业务规则与改进范围 | 第五周56规则/12问题，区分已修复、数据检查和待定政策 | [规则清单](../../../docs/design/rules.md)、[原问题清单](../../../docs/design/issues.md) |
| 应用字段与去重 | 6表34字段；删除称呼/电话等5个重复字段，保留独立意愿及历史事实 | [应用数据设计](../../../docs/application/data-design.md) |

全行数据保持不是范式理论证明，当前无异常也不等于所有业务规则已有持续约束。逐表分析是第六周历史资料，其“后续阶段”描述按当时语境理解；当前应用完成范围以统一阶段报告为准。
