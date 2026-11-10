"""Generate local, editable ER artifacts from the checked-in DDL (no network)."""
from pathlib import Path
import re
import html
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'docs' / 'diagrams'
OUT.mkdir(parents=True, exist_ok=True)

def split_columns(body):
    return re.split(r',\s*(?![^()]*\))', body)

source = (ROOT / 'sql/01-schema.sql').read_text(encoding='utf-8-sig')
tables = {}
keys = {}
edges = []
for name, body in re.findall(r'CREATE TABLE dbo\.(\w+)\s*\((.*?)\n\);', source, re.S):
    cols = []
    pk = re.search(r'PRIMARY KEY\(([^)]+)\)', body)
    keys[name] = [s.strip() for s in pk[1].split(',')] if pk else []
    for part in split_columns(body):
        part = part.strip()
        m = re.match(r'(\w+)\s+(int|varchar\(\d+\)|nvarchar\(\d+\)|decimal\(\d+,\d+\)|datetime2\(0\)|bit|AS)(?=\s|$)', part, re.I)
        if not m:
            continue
        col, typ = m[1], m[2]
        if typ == 'AS':
            typ = 'decimal(12,2)' if col == 'Payable' else 'decimal(21,2)'
        if 'PRIMARY KEY' in part:
            keys[name].append(col)
        ref = re.search(r'REFERENCES dbo\.(\w+)\(([^)]+)\)', part)
        if ref:
            edges.append((ref[1], name, col, 'NULL' in part and 'NOT NULL' not in part))
        cols.append((col, typ, 'UNIQUE' in part, bool(ref)))
    for child, parent, _ in re.findall(r'FOREIGN KEY\(([^)]+)\) REFERENCES dbo\.(\w+)\(([^)]+)\)', body):
        edges.append((parent, name, child.replace(' ', ''), True))
    tables[name] = cols
assert len(tables) == 20, len(tables)
assert len(tables['SalesOrder']) == 14, tables['SalesOrder']
assert len(tables['PointExchange']) == 8
for parent, child, foreign_columns, optional in edges:
    foreign_names = foreign_columns.split(',')
    tables[child] = [(n,t,u,f or n in foreign_names) for n,t,u,f in tables[child]]

# Business group layout; columns separate dense modules in the editable full diagram.
layout = [
    ['Product', 'Recipe', 'Ingredient', 'Stock', 'StockMovement'],
    ['Promotion', 'SalesOrder', 'OrderItem', 'Payment', 'StockReservation'],
    ['Employee', 'Delivery', 'OrderPromotionUsage', 'RechargeRecord', 'WalletLedger'],
    ['Member', 'Coupon', 'MemberCoupon', 'PointExchange', 'PointLedger'],
]

