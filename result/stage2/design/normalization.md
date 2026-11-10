> 本文件保留第六周完整规范化分析；原docs副本清理后，以本文件作为该分析的统一入口。历史承接表链接已改为现存原问题清单，具体处置范围见完整阶段报告。当前应用进展见[完整阶段报告](../../../docs/stage2_report.md)。

# 第六周：函数依赖、规范化与 v1.0 迁移报告

## 1. 设计思路与基线

按《第六周任务讲解》的六项任务顺序完成：确认基线→函数依赖和异常→范式判断→分解与冗余取舍→迁移→回归及文档同步。2026-10-14改以重做后的[第五周清单](../../../docs/design/README.md)为起点，承接20表143列34外键、BR01—BR56及I01—I12，旧图只作历史对照。详见[原问题清单](../../../docs/design/issues.md)。v0.1 的 20 张表、全部字段和键以 [原数据字典](../../../docs/data-dictionary.md) 和 `sql/01-schema.sql` 为准；[ER 图与业务规则](../../../docs/er-model.md) 同时给出迁移前后模型。

本次重点处理 PointExchange 中 `MemberCouponID → MemberID, CouponID`。其余关系按业务语义审查后保留。商品名称、成交价和配送地址属于历史事实，不能从当前基础资料反推；不为减少表面重复而删除快照。余额、积分、库存和订单金额汇总属于有维护成本的冗余，明确其一致性边界，不声称全库已经严格满足 3NF。

2026-10-10 在本机 SQL Server Express 创建独立 v0.1 基线，以 COPY_ONLY + CHECKSUM 备份并还原为 v1.0 工作副本；没有将删库重建当作迁移。原始脚本与原有结果均保留。[旧版历史证据](../../../archive/stage2/migration/TeaShopWeek6_20261010_Final/README.md) 保存备份、迁移前查询、迁移后查询、预期/实际值、脚本哈希及失败恢复实验。

## 2. 函数依赖分析方法

以下 `K → 其余存储属性` 代表以表内每个候选码 K 分别决定其他属性；候选码须最小、唯一且非空，不能只检查主码。FD 来自业务规则和约束，不由样例唯一性推出。可空外部参考号、仅成功状态唯一的 `(OrderID,Kind)` 等是条件唯一性，不当作全关系候选码。`MemberCouponID,MemberID` 为联合外码提供唯一超码，因 MemberCouponID 已唯一，不是候选码。

1NF 按本项目域解释：Sugar、Temperature、Phone、Job 都存一个值；地址与备注是单个业务文本，并非逗号列表。Employee.Job 表示主要岗位，实际数据库角色成员关系另存于 SQL Server 系统目录，不将多个岗位拼成一个字段。所有表满足此口径的 1NF。

2NF 要对全部候选码检查部分依赖；单属性候选码的关系不存在对该码的部分依赖，仍须检查其他联合候选码。3NF 对每个非平凡 FD `X → A` 要求 X 为超码或 A 为主属性；计算列和条件依赖另行说明。

## 3. 逐表候选码、FD、范式及异常

本表覆盖全部 20 张 v0.1 业务表。PK/FK 和全量属性参见字典与 ER 模型；“保留”只表示本周重构选择，并不否认明确列出的冗余。

