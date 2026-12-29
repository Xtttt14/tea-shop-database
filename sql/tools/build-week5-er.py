"""Build week-five reverse ER evidence, without importing the old mutating builder.

No network, database writes, or third-party dependencies. Targets the repository's
v0.1 DDL grammar; fails on unexplained table/column/FK differences in saved metadata.
"""
from pathlib import Path
import hashlib
import html
import json
import re

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'docs/stage2/design'
DIA = ROOT / 'docs/stage2/diagrams'
OUT.mkdir(parents=True, exist_ok=True)
DIA.mkdir(parents=True, exist_ok=True)
schema = (ROOT / 'sql/01-schema.sql').read_text(encoding='utf-8-sig')
checks = (ROOT / 'sql/constraint.sql').read_text(encoding='utf-8-sig')

def split_columns(body):
    return re.split(r',\s*(?![^()]*\))', body)

tables, keys, edges = {}, {}, []
for name, body in re.findall(r'CREATE TABLE dbo\.(\w+)\s*\((.*?)\n\);', schema, re.S):
    pk = re.search(r'PRIMARY KEY\(([^)]+)\)',body)
    keys[name] = [c.strip() for c in pk[1].split(',')] if pk else []
    cols=[]
    for part in split_columns(body):
        part=part.strip()
        match=re.match(r'(\w+)\s+(int|varchar\(\d+\)|nvarchar\(\d+\)|decimal\(\d+,\d+\)|datetime2\(0\)|bit|AS)(?=\s|$)',part,re.I)
        if not match: continue
        col,typ=match.groups()
        if typ=='AS': typ='decimal(12,2)' if col=='Payable' else 'decimal(21,2)'
        if 'PRIMARY KEY' in part: keys[name].append(col)
        ref=re.search(r'REFERENCES dbo\.(\w+)\(([^)]+)\)',part)
        if ref: edges.append((ref[1],name,col,'NOT NULL' not in part))
        cols.append((col,typ,'UNIQUE' in part,bool(ref)))
    for child,parent,_ in re.findall(r'FOREIGN KEY\(([^)]+)\) REFERENCES dbo\.(\w+)\(([^)]+)\)',body):
        edges.append((parent,name,child.replace(' ',''),True))
    tables[name]=cols
for parent,child,foreign_cols,optional in edges:
    tables[child]=[(c,t,u,f or c in foreign_cols.split(',')) for c,t,u,f in tables[child]]
bodies = dict(re.findall(r'CREATE TABLE dbo\.(\w+)\s*\((.*?)\n\);', schema, re.S))
assert len(tables) == 20 and len(edges) == 34

