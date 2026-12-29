# 茶序奶茶店项目文档

每个阶段的目录都包含实验报告（`report.md`）、组内分工（`team.md`）和AI使用记录（`ailog.md`）。

| 阶段 | 实验内容 | 报告 | 分工 | AI使用记录 | 实验结果 |
| --- | --- | --- | --- | --- | --- |
| 第一阶段（第1至4周） | 业务需求、建表与基础查询 | [报告](stage1/report.md) | [分工](stage1/team.md) | [记录](stage1/ailog.md) | [数据库验证](../result/stage1/TeaShopVerify_20261003_131319/README.md) |
| 第二阶段（第5至9周） | ER建模、规范化、迁移与Web应用 | [报告](stage2/report.md) | [分工](stage2/team.md) | [记录](stage2/ailog.md) | [迁移与应用验收](../result/stage2/README.md) |
| 第三阶段（第10至13周） | 数据库编程、事务与并发 | [报告](stage3/report.md) | [分工](stage3/team.md) | [记录](stage3/ailog.md) | [SQL与网页验收](../result/stage3/README.md) |
| 第四阶段（第14至17周） | 自然语言转SQL、销量预测与补货 | [报告](stage4/report.md) | [分工](stage4/team.md) | [记录](stage4/ailog.md) | [课堂展示](../result/stage4/demo.html) |

## 设计与使用说明

- **需求与表结构**　[业务流程与角色](stage1/business.md) · [初版数据字典](stage1/data-dictionary.md) · [迁移后数据字典](stage2/data-dictionary-v1.md)
- **ER与规范化**　[设计总览](stage2/design/overview.md) · [实体、联系与规则](stage2/design/README.md) · [ER图册](stage2/design/diagrams.md) · [迁移前后对照](stage2/er-model.md) · [规范化分析](stage2/normalization.md)
- **Web应用**　[操作手册](stage2/application/manual.md) · [系统架构](stage2/application/architecture.md) · [数据设计](stage2/application/data-design.md) · [接口说明](stage2/application/api.md) · [库存与权限](stage2/application/inventory-security.md)
- **实验复现**　[事务与并发](../sql/stage3/README.md) · [自然语言转SQL](../analysis/nl2sql/README.md) · [历史数据生成](../analysis/dataset/README.md) · [销量预测](../analysis/prediction/README.md) · [补货验收](../result/stage4/restock/README.md)

## 课程总结与展示

- [谢松涛的课程总结](reflections/谢松涛_数据库系统实验课程总结.md)
- [第四阶段课堂展示](../result/stage4/demo.html) · [两轮SQL逐题对照](../result/stage4/nl2sql/comparison.html) · [销量预测图表](../result/stage4/prediction/forecast.html)

[项目首页](../README.md) · [全部验收结果](../result/README.md)