| 表 | 候选码与主要 FD | 范式依据和本周决定 | 插入／修改／删除异常分析与例子 |
| --- | --- | --- | --- |
| Product | ProductID；ProductCode。各码 → ProductName,CupSize,Price,IsActive | 1NF/2NF/3NF；没有类别编号及类别名称字段，不能虚构类别分解；保留 | 可先建未售商品；改菜单价只改一行；删某条订单不删商品。名称不唯一，同名中/大杯不推出 ProductName → Price |
| Ingredient | IngredientID；IngredientName。各码 → 其余属性 | 1NF/2NF/3NF；保留 | 物料无需商品即可建立；单位只维护一处；删配方不丢物料。Unit 不决定 IngredientName |
| Recipe | (ProductID,IngredientID) → Quantity | 两侧 ID 单独均不决定 Quantity，满足 2NF；主要决定因素为联合码，3NF；保留 | 可配置尚未销售商品；改商品1茶汤用量只改该组合；删一条配方不删商品或原料 |
| Stock | IngredientID → OnHand,Reserved | 表内主要 FD 满足 3NF；数值是跨表汇总缓存，保留 | 可先设零库存；有流水时只改 OnHand 会与流水失配；清库存行不会删除历史流水，但不允许以删除代替出库 |
| Employee | EmployeeID；EmployeeCode。各码 → EmployeeName,Job,IsActive | 1NF/2NF/3NF；保留 | 新员工不依赖订单；改姓名一处；历史订单引用时不能删员工，用停用。Job 不决定姓名 |
| Member | MemberID；MemberCode；Phone。各码 → DisplayName,Balance,Points 等 | 1NF/2NF/3NF（表内 FD）；余额和积分为跨表冗余汇总，保留 | 可注册零余额会员；单改 Balance 会与流水不符；引用存在时不能删会员。姓名不是候选码 |
| Coupon | CouponID → CouponName,MinimumAmount,DiscountAmount,StartsAt,ExpiresAt | 1NF/2NF/3NF；名称不唯一，保留 | 券规则无需已发券即可创建；规则变更不应任意改变已发行权益；删一张会员券不删规则 |
| Promotion | PromotionID；PromotionCode。各码 → 其余属性 | 1NF/2NF/3NF；PromotionType 不决定折扣率或有效期，保留 | 可预建未来活动；改活动名称不应覆盖订单优惠快照；已有交易引用时停用而非删除 |
| MemberCoupon | MemberCouponID；(MemberID,CouponID)。各码 → Status 等 | Status 依赖完整联合候选码，无部分依赖；3NF；保留 | 先发券后使用；一人同规则仅一张是 v0.1 的简化限制；删除兑换不应删除券实例。v1.0 对已兑换实例禁止改归属/规则 |
| RechargeRecord | RechargeID；RechargeNo。各码 → 其余属性；非 NULL ExternalReferenceNo 条件唯一 | 1NF/2NF/3NF；充值本金/赠送为当次事实，不从当前活动重算；保留 | 可插待支付且外部号为空的请求；成功与流水须同事务；删失败请求不删除会员或活动，成功历史保留 |
| SalesOrder | OrderID；OrderNo。各码 → 其余属性；非空 MemberCouponID → MemberID（归属规则）；金额三项 → Payable | 存储基础属性满足 2NF；用券子集存在非码决定非主属性的冗余；含 Payable 的完整输出也有非码计算 FD，不能称严格 3NF；保留 | 非会员订单可插；用券时不能独立改持有人，已有联合 FK；单改 GoodsAmount 会与明细不符；删明细不会自动重算头金额 |
| OrderItem | (OrderID,LineNumber) → 其余属性；Quantity,UnitPrice → LineAmount | 无 OrderID 或 LineNumber 的部分依赖；非计算历史基础属性为 3NF，包含计算列的扩展关系不严格 3NF；保留 | 联合码允许同商品多行不同糖温；改当前菜单不会改历史价；删历史最后一行会丢交易事实，不能以此表示退款 |
| OrderPromotionUsage | OrderID → PromotionID,MemberCouponID,SourceType,PromotionNameSnapshot,DiscountAmount,AppliedAt | 1NF/2NF/3NF（按历史快照语义）；保留 | 无实际订单时无需生成优惠使用；当前活动名变化不覆盖快照；删使用记录不删优惠规则；跨表 DiscountAmount 必须对账 |
| Payment | PaymentID；ReferenceNo。各码 → 其余属性；成功子集 (OrderID,Kind) 唯一 | 1NF/2NF；按支付尝试记录的表内 FD 为 3NF；退款同订单/渠道是额外跨行规则，现 FK 只保证原支付存在；保留 | 可记失败/待核对尝试；状态更改须核对唯一成功记录；删支付不删订单，但会破坏资金证据，不能直接删除历史 |
| WalletLedger | WalletID；ReferenceNo。各码 → 其余属性；非空 RechargeID → MemberID，会员订单的 OrderID → MemberID | 全部候选码为单属性，2NF；有效关联子集存在传递冗余，不声称严格 3NF；为会员账本查询保留 | 独立 ADJUST 可入账；若只改流水会员会错挂资金，现单列 FK 不够；删最后流水不删会员，但会破坏余额对账 |
| PointExchange | ExchangeID；ExchangeNo。各码 → 其余属性；MemberCouponID → MemberID,CouponID | 2NF；MemberCouponID 非超码，MemberID/CouponID 非主属性，违反 3NF；本周分解 | 插入须重复写归属/规则；原结构可写 (MemberID=1,CouponID=3,MemberCouponID=4)，各单列 FK 合法却与券4归属会员2矛盾；修正需要多处修改；删唯一兑换会丢兑换事实，但 MemberCoupon 仍保存券归属 |
| PointLedger | PointID → 其余属性；非空 ExchangeID → MemberID；会员订单 OrderID → MemberID | 全关系与条件子关系分开判断；REDEEM子关系中ExchangeID已是码，不能据该FD判其违反3NF。账本仍有跨表归属冗余，保留并重接外码；R26/R27精确上限为3/2条 | 调整可独立记录；单改 MemberID 可错挂积分，单列 FK 不保证归属；删兑换扣分会与会员积分不符 |
| Delivery | OrderID → Recipient,Phone,Address,RiderID,Status,PickedAt,DeliveredAt,ExceptionNote | 1NF/2NF/3NF（配送快照语义）；保留 | 仅配送订单需任务；同收件人可有不同地址，Recipient/Phone 都不决定 Address；改会员资料不覆盖历史地址；删配送事实不应删订单 |
| StockMovement | MovementID → IngredientID,Kind,Delta,OrderID,EmployeeID,Note,CreatedAt | 1NF/2NF/3NF；订单可耗多物料、经办可不同，不推出 OrderID → IngredientID/EmployeeID；保留 | 入库无订单也可记录；改 Delta 必须同步 OnHand；删最后一条流水不删物料，但无法解释库存余额 |
| StockReservation | ReservationID；(OrderID,IngredientID)。各码 → ReservedQuantity,Status,ReservedAt,ReleasedAt | 全联合候选码决定数量与生命周期，无部分依赖；3NF；保留 | 下单可先预留未耗用；只改状态而不改 Stock.Reserved 会失配；取消用 RELEASED 保留证据，不物理删除 |