meaning = {
 'Product': ('商品规格SKU', '独立实体；名称/规格组合未声明唯一'),
 'Ingredient': ('原料及包装物', '独立实体；单位没有枚举域'),
 'Recipe': ('每杯标准配方', '识别依赖的M:N关联实体；Quantity不得省略'),
 'Stock': ('物料汇总库存', '共享父主键依赖实体；Available为视图表达式'),
 'Employee': ('员工识别与主要岗位', '独立实体；Job不是多岗位关联'),
 'Member': ('会员及资产汇总', '独立实体；匿名柜台顾客不建独立表'),
 'Coupon': ('优惠券规则', '独立规则实体；不是发给某人的券'),
 'Promotion': ('商品或充值活动', '独立规则实体；商品关联按类型有条件'),
 'MemberCoupon': ('持有人的会员券实例', '关联实体；独立主键，保留Status'),
 'RechargeRecord': ('充值请求与结果', '事件实体；与销售订单分开'),
 'SalesOrder': ('整笔销售订单', '交易聚合；积分意愿属性缺失'),
 'OrderItem': ('成交行与制作要求', '弱实体；局部标识LineNumber；一行可多杯'),
 'OrderPromotionUsage': ('本单销售优惠使用快照', '共享订单主键依赖实体；两种来源互斥'),
 'Payment': ('支付或退款尝试', '事件实体；自关联OriginalPaymentID'),
 'WalletLedger': ('钱包资金变动', '事件实体；FundingType区分本金/赠送'),
 'PointExchange': ('积分兑换发券事件', '事件实体；重复存会员和券规则存在一致性债务'),
 'PointLedger': ('积分获得/扣除/冲正/调整', '事件实体；没有时间与原因字段'),
 'Delivery': ('本单配送任务及地址快照', '共享订单主键依赖实体；骑手可未指派'),
 'StockMovement': ('物料一次实际增减', '事件实体；保留物料、员工、可选订单联合上下文'),
 'StockReservation': ('订单按物料的预留', 'M:N关联实体；代理PK及复合候选键，保留数量/状态/时间'),
}
names = [
 '商品具有标准配方项','物料用于配方项','物料具有库存汇总','商品适用营销活动',
 '会员持有券实例','券规则实例化','会员发起充值','活动作为充值赠送来源',
 '会员关联销售订单','员工经办销售订单','订单选用归属会员的券','订单包含成交行',
 '商品被成交行引用','订单记录本单优惠','活动作为销售优惠来源','券实例作为销售优惠来源',
 '订单发生支付/退款尝试','退款追溯原支付记录','会员拥有钱包变动','订单引发钱包变动',
 '充值引发钱包变动','会员发起兑换','券规则被兑换','兑换关联所发会员券',
 '会员拥有积分变动','订单引发积分变动','兑换引发积分变动','订单具有配送任务',
 '员工承接配送任务','物料发生库存变动','订单关联库存耗用','员工经办库存变动',
 '订单预留物料','物料被订单预留',
]
conditions = {
 1:'D可无配方；C可售需完整配方，BR07/I01',
 2:'每行必有物料；物料可暂不用于商品，BR07',
 3:'共享PK保证至多一行；销售所需库存行是C，BR07/I01',
 4:'CK_Promotion_Rule：折扣/买赠须1..1商品，充值赠送为0；BR17',
 5:'同会员同规则至多一张；领券次数业务U，BR16/I05',
 6:'规则可无实例，BR16',
 7:'充值请求必有会员，BR18–20',
 8:'D仅可空FK，不核类型/时效；BR20/I04',
 9:'CK_Order_Member：ONLINE为1..1，COUNTER可0..1；BR04/05',
 10:'D不核收银岗位或在职；BR45/I09',
 11:'复合FK，CK防止用券时MemberID为空；过滤唯一仅限制非取消/退款订单子集，历史仍0..N；BR05/15',
 12:'业务有效订单需1..N明细，D允许0；BR08/I01',
 13:'快照不必等于商品现值；BR09/10',
 14:'优惠可无；PK只限制至多一条，无法核订单头一致性；BR11/13/I04',
 15:'CK来源PROMOTION时1..1，否则0；不核活动为销售类型；BR13/17',
 16:'CK来源COUPON时1..1，否则0；不核与订单选券/会员一致；BR14/I04',
 17:'UX_Payment_OneSuccess仅对(OrderID,Kind)成功子集唯一，所有尝试仍N；BR25/26',
 18:'PAY原引用为0；REFUND为1..1且不自指；无同单/成功PAY/无环保证；BR27/I08',
 19:'未核会员与来源订单/充值一致；BR21/22/I07',
 20:'SPEND/REFUND需1..1；RECHARGE/BONUS为0；ADJUST可选且可与充值同时存在；BR22',
 21:'RECHARGE/BONUS需1..1；SPEND/REFUND为0；ADJUST可选；无成功状态保证；BR19/22',
 22:'与会员券持有人独立FK，可能矛盾；BR40/I05',
 23:'与会员券规则独立FK，可能矛盾；BR40/I05',
 24:'MemberCouponID无UNIQUE；不能凭一条样例画1:1；BR39/40/I05',
 25:'未核会员与订单/兑换持有人一致；BR37/40/I07',
 26:'EARN/REVERSE需1..1；REDEEM为0；ADJUST可选；同OrderID+Kind过滤唯一，结合类型CHECK每订单最多3条积分流水；BR37/38',
 27:'REDEEM需1..1；EARN/REVERSE为0；ADJUST可选；同ExchangeID+Kind过滤唯一，结合类型CHECK每兑换最多2条积分流水；BR39',
 28:'业务DELIVERY需1..1任务，PICKUP需0；D仅PK/FK，未跨表强制；BR35/I01',
 29:'ASSIGNED/IN_TRANSIT/DELIVERED须1..1；其他可0..1；不核Job/在职；BR36/I09',
 30:'必有物料；不自动同步Stock；BR32/33/I02',
 31:'D所有Kind均可空或非空；SALE必须关联订单仅业务意图；BR33',
 32:'必有员工；未核岗位资格/调整审核；BR33/34/I09',
 33:'UNIQUE(OrderID,IngredientID)；有效需求须覆盖只是业务约束；BR30/31',
 34:'有物料无Stock也不违反此FK；与Stock为经Ingredient的派生联系，不另画直接FK；BR07/32',
}
modules = {'inventory': [1,2,3,30,31,32,33,34],
           'sales': list(range(9,19))+[28,29],
           'membership': list(range(4,9))+list(range(19,28))}
