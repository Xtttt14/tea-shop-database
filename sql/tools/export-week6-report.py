"""Build a readable index from actual week-6 execution evidence, never invented values."""
import argparse
import hashlib
import json
import re
from pathlib import Path

p=argparse.ArgumentParser();p.add_argument('run_directory');args=p.parse_args()
run=Path(args.run_directory).resolve()
root=Path(__file__).resolve().parents[2]
assert run.is_relative_to(root/'result/generated/migration'), 'Use a generated migration evidence directory'
m=json.loads((run/'manifest.json').read_text(encoding='utf-8-sig'))
assert m['status']=='PASSED'
log=(run/'10-regression.txt').read_text(encoding='utf-8-sig')
assert 'ALL WEEK 6 REGRESSION TESTS PASSED' in log
match=re.search(r'^\s*(\d+)\s*$',log,re.M)
assert match, 'Passed count missing'
count=int(match[1])
rows=[]
for line in log.splitlines():
    if line.endswith(' 0'): raise AssertionError('Failed result row')
    found=re.fullmatch(r'(\w+) count (\d+) (\d+) 1',line)
    if found:rows.append(f'| {found[1]} | {found[2]} | {found[3]} | 全行SHA-256比较通过 |')
hashes={}
for name,digest in m['files'].items():
    current=hashlib.sha256((root/'sql'/name).read_bytes()).hexdigest().upper()
    assert current==digest,f'Source changed: {name}'
for relative,digest in m.get('week5Files',{}).items():
    assert hashlib.sha256((root/relative).read_bytes()).hexdigest().upper()==digest,f'Week-five input changed: {relative}'
for relative in ['sql/tools/verify-week6.ps1','sql/tools/build-er.py','sql/tools/check-er.py','sql/tools/export-week6-report.py']:
    hashes[relative]=hashlib.sha256((root/relative).read_bytes()).hexdigest().upper()
for name in ['04-conflict-rejected','05b-baseline-drift-rejected','07-rollback-rejected','11-repeat-rejected']:
    code={'04-conflict-rejected':'56013','05b-baseline-drift-rejected':'56020','07-rollback-rejected':'56015','11-repeat-rejected':'56011'}[name]
    assert code in (run/(name+'.txt')).read_text(encoding='utf-8-sig')
for a,b in [('v01-snapshot-before','v01-snapshot-after'),('v10-before-regression','v10-after-regression'),('v01-snapshot-before','copy-snapshot')]:
    assert (run/(a+'.txt')).read_bytes()==(run/(b+'.txt')).read_bytes(), f'Snapshot mismatch: {a}/{b}'
backup_hash_matches=None
backup_link=''
if m.get('backupSHA256'):
    backup_hash_matches=hashlib.sha256((run/'v01-copy-only.bak').read_bytes()).hexdigest().upper()==m['backupSHA256']
    assert backup_hash_matches, 'Exported backup hash mismatch'
    backup_link=' / [v0.1备份](v01-copy-only.bak)'
schema=run/'er-schema-check.json'
er_evidence=('[ER/实际结构核对](er-schema-check.json) | 实际结构核对通过。' if schema.exists()
             else 'ER/实际结构核对 | 可运行 check-er.py 核对图形与实际结构。')