条件依赖出现在允许 NULL 的业务关系上；传统关系范式不直接处理 SQL NULL。上述结论明确指出相关有效子关系的冗余，避免将过滤唯一索引误当全局候选码。若未来开放跨表写入接口，必须集中事务校验归属、状态、汇总与流水；本周没有宣称单列外码已解决所有跨表异常。

## 4. 分解方案、无损连接与依赖保持

令旧兑换关系为 `R(E, N, M, C, I, P, S, T)`，分别表示 ExchangeID、ExchangeNo、MemberID、CouponID、MemberCouponID、PointsCost、Status、ExchangedAt。主要 FD 为：`E → N,M,C,I,P,S,T`，`N → E,M,C,I,P,S,T`，`I → M,C`及`(M,C) → I`（后者来自MemberCoupon的联合候选码）。

目标关系：

- `PointExchangeEvent(E,N,I,P,S,T)`，候选码 E、N，I 外码指向 MemberCoupon。
- 已有 `MemberCoupon(I,M,C,Status)`，候选码 I、(M,C)。其投影 `(I,M,C)` 提供此次分解的归属映射，无需创建第二张映射表。
- `PointLedger.ExchangeID` 外码改指 PointExchangeEvent.ExchangeID。
- 旧表移至 `archive.PointExchange`，保留全部旧列和行，触发器拒绝写入。`dbo.PointExchange` 改为只读兼容视图，按旧列顺序还原查询结果。

**无损性证明：**分解交集为 I；`I → I,M,C`，I 是归属关系的码。按二元分解判据，交集决定其中一个子关系，故对满足这些 FD 的旧 R 无损。每个事件的 I 非空且有外码，父关系中 I 唯一，所以连接每个事件恰好得到一行，不产生伪元组；没有兑换的会员券在以事件为起点的连接中不产生额外事件。有限样例的 EXCEPT 和全行比较只是实现验证，不替代理论证明。

**依赖保持：**`E → N,I,P,S,T` 与 `N → E,I,P,S,T` 在事件表中，由两个候选码实施；`I → M,C`由MemberCoupon的I主码实施，`(M,C)→I`由其联合候选码实施。根据传递性可推出原 `E/N → M,C`，因此上述关键 FD 在投影依赖的闭包中保留。旧表各单列 FK 无法保证 I 对应的 M/C，迁移预检查先拒绝此类冲突；不能用联接悄悄丢弃或改写矛盾行。

新事件表在此 FD 集下满足 BCNF。归属和券规则不再重复存储。旧表 1 行→新事件 1 行，兼容视图仍 1 行，会员券仍 4 行；物理多出 1 行归档副本是证据保留，不是业务重复。dbo 活跃表仍 20 张（19 张原表 + 1 张新表），视图 10→11，archive 表 1 张，evidence 元数据表 2 张。