module_labels = {'inventory':'商品、配方与库存','sales':'订单、支付与履约','membership':'会员、营销、资金与积分'}

def line_number(text, needle):
    return text[:text.index(needle)].count('\n')+1

def unique_sets(name):
    body = bodies[name]
    result = []
    for part in split_columns(body):
        if re.match(r'UNIQUE\(',part.strip()):
            result.append(re.search(r'UNIQUE\(([^)]+)\)',part)[1].replace(' ',''))
        elif 'UNIQUE' in part:
            result.append(part.strip().split()[0])
    return result

def one_child(parent, child, cols):
    return set(cols.split(',')) in [set(keys[child])] + [set(u.split(',')) for u in unique_sets(child)]

def identifying(parent, child, cols):
    return set(cols.split(',')).issubset(keys[child])

def graph_mmd(ids, full=False, logical=False):
    nodes = set(tables) if len(ids)==34 else {n for i in ids for n in edges[i-1][:2]}
    lines=['erDiagram']
    for name in tables:
        if name not in nodes: continue
        lines.append(f'    {name} {{')
        cols=tables[name] if full else [c for c in tables[name] if c[0] in keys[name]]
        for col,typ,uk,fk in cols:
            marks=[]
            if col in keys[name]: marks.append('PK')
            if fk: marks.append('FK')
            if uk: marks.append('UK')
            part=next(p.strip() for p in split_columns(bodies[name]) if re.match(re.escape(col)+r'\s',p.strip()))
            note='computed' if re.match(r'\w+\s+AS\s',part) else ('nullable' if 'NOT NULL' not in part else 'required')
            # Composite unique keys are documented as groups, never as per-column UK.
            lines.append(f'        {typ.replace(",","_")} {col}'+(' '+','.join(marks) if marks else '')+f' "{note}"')
        lines.append('    }')
    for i in ids:
        p,c,f,opt=edges[i-1]
        if logical and i in (22,23): continue
        left='|o' if opt else '||'
        right='o|' if one_child(p,c,f) else 'o{'
        if logical and i==12: right='|{'
        style='--' if identifying(p,c,f) else '..'
        label=f'R{i:02} {names[i-1]}'+(' 上限3条' if i==26 else ' 上限2条' if i==27 else '')
        lines.append(f'    {p} {left}{style}{right} {c} : "{label}"')
    return '\n'.join(lines)+'\n'