def generate(version):
    ts = {k:list(v) for k,v in tables.items()}
    ks = {k:list(v) for k,v in keys.items()}
    es = list(edges)
    if version == 'v1':
        ts['PointExchangeEvent'] = [c for c in ts.pop('PointExchange') if c[0] not in ('MemberID','CouponID')]
        ks['PointExchangeEvent'] = ks.pop('PointExchange')
        es = [(('PointExchangeEvent' if p == 'PointExchange' else p),
               ('PointExchangeEvent' if c == 'PointExchange' else c), f, opt)
              for p,c,f,opt in es if not (c == 'PointExchange' and p in ('Member','Coupon'))]
    mmd = ['erDiagram']
    for name, cols in ts.items():
        mmd.append(f'    {name} {{')
        for col,typ,unique,fk in cols:
            flags=[]
            if col in ks[name]: flags.append('PK')
            if fk or (name=='SalesOrder' and col in ('MemberCouponID','MemberID')): flags.append('FK')
            if unique: flags.append('UK')
            mmd.append(f'        {typ.replace(",", "_")} {col}'+(' '+','.join(flags) if flags else ''))
        mmd.append('    }')
    relation_rows=[]
    for idx,(parent,child,fk,optional) in enumerate(es,1):
        # All parent participation is optional: a master entity may have no child.
        one_child = child in ('Stock','Delivery','OrderPromotionUsage') and fk in ('IngredientID','OrderID')
        left = '|o' if optional else '||'
        right = 'o|' if one_child else 'o{'
        bound='0..1' if one_child else ('0..3' if child=='PointLedger' and fk=='OrderID' else ('0..2' if child=='PointLedger' and fk=='ExchangeID' else '0..N'))
        edge_label=fk+(f' max{bound[-1]}' if bound in ('0..2','0..3') else '')
        mmd.append(f'    {parent} {left}--{right} {child} : "{edge_label}"')
        relation_rows.append(f'| {idx} | {parent} | {child}.{fk} | {"0..1" if optional else "1"} | {bound} |')
    (OUT/f'er-{version}.mmd').write_text('\n'.join(mmd)+'\n',encoding='utf-8')
    (OUT/f'er-{version}-relations.md').write_text('| 编号 | 父实体 | 子实体外码 | 每个子实体关联的父实体数 | 每个父实体关联的子实体数 |\n| --- | --- | --- | --- | --- |\n'+'\n'.join(relation_rows)+'\n',encoding='utf-8')
    mx=ET.Element('mxfile',host='app.diagrams.net',version='24.7.17')
    dg=ET.SubElement(mx,'diagram',name=version+' full schema',id=version)
    model=ET.SubElement(dg,'mxGraphModel',dx='2200',dy='2600',grid='1',gridSize='10',page='1',pageWidth='2400',pageHeight='3000')
    root=ET.SubElement(model,'root')
    ET.SubElement(root,'mxCell',id='0'); ET.SubElement(root,'mxCell',id='1',parent='0')
    positions={}
    for x,colnames in enumerate(layout):
        for y,original in enumerate(colnames):
            name='PointExchangeEvent' if version=='v1' and original=='PointExchange' else original
            positions[name]=(80+540*x,180+520*y)
            attrs=[]
            for col,typ,unique,fk in ts[name]:
                marks=('PK ' if col in ks[name] else '')+('FK ' if fk else '')+('UK ' if unique else '')
                attrs.append(html.escape(f'{marks}{col} : {typ}'))
            label=f'<b>{name}</b><hr/>'+'<br/>'.join(attrs)
            cell=ET.SubElement(root,'mxCell',id=name,value=label,style='rounded=0;whiteSpace=wrap;html=1;align=left;verticalAlign=top;spacing=12;fillColor=#f1f7f4;strokeColor=#426856;fontFamily=Consolas;fontSize=14;',vertex='1',parent='1')
            px,py=positions[name]
            ET.SubElement(cell,'mxGeometry',x=str(px),y=str(py),width='410',height=str(60+24*len(attrs)),**{'as':'geometry'})
    for idx,(p,c,fk,optional) in enumerate(es,1):
        one=c in ('Stock','Delivery','OrderPromotionUsage') and fk in ('IngredientID','OrderID')
        bound='0..1' if one else ('0..3' if c=='PointLedger' and fk=='OrderID' else ('0..2' if c=='PointLedger' and fk=='ExchangeID' else '0..N'))
        label=f'{idx}. {fk} [{"0..1" if optional else "1"} : {bound}]'
        cell=ET.SubElement(root,'mxCell',id='edge'+str(idx),value=label,style='edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=none;startArrow=none;strokeColor=#71867b;fontSize=11;labelBackgroundColor=#ffffff;',edge='1',parent='1',source=p,target=c)
        ET.SubElement(cell,'mxGeometry',relative='1',**{'as':'geometry'})
    ET.indent(mx)
    ET.ElementTree(mx).write(OUT/f'er-{version}.drawio',encoding='utf-8',xml_declaration=True)
    # Static overview: full field detail lives in the drawio and Mermaid artifacts.
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="2300" height="3350" viewBox="0 0 2300 3350">',
         '<rect width="2300" height="3350" fill="#fbfcfa"/>',
         f'<text x="80" y="65" font-family="Arial" font-size="36" fill="#203d30">TEA SHOP / {version} ER MODEL</text>',
         '<text x="80" y="104" font-family="Arial" font-size="18" fill="#526359">20 active entities | Numbered FK links: full cardinality legend below | Editable source: .drawio / .mmd</text>']
    for idx,(p,c,fk,optional) in enumerate(es,1):
        x,y=positions[p]; a,b=positions[c]
        if p==c:
            path=f'M {x+410} {y+55} C {x+505} {y-35} {x+505} {y+180} {x+410} {y+130}'
            lx,ly=x+440,y+75
        else:
            x+=205;y+=145;a+=205;b+=145
            mid=(y+b)/2
            path=f'M {x} {y} C {x} {mid} {a} {mid} {a} {b}'
            lx,ly=(x+a)/2,(y+b)/2
        svg.append(f'<path d="{path}" stroke="#8d9d93" stroke-width="1.3" fill="none"/>')
        # Link numbers can be looked up without placing long labels over entity attributes.
        svg.append(f'<circle cx="{lx}" cy="{ly}" r="12" fill="white" stroke="#71867b"/><text x="{lx}" y="{ly+4}" text-anchor="middle" font-family="Arial" font-size="10">{idx}</text>')
    for name,(x,y) in positions.items():
        cols=ts[name];height=60+24*len(cols)
        svg.append(f'<rect x="{x}" y="{y}" width="410" height="{height}" fill="#f1f7f4" stroke="#426856" stroke-width="2"/>')
        svg.append(f'<rect x="{x}" y="{y}" width="410" height="42" fill="#203d30"/><text x="{x+14}" y="{y+28}" fill="white" font-family="Consolas,monospace" font-size="20">{name}</text>')
        for i,(col,typ,unique,fk) in enumerate(cols):
            marks=('PK ' if col in ks[name] else '')+('FK ' if fk else '')+('UK ' if unique else '')
            txt=html.escape(marks+col+' : '+typ)
            svg.append(f'<text x="{x+14}" y="{y+65+i*24}" fill="#203d30" font-family="Consolas,monospace" font-size="15">{txt}</text>')
    svg.append('<text x="80" y="2665" font-family="Arial" font-size="24" fill="#203d30">RELATIONSHIP LEGEND / Parent -&gt; Child.ForeignKey</text>')
    svg.append('<text x="80" y="2700" font-family="Arial" font-size="17" fill="#526359">[parents per child : children per parent] | Nullable FKs may be required in particular business states; see business rules.</text>')
    half=(len(es)+1)//2
    for idx,(p,c,fk,optional) in enumerate(es,1):
        one=c in ('Stock','Delivery','OrderPromotionUsage') and fk in ('IngredientID','OrderID')
        x=80 if idx<=half else 1200
        y=2745+31*((idx-1)%half)
        bound='0..1' if one else ('0..3' if c=='PointLedger' and fk=='OrderID' else ('0..2' if c=='PointLedger' and fk=='ExchangeID' else '0..N'))
        label=f'{idx:02d}  {p} -> {c}.{fk} [{"0..1" if optional else "1"} : {bound}]'
        svg.append(f'<text x="{x}" y="{y}" font-family="Consolas,monospace" font-size="16" fill="#203d30">{html.escape(label)}</text>')
    svg.append('</svg>')
    (OUT/f'er-{version}.svg').write_text('\n'.join(svg),encoding='utf-8')
    return '\n'.join(mmd),len(es)