## 5. 保留的冗余、语义与维护方式

| 内容 | 保留原因 | 维护方式与边界 |
| --- | --- | --- |
| OrderItem 商品名称/规格/成交价 | 当时交易事实与当前菜单是不同时间语义；ProductID 不决定历史成交价 | 创建明细时写快照；菜单改价不更新历史。LineAmount 由计算列自动维护 |
| Delivery 地址、OrderPromotionUsage 名称/金额 | 配送与优惠实际发生时的事实 | 下单/用券事务写入；基础资料变化不覆盖历史 |
| SalesOrder 金额与券持有人 | 快速结算/列表；订单即便无券仍需会员关联 | 联合 FK 维护会员券归属；头金额与明细对账；Payable 计算列不可手工改 |
| Member.Balance/Points | 快速查个人资产 | 同事务写流水和汇总；回归用全数据保持及原有 test.sql 对账验证。本周不新增通用应用写入口 |
| Stock.OnHand/Reserved | 快速判断可售量 | OnHand 对库存流水，Reserved 对有效预留；同事务更新，不以删除历史释放库存 |
| WalletLedger/PointLedger.MemberID | 会员账本直接过滤与审计 | 属于有意保留的条件传递冗余，接口必须核对关联订单/充值/兑换持有人。当前单列 FK 仍不能阻止全部错挂，列为 v1.0 应用开发前的约束债务 |
| 兑换的会员券归属 | 归属必须保持历史身份稳定 | 新触发器禁止修改已关联兑换的 MemberCoupon.MemberID/CouponID；角色不能直接修改券实例。DBA 仍是高信任管理员 |

充值、支付、库存流水不能为了拼出一张“大业务表”合并；它们有独立生命周期和一对多基数。当前没有商品类别业务规则，不人为添加类别表，也不以自增码掩盖函数依赖。

## 6. 迁移步骤、冲突处理和恢复

1. 在维护窗口停止并发业务写入，检查数据库版本和权限。保存完整备份；自动工具创建独立 v0.1 数据库，执行原脚本并通过旧 test.sql。
2. COPY_ONLY/CHECKSUM 备份，RESTORE VERIFYONLY，再还原到全新数据库名及物理文件。对比原库与副本的结构、权限、全表数据签名。
3. 在还原副本执行 `week6-baseline.sql`，保存 20 个原关系与四类业务视图的完整有序 JSON、行数及权限快照，输出迁移前实际结果。
4. 执行 `migration.sql`：检查初始版本、重复键及券归属冲突→创建新事件表/码/外码/CHECK→投影搬迁→调整积分流水外码→旧表转 archive→建立兼容视图与保护触发器→无损重建检查→写版本记录。整个过程同一事务，源表加锁直到提交。
5. 执行 `regression.sql`，查看每项 Expected/Actual/Passed 和最后的成功标志；不能只看进程退出码或截图。
6. 更新字典、ER 图和 README；第7—9周新写入口使用 PointExchangeEvent，不再对旧 PointExchange 插入。

重复键或归属冲突一律停止；无自动删重、取第一条、强行改归属或跳过坏行。应在单独副本核对真实业务记录，经确认修复后重新备份再迁移。成功后脚本不可重复执行，重复运行报 56011。失败由 TRY/CATCH + XACT_ABORT 回滚 DDL/DML；基线捕获和预先存在的对象不在该事务中。若事务已提交后发现问题，保留失败目标库供排查，将备份还原为另一个新库并切回连接，不能只把 archive 表改名当成完整恢复。

本轮实际注入两种失败：错误兑换会员触发 56013；预先占用 archive 模式触发 56015，发生在创建新表、复制和重接 FK 后，验证回滚后旧表及旧 FK 恢复、新表不存在。实验清理只修复工作副本内的注入值和空模式，不操作基线库。

## 7. 实验过程与回归结论

本次对齐运行：`TeaShopWeek6_20261014_Aligned`，2026-10-14（北京时间）。95项回归通过（原79项＋第五周清单新增16项）；manifest 为 PASSED。此前调试失败及中间版本通过记录保留，不能替代最终脚本证据。