def svg(ids, title, filename, logical=False):
    # Each relationship has its own unambiguous lane. Repeated endpoints are the
    # same entity, not new entities. This avoids hiding edges behind dense nodes.
    width=1700; height=250+len(ids)*101
    esc=html.escape
    lines=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
      '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#54766b"/></marker></defs>',
      f'<rect width="{width}" height="{height}" fill="#f6f8f5"/>',
      '<style>text{font-family:Microsoft YaHei,Arial,sans-serif;fill:#213f35}.entity{font-family:Consolas,monospace;font-size:20px;font-weight:bold}.small{font-size:16px}.card{font-family:Consolas,monospace;font-size:18px;font-weight:bold}</style>',
      f'<text x="40" y="50" font-size="30" font-weight="bold">{esc(title)}</text>',
      f'<text x="40" y="85" class="small">{("业务逻辑目标 · 条件与未落实规则见图册" if logical else "v0.1 / dbo · DDL实际参与约束")} · 每行一条联系；重复端点表示同一实体</text>',
      '<text x="40" y="117" class="small">左侧数字＝每条子记录对应的父记录数；右侧数字＝每条父记录对应的子记录数。0可选，1必须，N多。</text>',
      '<text x="40" y="149" class="small">实线＝父外键参与子主键的识别联系；虚线＝非识别联系。状态条件、复合键及过滤唯一见联系清单。</text>']
    for row,i in enumerate(ids):
        p,c,f,opt=edges[i-1]; y=190+row*101
        a='0..1' if opt else '1..1'; b='0..1' if one_child(p,c,f) else '0..3' if i==26 else '0..2' if i==27 else '0..N'
        if logical and i==12: b='1..N'
        lines.append(f'<rect x="25" y="{y-20}" width="1650" height="94" rx="8" fill="{("#ffffff" if row%2==0 else "#edf3ee")}"/>')
        lines.append(f'<text x="40" y="{y+14}" class="card">R{i:02}</text>')
        for x,n in [(110,p),(1275,c)]:
            lines.append(f'<rect x="{x}" y="{y-6}" width="375" height="48" rx="4" fill="#e0ebe3" stroke="#54766b"/>')
            lines.append(f'<text x="{x+14}" y="{y+24}" class="entity">{esc(n)}</text>')
        dash='' if identifying(p,c,f) else 'stroke-dasharray="7 5"'
        lines.append(f'<path d="M 490 {y+18} L 1270 {y+18}" stroke="#54766b" stroke-width="2" {dash} marker-end="url(#arrow)"/>')
        lines.append(f'<text x="505" y="{y+8}" class="card">{a}</text><text x="1198" y="{y+8}" class="card">{b}</text>')
        lines.append(f'<text x="875" y="{y+8}" text-anchor="middle" class="small">{esc(names[i-1])}</text>')
        lines.append(f'<text x="500" y="{y+55}" class="small">{esc(c+".("+f+") → "+p)}</text>')
    lines.append('</svg>')
    (DIA/filename).write_text('\n'.join(lines),encoding='utf-8')

all_ids=list(range(1,35))
for stem,ids in [('physical-full',all_ids),('physical-overview',all_ids)]+list(modules.items()):
    (DIA/f'{stem}.mmd').write_text(graph_mmd(ids,full=stem=='physical-full'),encoding='utf-8')
    if stem!='physical-full':
        svg(ids,'茶序 / '+module_labels.get(stem,'物理 ER 总览（20表 / 34外键）'),f'{stem}.svg')
(DIA/'logical.mmd').write_text(graph_mmd(all_ids,logical=True),encoding='utf-8')
svg([i for i in all_ids if i not in (22,23)],'茶序 / 逻辑 ER（业务目标，未表示已部署）','logical.svg',logical=True)

