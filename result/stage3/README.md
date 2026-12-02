# 第三阶段验收结果

2026-11-28 在独立测试库重跑 SQL、Web 与浏览器验收。

- [SQL 结果](sql-verification.json) 记录第 10—13 周的预期与实际、窗口与递归查询、提交与回滚、锁等待与死锁。
- [Web 回归](web-regression.xml) 共 79 项通过。数据库使用受限模拟身份，环境和源码哈希见[测试清单](web-test-manifest.json)。
- [浏览器结果](browser/results.json) 共 11 个场景通过，无 JavaScript 错误。截图包括 [首页](browser/00-welcome.png)、[取消与退款](browser/03-cancel-refund.png)、[积分](browser/04-member-points.png)、[员工权限](browser/09-staff.png)、[补货单](browser/10-restock.png)和[移动版](browser/07-mobile-menu.png)。
- [2026-11-25 本机升级核验](deployment.json) 记录备份校验、历史数据保持及升级后接口状态。
- [重放说明](../../sql/stage3/README.md) 与 [阶段报告](../../docs/stage3_report.md)。