old,oe=generate('v01');new,ne=generate('v1')
doc='''# ER 模型、参与约束与业务规则

第五周基准以重做后的[图册](design/diagrams.md)、[实体清单](design/entities.md)、[联系清单](design/relationships.md)为准，本页提供第六周目标图及历史对照，详见[清单承接表](design/issues.md)。每版均为20个活跃实体，归档和evidence元数据不作为业务实体。联合候选码须整体理解。Mermaid乌鸦脚不能表达精确有限上限，积分联系另标max3/max2，与第五周R26/R27一致。

## 可查看和编辑的图

| 版本 | 静态总图 | 可编辑文件 | 精确基数/外码对照 |
| --- | --- | --- | --- |
| v0.1（迁移前） | [矢量图片](diagrams/er-v01.svg) / [SVG总图](diagrams/er-v01.svg) | [draw.io](diagrams/er-v01.drawio) / [Mermaid源文件](diagrams/er-v01.mmd) | [逐联系基数](diagrams/er-v01-relations.md) |
| v1.0（迁移后） | [矢量图片](diagrams/er-v1.svg) / [SVG总图](diagrams/er-v1.svg) | [draw.io](diagrams/er-v1.drawio) / [Mermaid源文件](diagrams/er-v1.mmd) | [逐联系基数](diagrams/er-v1-relations.md) |

静态图用边编号对应联系表，避免长标签遮住字段；Mermaid版直接显示基数。draw.io 可导入本地文件调整连线路径。总图较大，查看时放大；下方嵌入完整Mermaid，支持它的Markdown查看器可直接渲染。

## 业务规则、基数与参与约束

1. Product与Ingredient通过Recipe构成M:N；每条配方必须关联一个商品及一个物料。父实体可暂时没有配方；“可售商品必须有完整配方”是业务校验，不是现有FK已强制的全参与。
2. Ingredient到Stock为1:0..1；Stock.IngredientID同时是PK/FK。业务要求销售时存在库存行，但数据库允许先建物料再建库存。
3. SalesOrder到OrderItem为1:0..N的DDL模型；业务要求有效订单至少一条明细，但普通FK不能阻止零明细订单。每条明细必须属于一个订单与一个商品。
4. 柜台订单可无会员；线上订单必须有会员（CHECK）。EmployeeID可空，订单无需强制收银员；Employee到Delivery的骑手关联可暂空，已指派/配送中/送达必须有骑手（CHECK）。
5. SalesOrder到Delivery和OrderPromotionUsage均为1:0..1；仅配送订单需要Delivery。当前没有跨表CHECK强制“履约方式与是否存在任务”双向一致，需事务入口校验。
6. Member到MemberCoupon与Coupon到MemberCoupon均为1:0..N，每个会员券实例必须有一个会员与一个规则。现有UNIQUE(MemberID,CouponID)限制同会员同规则一张券；这不是无限次领券模型。
7. SalesOrder使用MemberCoupon时通过联合外码(MemberCouponID,MemberID)核验归属；参与是可选。活动/券优惠二选一，由OrderPromotionUsage.CHECK保证两种来源的空值组合；优惠快照不随当前规则改动。
8. Payment原支付自关联可空：PAY必须为空，REFUND必须非空且不能指自身（CHECK）；每单最多一次成功支付/退款由过滤唯一索引保证，图中的1:N仍涵盖失败和待核对尝试。
9. StockReservation每个订单/物料仅一条（联合候选码），父订单可暂时没有预留；制作后CONSUMED，取消RELEASED。库存流水可不关联订单（入库/盘点），但物料与经办员工非空。
10. WalletLedger可关联订单或充值，PointLedger可关联订单或兑换，ADJUST允许更宽来源组合。结合Kind和过滤唯一索引，每订单最多3条积分流水、每兑换最多2条；不保证必有扣分或归属一致。跨表一致性缺口见I07。
11. v0.1的PointExchange直接关联会员、券规则和会员券，后三者可各自存在却互相矛盾。v1.0事件仅关联MemberCoupon，MemberID/CouponID通过其确定，PointLedger外码改指新事件。
12. 兑换与会员券是N:1的实际DDL模型，MemberCouponID在事件表不唯一。当前样例只有一次兑换不能证明1:1。已关联兑换的券归属/规则在v1.0不可改；发行身份与可变券状态分开理解。

图中的1或0..1表示每个子元组能关联多少个父元组；另一端0..N/0..1表示父元组能被多少子元组引用。可空联合外码按整体参与说明；约束可能再根据状态收紧空值，不在图中伪造全局NOT NULL。

## v0.1 问题清单与第六周处置

| 问题 | 处置 |
| --- | --- |
| 第五周已重做模型与清单 | 使用week5目录为权威基准，本页迁移前图只作历史对照；完整I01—I12处置见design/issues.md |
| PointExchange重复券归属/规则，单列FK允许矛盾 | 分解为事件+已有会员券；旧表归档，联接视图兼容读取 |
| 计算列、历史快照、跨表汇总被笼统视为同种冗余 | 分别说明时间语义、计算FD与事务维护成本 |
| WalletLedger/PointLedger等保留持有人冗余 | 明确为约束债务，后续统一事务入口校验；不冒称完全3NF |
| 订单至少一行、配送任务匹配等跨表参与约束未强制 | 区分DDL基数和业务规则，列入后续接口校验 |
| 原报告含旧编号链接 | 同步修正文档链接，并增加v1.0执行与结果入口 |

## 迁移前：v0.1

```mermaid
'''+old+'''
```

## 迁移后：v1.0

```mermaid
'''+new+'''
```

完整规范化证明见[第六周报告](../result/stage2/design/normalization.md)，字段变更见[v1.0字典](data-dictionary-v1.md)。图形可由`python sql/tools/build-er.py`离线重建。
'''
(ROOT/'docs/er-model.md').write_text(doc,encoding='utf-8')
print(f'Generated 20 entities per version; FK relationships: {oe} -> {ne}')