atlas=['# ER图册：物理事实与业务目标分开','',
 '范围为v0.1 dbo的全部20表。物理图的R01–R34与[联系清单](relationships.md)一一对应；完整属性和复合键见[实体页](entities.md)。Mermaid是本次默认可编辑格式，直接修改.mmd即可；SVG可直接浏览且可作为矢量编辑素材。','',
 '## 符号图例','',
 '| 符号 | 含义 |','| --- | --- |',
 '| `||` / 1..1 | 恰好一个，必须参与 |',
 '| `o|`（右端）或`|o`（左端） / 0..1 | 可选，至多一个 |',
 '| `o{` / 0..N | 可选的一对多端 |',
 '| `|{` / 1..N | 至少一个的一对多端；本次仅逻辑图的有效订单明细 |',
 '| 实线 / `--` | 父外键组成子主键的识别联系 |',
 '| 虚线 / `..` | 非识别联系；不表示证据不确定或可空 |',
 '| PK / FK / UK | 主键/外键/单列唯一；复合唯一必须整体看实体清单 |',
 '| required / nullable / computed | 非空/可空/计算属性；nullable可被CHECK按状态收紧 |',
 '| R编号 | 声明外键对应编号；逻辑图保留编号便于对照 |','',
 'SVG采用逐联系展开视图，左框为父实体，右框为子实体，箭头表示父到子展开方向；线旁左数字是每子对应父数，右数字是每父对应子数。重复端点均为同一实体，不增加实体数。这样34条边不会互相遮挡；下方Mermaid采用共享实体节点，便于看整体连接拓扑。两种视图的联系完全相同。R26/27在Mermaid以一对多表示，并注明精确上限3/2；SVG与清单直接写0..3/0..2。条件参与、过滤唯一及互斥来源不能只看线型，必须结合规则表。','',
 '## 物理ER总览（实际DDL）','',
 '[查看SVG总览](diagrams/physical-overview.svg) · [编辑Mermaid总览](diagrams/physical-overview.mmd) · [编辑完整143属性图](diagrams/physical-full.mmd)','',
 '总览只展示标识键，避免字段挤占空间；完整属性图含20表全部143列，Recipe.Quantity、会员券状态、优惠金额等业务属性均保留于完整图与实体清单。','',
 '```mermaid',graph_mmd(all_ids).rstrip(),'```','',
 '## 分模块物理图','',
 '以下每条联系只分配给一个模块；跨模块父/子实体作为上下文重复显示，仍指同一实体。三图联系数8+12+14=34，合并与总览一致。']
for module,ids in modules.items():
    atlas += ['',f'### {module_labels[module]}（{len(ids)}条联系）','',
      f'[SVG图](diagrams/{module}.svg) · [可编辑Mermaid](diagrams/{module}.mmd)','',
      '```mermaid',graph_mmd(ids).rstrip(),'```']
atlas += ['', '## 逻辑ER：业务目标，不代表数据库已强制','',
 '[逻辑SVG](diagrams/logical.svg) · [逻辑Mermaid图源](diagrams/logical.mmd)','',
 '仍保留20个业务实体，使用原名便于追溯。R22/23的会员/券规则归属从已发会员券推导，不再作为相互独立的直接关系；兑换事件保留，不消失。图中SalesOrder在R12的1..N范围特指已生效的完整订单；组装中的草稿可以暂时零行。其余条件参与必须与下表一起理解，不能用一条全局线表达互斥业务子集。','',
 '| 逻辑目标/条件参与 | 实际差异与编号 |','| --- | --- |',
 '| 可售SKU：完整配方1..N，配方所需物料须恰有库存1..1；主数据草稿仍允许0 | BR07 / I01，物理图不保证父端必有子 |',
 '| 有效订单明细1..N，匿名柜台会员0..1，线上会员1..1 | BR04/05/08；只有线上会员条件已由CHECK保证 |',
 '| 配送有效订单任务1..1，自提订单任务0；已指派后的任务骑手1..1且有资格 | BR35/36 / I01/I09，跨表履约和资格未强制 |',
 '| 有销售优惠时使用记录1..1；活动/券来源恰选一个并与订单一致 | BR13/14 / I04，表内互斥已保证，订单整体未保证 |',
 '| 成功充值产生本金入账，赠送为0时可无赠送流水；付款/退款及完成计分与来源保持同会员 | BR19–23/37–40 / I02/I07，数量、金额及原子维护需统一事务入口 |',
 '| 成功兑换的发券与扣分同时存在；是否允许同规则重复领券及同券多兑换需确认 | BR16/39/40 / I05，故不擅将R24改成已保证1:1 |',
 '| 顾客取消、制作、配送、商家异常与退款遵守状态转换；保留历史与审批事件 | BR25–44 / I06/I08–10，不能由状态枚举证明 |','',
 '待确认的本金/赠送顺序、积分比例/有效期、券恢复及优惠叠加另见BR47–56，不把推荐方案虚构为结构。新增积分意愿、操作事件、岗位关系等建议见问题清单，不作为现存实体混入物理图。','',
 '```mermaid',graph_mmd(all_ids,logical=True).rstrip(),'```','',
 '## 如何解释这套模型','',
 '按[设计思路与答辩](design-rationale.md)讲解，从SKU与配方、多对多关联实体、弱实体、最小/最大参与，到复合外键、自关联、条件来源、快照与汇总，最后对照问题清单说明未实现规则。']