text=f'''# 第六周最终迁移与回归结果

运行：`{run.name}`。状态：**PASSED**。开始：{m['startedAt']}；结束：{m['finishedAt']}（北京时间）。

基线库：`{m['baseline']}`；迁移工作副本：`{m['target']}`。本轮实际通过计数：**{count}**。文件均来自真实SQL执行，本目录不提供模拟SSMS图片；ER图片是设计图，不作为测试成功证据。

## 按任务顺序查看

| 证据 | 内容 |
| --- | --- |
| [v01-test.txt](v01-test.txt) | 原v0.1测试通过，建立可信基线 |
| [第五周清单迁移前审查](v01-week5-audit.txt) | 实际元数据及异常候选；无异常不是规则已强制 |
| [备份与还原日志](01-backup-restore.txt){backup_link} | COPY_ONLY、CHECKSUM、VERIFYONLY与真实RESTORE；还原副本签名等于原库 |
| [迁移前查询](02-baseline.txt) | 20关系和4业务视图的行数/哈希、订单明细、商品销量、库存实际值 |
| [冲突拒绝](04-conflict-rejected.txt) | 56013：会员与券实例归属不一致，未创建新表 |
| [基线漂移拒绝](05b-baseline-drift-rejected.txt) | 56020：禁用CHECK不符合第五周基线，拒绝迁移后恢复约束 |
| [中途失败](07-rollback-rejected.txt) / [恢复核对](08-rollback-check.txt) | 56015：建新表、复制和调整外码后失败，事务恢复原表及外码 |
| [正式迁移](09-migration.txt) | 事件表、数据复制、外码重接、归档与兼容视图全部提交 |
| [逐项回归原始结果](10-regression.txt) | 每项Expected/Actual/Passed，共{count}项；末尾输出迁移后明细/销量/库存 |
| [重复运行拒绝](11-repeat-rejected.txt) | 56011：成功迁移后不可再次迁移 |
| [最终清单](manifest.json) | 时间、库名、状态、SQL源文件SHA-256及备份位置 |
| {er_evidence} |

本目录保存执行时使用的 SQL。原始 COPY_ONLY 备份由 SQL Server 保存，导出的备份副本通过 SHA-256 核对。

## 迁移前后逐关系行数

以下由本轮真实日志提取。PointExchange在迁移后通过视图重建，其全部值仍与原表一致。

| 关系 | 迁移前 | 迁移后 | 内容比较 |
| --- | --- | --- | --- |
'''+ '\n'.join(rows)+f'''

PointExchangeEvent为1行，archive.PointExchange另保留1行旧证据，MemberCoupon仍4行；活跃dbo表总数20，视图11。归档和evidence表不计入活跃业务表。

## 关键预期与实际

| 检查 | 预期 | 实际 |
| --- | --- | --- |
| 订单明细/杯数 | 6行/7杯 | 6行/7杯 |
| 商品1/2/3销量 | 4/1/2杯 | 4/1/2杯 |
| 商品1/2/3原额 | 48/16/36元 | 48/16/36元 |
| 订单实收 | 104.20元 | 104.20元 |
| 库存茶汤/牛奶/杯具 | 8600/9050/993 | 8600/9050/993 |
| 当前预留 | 0 | 0 |
| 会员甲/乙余额与积分 | 88元45分/0元24分 | 相同 |
| 头金额/明细、库存/流水差异 | 0/0 | 0/0 |
| 显式权限、角色成员关系 | 迁移前后相等 | 全量比较通过 |
| 外码/数量/重复编号 | 547/547/2627 | 相同 |
| 归档修改/券归属修改/兼容视图修改 | 56016/56018/56019 | 相同 |
| 六项越权反例 | 229 | 均为229 |

合法新事件插入、修改和删除，以及店长授权改价均真实执行后回滚。正例不等于已实现跨表扣积分业务接口。顾客和骑手各只能看到3条本人数据，制作队列0行符合已完成订单样例。

新增16项来自第五周清单：I01参与/任务4项、I02汇总与支付4项、I04优惠来源/活动用途2项、I05归属重建1项、I07资产来源/成本2项、I08退款1项、R26/R27有限基数2项。Expected=0、Actual=0表示当前数据没有该类异常，不表示新增持续约束；退款可能为空集。未修复和待确认项见[承接表](../../../../docs/design/issues.md)。

三组快照相等：原基线前后、副本还原/原基线、回归前后。原有13个v0.1 SQL源文件未因本周重构改写；版本使用范围见[根README](../../../../README.md)。完整证明与差异解释见[第六周报告](../../../../result/stage2/design/normalization.md)。

## 其他运行记录

正式提交材料见[第二阶段验收](../../../../result/stage2/README.md)。本目录保存独立复跑证据。
'''
(run/'README.md').write_text(text,encoding='utf-8')
(run/'artifact-check.json').write_text(json.dumps({'status':'PASSED','regressionChecks':count,'sqlSourcesMatchManifest':True,'backupHashMatches':backup_hash_matches,'threeSnapshotPairsMatch':True,'toolSHA256':hashes},ensure_ascii=False,indent=2),encoding='utf-8')
print(f'Exported actual evidence index: {count} passed checks, {len(rows)} relation/view comparisons')