| 业务/结构项 | 迁移前基准／预期 | 迁移后实际 | 结论与差异解释 |
| --- | --- | --- | --- |
| 20 个原关系的主标识、外码列、全部值 | 有序 JSON 全行相等，行数相等 | 40 项计数/全行比较全通过 | 包括兑换通过视图还原的字段，未重新编号 |
| 订单明细 | 6 行、7 杯；历史单价/名称保持 | 6 行、7 杯，全行相等 | 6 行不是 6 杯，DEMO-001 数量为2 |
| 商品销量/原额 | Product1 4杯48元；Product2 1杯16元；Product3 2杯36元 | 完全相同 | 商品原额100元；不能当成订单实收 |
| 订单金额 | 商品100−优惠4.80+配送9=104.20元 | 104.20元；头/明细差异0 | 充值不计销售额 |
| 库存 | 茶汤8600、牛奶9050、杯具993；预留0 | 全行相同，库存与流水差异0 | 配方及18条预留历史保持 |
| 兑换/归属 | 1条兑换、4条会员券 | 1条新事件、1条兼容结果、4条会员券 | 额外1条 archive 行为原始证据，不计第二次兑换 |
| 会员资产 | 会员甲88元/45分，乙0元/24分 | 全行相同 | 没有因拆表重复发券或扣分 |
| 权限/成员关系 | 7角色、9演示用户，显式授权/角色成员不变 | 两项全量比较通过 | 新事件及归档未向经营角色开放 |
| 合法写入 | 新事件插入、修改、删除；兼容关联正确 | 3项通过，全部回滚 | 是结构写入测试，不代表完成了积分兑换业务事务 |
| 非法写入 | 外码547、数量547、重复业务号2627 | 预期错误码相同 | 新事件、积分流水、配方、订单明细均有反例 |
| 归档/券身份/兼容入口保护 | 旧表拒绝改写56016；已兑换券拒绝改归属56018；兼容视图拒写56019 | 均符合 | 防止新旧事实分叉、历史归属重定向或旧写入口继续使用 |
| 权限正反例 | 店长可改价、制作员可看队列；顾客/骑手各3条本人数据；6项越权229 | 均符合 | 队列0行因样例均已完成 |
| 失败恢复/重复运行 | 56013、56020、56015、56011 | 归属冲突、禁用约束、中途失败、重复运行均符合预期 | 外部运行工具另验，不混进95项回归计数 |
| 回归前后/基线前后 | 两组 snapshot 哈希相等 | 均相等 | 测试写入未残留，源基线未改动 |

## 8. 实验总结与下一阶段接口约定

函数依赖分析发现了“各列都满足外码，但列之间仍可矛盾”的实际问题。将会员券归属作为唯一来源后，兑换记录不再重复保存会员/券规则，理论上无损且保持主要依赖；回归证明此次搬迁没有改动当前业务事实。历史快照、计算列和汇总缓存分别说明其时间语义和维护成本，没有笼统称为必须删除的重复。

下一阶段应在一个受控事务内完成新事件、发券、扣分流水和会员积分汇总，使用参数化访问和授权入口；不能把本周的单表合法写入误称完整应用功能。旧 v0.1 `constraint.sql/services.sql/test.sql` 中涉及 PointExchange 的写入仅供旧库复现，不能原样用于 v1.0；使用新 regression.sql 验证 v1.0。小组成员仍需亲自运行并填写实际学习体会，AI 执行记录不冒充三位成员的人工验证。

## 9. 2026-10-14依据重做第五周的修订

本次权威输入为week5目录，全部I01—I12及关键BR/R已在[原问题清单](../../../docs/design/issues.md)逐项对应。新增16项只检查当前数据，不代表持续约束已经实现。I05仅解决归属冗余，未给事件MemberCouponID增加唯一，也未取消同会员同规则唯一；I03/I09/I11等待确认政策不回填或定案。

本次在新基线真实执行week5-audit，迁移预检20/143/34/29/5及FK/CHECK启用和受信任状态，并验证禁用CHECK时以56020拒绝迁移。新的[95项结果](../migration/evidence/README.md)含I01参与、I02对账、I04双来源/活动用途、I05归属、I07来源/成本、I08退款及R26/R27有限上限。零异常只表示样例一致；尤其无退款行时检查为空集。第五周当时现场连接失败事实保留，10月10日79项不是本次修订验证。

I04订单头与优惠使用的券/金额重复属于跨表权威来源问题，不直接构成某张表内的3NF反例。I08退款子关系在整单单渠道规则下有OriginalPaymentID决定订单/渠道/金额的条件依赖，仍缺正确目标与金额等约束，本周增加数据检查而不宣称已封装退款入口。