(OUT/'diagrams.md').write_text(('\n'.join(atlas)+'\n').replace('](diagrams/','](../diagrams/').replace('](design-rationale.md)','](README.md)'),encoding='utf-8')

rel=['# 联系清单：34 条声明外键', '',
 '列方向固定：**每条子记录→父记录数**与**每条父记录→子记录数**。两列均写最小..最大，避免把父端必须被引用误读出来。所有父端最小值在实际 DDL 中均为0；最大值从子外键是否唯一判断。复合外键作为一条联系计数。', '',
 '| 编号 | 业务联系 | 父端点 ← 子端点/字段 | 子→父 | 父→子 | D依据及C/U差异 |',
 '| --- | --- | --- | --- | --- | --- |']
for i,(p,c,f,opt) in enumerate(edges,1):
    parent_cols=','.join(keys[p]) if i!=11 else 'MemberCouponID,MemberID'
    start=line_number(schema,f'CREATE TABLE dbo.{c} (')
    null='可空FK' if opt else '非空FK'
    unique='；该外键即子PK' if one_child(p,c,f) else '；子FK非全局唯一'
    maximum='0..1' if one_child(p,c,f) else '0..3' if i==26 else '0..2' if i==27 else '0..N'
    rel.append(f'| R{i:02} | {names[i-1]} | {p}.({parent_cols}) ← {c}.({f}) | {"0..1" if opt else "1..1"} | {maximum} | D：[{c} DDL](../../../sql/01-schema.sql#L{start})，{null}{unique}。{conditions[i]} |')
rel += ['', '## 多对多、重复路径与高阶联系', '',
 'Recipe实现Product–Ingredient的M:N，联合主键保留Quantity；StockReservation实现SalesOrder–Ingredient的M:N，联合候选键保留数量与生命周期；MemberCoupon实现Member–Coupon的M:N，但同会员同规则限一张并保留实例状态。OrderItem是订单–商品的关联弱实体，可用多个行号重复同商品，不设(OrderID,ProductID)唯一。', '',
 'SalesOrder既关联Member，又通过复合FK关联MemberCoupon，是两条用途不同的联系。订单头的券与OrderPromotionUsage的券是两条不同路径，不能合并掩盖未校验的一致性。StockMovement与StockReservation都引用Ingredient，但没有直接引用Stock；共用字段名不能创造额外FK。', '',
 'Payment自关联只表示原记录存在。StockMovement与PointExchange保留事件主键及所有参与方，不将同一事件拆成无标识的多个独立二元关系。未发现额外已声明的三元约束或无目标外键的type+id多态关联；来源选择与ADJUST例外见BR22/38。', '',
 '所有FK未声明ON DELETE/ON UPDATE，默认NO ACTION；有引用的父键删除/修改会被阻止，无引用父记录和先删除子记录仍可删。历史保护另见BR44。']
(OUT/'relationships.md').write_text('\n'.join(rel)+'\n',encoding='utf-8')

entity=['# 实体清单与完整属性（20表）','',
 'PK为选定主键；下列候选键均按完整字段组理解，主键也属于候选键。可空过滤唯一不是全关系候选键；超码不是最小候选键。所有编号int主键只保证非空唯一，不普遍保证正数。计算列的空值元数据与一般NOT NULL声明分开记录。','',
 '| 表 | 业务含义 | 标识/边界 |','| --- | --- | --- |']
for name in tables: entity.append(f'| {name} | {meaning[name][0]} | {meaning[name][1]} |')
for name,cols in tables.items():
    start=line_number(schema,f'CREATE TABLE dbo.{name} (')
    entity += ['',f'## {name}：{meaning[name][0]}','',
      f'依据：[{name}建表](../../../sql/01-schema.sql#L{start})。主键 `({",".join(keys[name])})`。']
    us=unique_sets(name)
    candidates=[u for u in us if not any(set(k.split(','))<set(u.split(',')) for k in [','.join(keys[name])]+us)]
    entity.append('其他最小候选键：'+('；'.join('`('+u+')`' for u in candidates) if candidates else '无其他声明')+'。')
    if name=='MemberCoupon': entity.append('`(MemberCouponID,MemberID)` 是支持复合外键的唯一超码，非最小候选键。')
    entity += ['', '| 属性 | SQL类型 | 空值/计算 | 键标记（复合键整体见上文） | 默认表达式 |',
               '| --- | --- | --- | --- | --- |']
    for col,typ,uk,fk in cols:
        part=next(p.strip() for p in split_columns(bodies[name]) if re.match(re.escape(col)+r'\s',p.strip()))
        computed=bool(re.match(r'\w+\s+AS\s',part))
        nullable='计算列，未声明NOT NULL' if computed else ('NOT NULL' if 'NOT NULL' in part else 'NULL')
        flags=('PK ' if col in keys[name] else '')+('FK ' if fk else '')+('单列UK' if uk else '')
        default=re.search(r'\bDEFAULT\s+(.+?)(?:\s+(?:REFERENCES|UNIQUE|PRIMARY)|$)',part,re.S)
        entity.append(f'| {col} | {typ} | {nullable} | {flags or "—"} | `{default[1]}` |' if default else f'| {col} | {typ} | {nullable} | {flags or "—"} | — |')
    if name=='SalesOrder': entity.append('\n计算：`Payable = GoodsAmount - DiscountAmount + DeliveryFee`，PERSISTED；SQL Server历史元数据精度decimal(12,2)。')
    if name=='OrderItem': entity.append('\n计算：`LineAmount = Quantity * UnitPrice`，PERSISTED；SQL Server历史元数据精度decimal(21,2)。')
    entity += ['', '### 表内业务约束原式','']
    stmt=re.search(r'ALTER TABLE dbo\.'+name+r' ADD (.*?);',checks,re.S)
    if stmt: entity.extend(['```sql',stmt[0],'```'])
    else: entity.append('无额外命名CHECK；类型/非空/键约束见属性和建表。')
    indexes=re.findall(r'CREATE UNIQUE INDEX \w+ ON dbo\.'+name+r'\([^;]+;',schema,re.S)
    if indexes: entity.extend(['','过滤唯一索引（只保证过滤子集）：','```sql','\n'.join(indexes),'```'])
    refs=[f'R{i:02}' for i,e in enumerate(edges,1) if name in e[:2]]
    entity.append('\n联系索引：'+', '.join(refs)+'；外键详细字段和参与条件见[联系表](relationships.md)。')
(OUT/'entities.md').write_text('\n'.join(entity)+'\n',encoding='utf-8')

# Independent saved server metadata checks (not today's live database).
saved_path=ROOT/'result/stage2/migration/evidence/er-schema-check.json'
saved=json.loads(saved_path.read_text(encoding='utf-8-sig'))['v01']
expected={n:[[c,t] for c,t,u,f in cols] for n,cols in tables.items()}
assert saved['columns']==expected, 'Saved v0.1 columns/types differ'
assert saved['primaryKeys']==keys, 'Saved v0.1 primary keys differ'
assert sorted(saved['foreignKeys'])==sorted([[p,c,f] for p,c,f,o in edges]), 'Saved v0.1 FKs differ'
entity_text=(OUT/'entities.md').read_text(encoding='utf-8')
assert all(c in entity_text for c in re.findall(r'CONSTRAINT (CK_\w+) CHECK',checks))
assert all(i in entity_text for i in re.findall(r'CREATE UNIQUE INDEX (\w+)',schema))
logical_text=(DIA/'logical.mmd').read_text(encoding='utf-8')
assert set(re.findall(r'^    (\w+) \{',logical_text,re.M))==set(tables)
assert [int(n) for n in re.findall(r': "R(\d+) ',logical_text)]==[i for i in all_ids if i not in (22,23)]
assigned=[i for ids in modules.values() for i in ids]
assert sorted(assigned)==all_ids, 'Missing or duplicate module relationship'
for stem,ids in [('physical-full',all_ids),('physical-overview',all_ids)]+list(modules.items()):
    content=(DIA/f'{stem}.mmd').read_text(encoding='utf-8')
    found=[int(n) for n in re.findall(r': "R(\d+) ',content)]
    assert found==ids, f'{stem}: relation coverage differs'
    assert set(re.findall(r'^    (\w+) \{',content,re.M))==({*tables} if len(ids)==34 else {n for i in ids for n in edges[i-1][:2]})
    if stem=='physical-full':
        for name,body in re.findall(r'^    (\w+) \{\n(.*?)^    \}',content,re.M|re.S):
            assert [line.split()[1] for line in body.splitlines()]==[c[0] for c in tables[name]]
rule_text=(OUT/'rules.md').read_text(encoding='utf-8')
rule_ids=re.findall(r'^\| (BR\d+) \|',rule_text,re.M)
assert rule_ids==[f'BR{i:02}' for i in range(1,57)], 'Rule numbering differs'
issue_text=(OUT/'issues.md').read_text(encoding='utf-8')
assert re.findall(r'^\| (I\d+) \|',issue_text,re.M)==[f'I{i:02}' for i in range(1,13)]
report={
 'baseline':'v0.1 = sql/01-schema.sql + sql/constraint.sql',
 'status':'PASSED_STATIC_AND_HISTORICAL_METADATA_CHECKS',
 'liveDatabaseStatus':'NOT_VERIFIED: .\\SQLEXPRESS connection failed in this session',
 'tables':len(tables),'columns':sum(map(len,tables.values())), 'foreignKeys':len(edges),
 'primaryKeys':keys,'uniqueConstraints':{n:unique_sets(n) for n in tables},
 'checkConstraints':re.findall(r'CONSTRAINT (CK_\w+) CHECK',checks),
 'filteredUniqueIndexes':re.findall(r'CREATE UNIQUE INDEX (\w+)',schema),
 'modules':modules,'rules':rule_ids,'issues':[f'I{i:02}' for i in range(1,13)],
 'historicalMetadataSource':str(saved_path.relative_to(ROOT)).replace('\\','/'),
 'sourceSHA256':{p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in ['sql/01-schema.sql','sql/constraint.sql','docs/stage1/business.md','sql/services.sql','sql/cancellation.sql','sql/crud.sql','sql/test.sql','sql/query.sql','sql/view.sql','sql/role.sql','sql/02-seed.sql','sql/migration.sql','sql/tools/build-week5-er.py','sql/week5-audit.sql']},
 'assertions':['20 tables, all columns and 34 FKs match saved v01 SQL Server metadata',
 'all diagram modules partition the 34 relationship IDs exactly once',
 'full and overview diagrams have all 20 entities and 34 edges',
 'all full-diagram attribute names match parsed DDL',
 '56 unique rules and 12 unique issues have contiguous IDs',
 'all 29 CHECK constraints and all 5 filtered unique indexes are documented',
 'logical diagram has the same 20 entities and exactly 32 documented conceptual relationships'],
}
(OUT/'coverage.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(f'PASS: {report["tables"]} tables / {report["columns"]} columns / 34 FKs; 56 rules, 12 issues. Live DB NOT verified.')
