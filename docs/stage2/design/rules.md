# 业务规则检查表（v0.1）

编号用于联系表和问题清单引用。D 表示 DDL+constraint 脚本保证；C 表示代码路径或业务说明支持；U 表示待确认。结论“部分”表示只落实了表内部分或演示路径，没有通用数据库保证。所有 CHECK 的完整原式列于[实体清单](entities.md)，所有唯一约束/过滤条件也在该页逐项保留。

## 已确定业务及结构规则

| 编号 | 业务预期规则 / 对应模型元素 | 实现位置与证据 | 检查结论及问题 |
| --- | --- | --- | --- |
| BR01 | 商品、库存、订单、明细、会员、员工及支付权益配送全部覆盖 | business §2.1(1–2)、§6；01-schema 的20表 | D/C：对象已覆盖；缺失属性及流程见 BR03、04、35、43、44 |
| BR02 | SKU、员工号、会员号、手机号、订单号、充值号、兑换号、资金参考号唯一 | 01-schema：各 PK/UNIQUE；充值外部参考号为过滤唯一索引 | D：已落实。显示名不唯一；可空外部参考号不是全关系候选键；编号正数不是普遍已实现规则 |
| BR03 | 线上首次登录自动建会员、已有会员不可重复注册 | business §2.1(3)、§4.4；Member.Phone UNIQUE | 部分 D/U：电话防重；未见登录入口、账号身份映射、注册时间/状态，不保证自动创建与并发注册流程（I09） |
| BR04 | 柜台可不关联会员；关联与积分意愿独立 | business §2.1(4–5)、§4.4；SalesOrder.MemberID NULL | 部分 D：允许匿名；没有积分意愿字段，无法持久区分关联但不计分（I03） |
| BR05 | 线上订单必须关联会员；用券必须识别本人 | CK_Order_Member；SalesOrder 的复合 FK | D：订单层保证。OrderPromotionUsage 单独填券存在旁路（I04） |
| BR06 | 商品售价正；配方耗用正；库存现存/预留非负且预留不超现存；资产非负 | CK_Product_Price、CK_Recipe_Quantity、CK_Stock_Balance、CK_Member_Assets | D：已落实表内范围；不保证流水汇总或本金/赠送分桶非负 |
| BR07 | 每个可售 SKU 具有配方，所需物料具有库存行 | Recipe FK；Stock PK/FK；services 的 Recipe missing/Insufficient stock 检查 | 部分 C：演示拦截无配方和缺库存，DDL 允许上架无配方、物料无库存（I01） |
| BR08 | 每个有效订单至少一条明细，可包含多杯 | OrderItem PK(OrderID,LineNumber)、Quantity CHECK；test：Order item totals | 部分 D/C：明细行和杯数可表达，DDL 允许空订单，测试是事后检查（I01） |
| BR09 | 明细数量/行号正；正常商品正单价，赠品零单价；糖温有限集合 | CK_Item_Values、CK_Item_Options | D：已落实；赠品是否同款同规格及每单一次未保证（BR51） |
| BR10 | 明细保留历史商品名/规格/成交价；订单保留优惠快照 | OrderItem 字段；OrderPromotionUsage 名称/金额/来源；view.v_OrderDetail 注释；business §4.5 | 部分 D/C：已存快照；缺折扣率、门槛等完整条件/版本，且可改写（I10） |
| BR11 | 订单商品额等于明细合计；优惠额等于使用记录；实付等于成功支付 | Payable/LineAmount 计算列；test 的三项对账 | 部分 D/C：行内计算自动；跨表等式仅断言，不是约束（I02） |
| BR12 | 金额非负、优惠不超商品额、自提配送费为零；完成时间不早于创建 | CK_Order_Amount/PickupFee/Completion | D：已落实表内条件；允许非完成状态也有 CompletedAt，零应付允许 |
| BR13 | 一单至多一种销售优惠，券与活动互斥 | OrderPromotionUsage.OrderID PK；CK_OrderPromotion_Values | 部分 D：至多一条使用记录且来源互斥；SalesOrder.MemberCouponID 与使用记录可不一致，不能保证业务整体只用一种优惠（I04） |
| BR14 | 券有效期/门槛/归属/状态正确才用；支付前占用、成功核销 | Coupon CHECK；SalesOrder 复合 FK；services 以锁读取 AVAILABLE、起止和门槛并更新状态；query Q3 | 部分 D/C：归属在订单 FK 保证；时间与门槛仅演示入口，其他写入可绕过；状态枚举不强制转移（I04、I06） |
| BR15 | 同一张券至多占用一个活动订单，历史取消/退款可保留引用 | UX_Order_ActiveCoupon（排除 CANCELLED/REFUNDED） | D：仅过滤集合内唯一；不能推出券—所有订单 1:1，也不验证券状态同步 |
| BR16 | 同一会员能否多次获得同规则券 | MemberCoupon UNIQUE(MemberID,CouponID)；业务未明确限领 | D 实际至多一张；业务 U。可能阻止复购兑换，需确认领券/批次规则（I05） |
| BR17 | 活动类型、适用商品与折扣率组合正确，开始早于结束 | CK_Promotion_Rule | D：DISCOUNT 必须商品和 0<率<1；BUY_ONE_GET_ONE 必须商品且率空；RECHARGE_BONUS 两者空。有效启用才使用未保证（I04） |
| BR18 | 充值本金正、赠送非负，成功有确认时间且时间顺序正确 | CK_Recharge_Values | D：已落实；SUCCESS 不强制有外部参考号；FAILED/VERIFYING 不强制 ConfirmedAt 空 |
| BR19 | 充值成功才加余额；失败不加，未知待核对，不重复入账 | RechargeNo UNIQUE、UX_Recharge_ExternalReference、WalletLedger.ReferenceNo UNIQUE；services 成功演示；business §2.1(8) | 部分 D/C：参考号防同号重复；不同参考号可重复记同充值，失败充值也可被记账（I07） |
| BR20 | 充值赠送引用正确活动，来源可追溯；本金与赠送区分 | RechargeRecord.PromotionID FK；BonusAmount；WalletLedger.FundingType/Kind | 部分 D：存在来源字段；未核活动类型/时效、赠送计算及分桶匹配；RECHARGE 可标 BONUS，BONUS 可标 PRINCIPAL（I07） |
| BR21 | 钱包支付必须关联正确会员且余额足够 | Member.Balance CHECK；services 带余额条件加锁扣款 | 部分 C/D：单演示防透支；Payment.BALANCE 可以属于匿名订单；WalletLedger.MemberID 可与订单/充值会员矛盾（I07） |
| BR22 | 充值、赠送、消费、退款、调整需流水，正负和来源正确 | CK_Wallet_Sign；WalletLedger 各 FK、ReferenceNo UNIQUE | 部分 D：非 ADJUST 的来源/正负正确；ADJUST 可双来源或无来源，原因/操作者缺失；无每业务每资金桶唯一（I07、I09） |
| BR23 | 总余额等于钱包流水合计；本金/赠送分别可核对 | test Wallet reconciliation；query Q5 | C：样例对账支持，无自动联动；Member 仅总余额，无分桶余额/退回原资金桶保证（I02、I07） |
| BR24 | 充值不是销售订单，不发消费积分、不入饮品收入 | RechargeRecord 独立；PointLedger 无充值 FK；v_DailySales 仅 COMPLETED SalesOrder | 部分 D/C：模型分离，统计排除；不能阻止管理连接错误插入任意积分调整 |
| BR25 | 付款成功才可制作；失败/待核对不得重复扣款 | Payment.Status CHECK；services 顺序；business §4.1 | 部分 C：演示顺序；订单状态与成功支付无跨表约束（I06） |
| BR26 | 每单最多一次成功付款及一次成功退款，请求参考号幂等 | UX_Payment_OneSuccess(OrderID,Kind) WHERE Status='SUCCESS'；ReferenceNo UNIQUE | D：已落实成功子集；不同参考号可创建多个未成功请求；跨表资金变更仍不由索引自动保证 |
| BR27 | 退款引用同单成功 PAY，渠道/金额应匹配，拒绝部分退款 | Payment 自 FK；CK_Payment_Original；services/cancellation 复制原支付 | 部分 D/C：只保证原记录存在、REFUND 非空且不直接自指；未保证同单、PAY、SUCCESS、等额/同渠道，也不防环（I08） |
| BR28 | 顾客整单取消仅 PENDING/PAID，任意杯制作后拒绝 | cancellation 状态锁检查及 MAKING 拒绝演示；business §2.1(10–11) | C：单事务路径；DDL 允许任意合法状态互改，无明细制作状态/开始时间（I06） |
| BR29 | 未付款取消不退款；已付款取消记录结果，释放未耗预留，不发积分 | cancellation 已付成功示例；StockReservation CHECK；business §4.6 | 部分 C：只演示已付成功路径；失败/待核对与取消关闭规则无统一实现（I06） |
| BR30 | 制作开始时预留转耗用，取消仅释放未耗用，不能重复扣/释放 | StockReservation UNIQUE(OrderID,IngredientID)、状态/时间 CHECK；services/cancellation 条件更新 | 部分 D/C：一对订单物料一行，状态条件保护演示；没有不可逆状态或业务耗用幂等键（I02、I06） |
| BR31 | 下单按配方汇总各商品需求，预留不足拒绝并发超售 | services 单 SKU @needed、Stock 加锁更新和行数检查；crud 单 SKU 演示 | C：仅证明固定路径；多商品聚合、配方版本/变更影响未有通用实现（I02、I10） |
| BR32 | 现存等于库存流水；预留等于 RESERVED 数量；可用=现存−预留 | CK_Stock_Balance；v_StockAvailable；test Stock/Reservation reconciliation | 部分 D/C：可用表达正确；两个跨表总量只是事后断言（I02） |
| BR33 | 入库/退回正、销售/损耗负、调整非零，保留物料/员工/时间/原因 | CK_Movement_Sign；StockMovement 非空字段 | D 表内范围；Note 空串仍合法，SALE 不强制 OrderID，未核员工资格/审批（I09） |
| BR34 | 损耗、盘点调整独立留痕；店长审批、低库存补货提示 | StockMovement.Kind/Note；query Q6 提示阈值；business §4.7 | 部分 C/D：可记流水和提示；缺盘点事件、审核人/结果/时间、可配置阈值；无自动采购属范围外（I09） |
| BR35 | 配送单有一任务，自提单无任务；保存本单收件快照和指派信息 | Delivery.OrderID PK/FK；business §4.3；services 配送路径 | 部分 D/C：每单至多一任务及快照；不保证配送必须/自提禁止，缺分配时间和服务范围判断（I01、I09） |
| BR36 | 已指派、配送中、送达必须骑手；送达有取餐/送达时间且顺序正确 | CK_Delivery_Rider/Time/Status | D：上述表内条件已落实；Employee FK 不保证 Job=RIDER/在职，状态与订单不联动（I06、I09） |
| BR37 | 订单完成才一次性发积分；柜台需独立积分意愿；取消不发 | PointLedger UX_OrderKind；services 完成后 EARN；cancellation 无积分断言 | 部分 D/C：同 OrderID+Kind 至多一行（所有关联订单记录）；不强制完成、会员匹配或线下意愿（I03、I07） |
| BR38 | 积分流水类型、来源和正负合理；积分余额等于合计 | CK_Point_Sign；test Points reconciliation | 部分 D/C：EARN/REVERSE/REDEEM 分支正确；ADJUST 可双来源/无来源，理由/时间/操作者缺失；总量无自动保证（I02、I09） |
| BR39 | 兑换扣分、发券原子完成，同次兑换不重复扣/发 | ExchangeNo UNIQUE、UX_PointLedger_ExchangeKind；seed 同事务插券/事件/REDEEM；business §2.1(7) | 部分 D/C：标识及某种流水唯一；没有通用兑换入口，不强制成功兑换必有扣分/发新券；不同事件可重复引用一张券（I05、I07） |
| BR40 | 兑换会员/券规则应等于所发券的归属/规则；流水会员与成本匹配 | PointExchange 三个独立 FK；PointsCost>0；migration 的冲突拒绝反证 | 未落实 D：FK 可分别合法但组合矛盾；未保证 Delta=-PointsCost、REDEEM.MemberID 正确（I05、I07） |
| BR41 | 订单状态仅允许枚举，完成有时间；支付/制作/配送分别表达阶段 | CK_Order_Status/Completion；Payment/Delivery 各自状态 | 部分 D：枚举已落实；无状态转移图约束，无独立制作异常/过程表，状态可跳转（I06） |
| BR42 | 商家异常与顾客取消区分，店长记原因、重做/重派/退款结果 | services 店长异常退款注释；Delivery.ExceptionNote；business §4.6 | 部分 C：只有演示口径；Payment 无审批者/原因，订单无异常类型/处理事件（I09） |
| BR43 | 关键操作留时间、操作人、原因和结果 | business §5–6；StockMovement 完整部分字段、Delivery 节点、Payment.CreatedAt | 部分 D：取消/退款结果时间、制作开始/结束、积分流水时间、审批追踪不完整（I09） |
| BR44 | 历史订单、快照、资金/积分/库存流水保留，停用代替删除 | FK 默认 NO ACTION；Product/Employee.IsActive；crud 注释仅删临时记录 | 部分 D/C：防悬空不等于防删除；按子先父后仍可删历史，快照可改，会员无软删除状态（I10） |
| BR45 | 员工可兼岗，岗位资格控制经办权限，DBA 为技术角色 | Employee.Job CHECK；role 的7类角色；business §1/§3 | 部分 D/C：主要岗位和课程权限已表达；缺员工—岗位 M:N、业务账号—员工映射及行级写入审批（I09） |
| BR46 | 顾客/骑手只看本人，制作员不读资金与地址；秘密资料不入库 | view 的 v_My*、v_MakingQueue；role 的授权和拒绝用例；business §3/§6 | C：课程用户命名只读隔离；非生产认证，未有业务应用写入口；没有支付密码/密钥字段 |

## 建议、待确认规则：不得升级为数据库事实

| 编号 | 业务建议 / 对应元素 | 实现位置与证据 | 检查结论与所需确认 |
| --- | --- | --- | --- |
| BR47 | 商品优惠后金额取整每元1分，不含运费/充值/赠送 | business §2.2/§7；test 的 FLOOR(GoodsAmount-DiscountAmount) | U/C：课程代码选择了此算法，但业务仍列待确认；无自动算分约束，赠送余额付款是否计分也未充分定义 |
| BR48 | 积分不过期，调整仅店长且必须原因；兑换成功不退积分 | business §2.2/§7；PointExchange 可 CANCELLED、PointLedger 无到期/原因字段 | U：未见过期/撤销流程；不能由枚举 CANCELLED 推出支持退积分 |
| BR49 | 先赠送后本金，余额不足不混合；赠送仅饮品、不过期、不可提现 | business §2.2/§7；WalletLedger.FundingType，services 默认本金扣款 | U：代码未实现赠送优先和原桶退款；单成功支付索引不等于业务分桶/提现规则（I07） |
| BR50 | 一单一种优惠；先折扣/买赠后判满减，运费不参与 | business §2.2/§7；OrderPromotionUsage 单行/互斥；services 按商品额校验券 | U/冲突线索：若“先折扣后用券”指同单叠加，与三选一冲突，必须确认含义；不能擅改物理图 |
| BR51 | 买赠指定同款同规格，每单一次，赠品0元且照常耗料 | business §2.2/§4.5/§7；Promotion 商品 FK、OrderItem.IsGift CHECK | U/部分 D：无购买行—赠品行对应、次数校验；seed 没有赠品也不能证明规则成立 |
| BR52 | 配方只随饮品规格变化，糖温备注不改用量 | business §2.2/§7；Recipe PK(ProductID,IngredientID) | U/C：当前模式吻合简化选择，但加料/糖温影响需确认，扩展时需配方版本或选项规则 |
| BR53 | 汇总库存，不做批次/效期/先进先出，过期按损耗 | business §2.2/§6/§7；Ingredient/Stock，无批次表 | U/C：范围选择可解释现状，若追溯要求改变需新增批次实体，不能猜出已有关系 |
| BR54 | 关联不计分时仍可用权益；用券/钱包不自动代表同意积分 | business §2.2/§4.4/§7 | U：待确认；模型缺意愿字段，确认后也需实现 BR04/37 |
| BR55 | 退款成功且券仍有效时恢复，其他情况失效或人工处理 | business §2.2/§7；services 无条件 AVAILABLE | U/C：演示恢复不能证明所有退款均可恢复；需确认过期和已用券情形（I04、I06） |
| BR56 | 完成后投诉退款、重做、重新配送如何审批及冲回权益 | business §2.2/§7；services 完成后退款并冲积分 | U/C：演示是一种方案，没有完整审批、原因或多次重派历史；Delivery 单行需另建事件表 |

## 原业务材料覆盖索引

`business.md` §2.1 的12条依次对应：1→BR01/05/35；2→BR01；3→BR03；4→BR04；5→BR04/05/21；6→BR37；7→BR39/40；8→BR18–20；9→BR21–24；10→BR28/29；11→BR08/27/28；12→BR30–34。

§2.2 的12项依次对应：积分基数→BR47；有效期→BR48；退换→BR48；消费顺序→BR49；赠送余额→BR49；储值退款→BR49/56；叠加→BR13/50；计算→BR50；买赠→BR51；配方→BR52；批次→BR53；商家异常→BR42/56。该节末尾四个疑问见 BR54/55/56。

§3 岗位与权限→BR45/46；§4.1–4.7 流程→BR03–43；§5 状态→BR25–30/36/41–43；§6 数据边界→BR01/03/10/20/22/34/35/43/44/46/53；§7 的10项待确认依次→BR47、48、54、49、49、50、51、55、56、52/53。业务要求登记骑手分配时间、制作进度和异常等额外字段均已在 BR35/41–43 登记，未因本次没有新增表而略去。

路径简称均相对仓库根目录：business=`docs/stage1/business.md`；01-schema/constraint/services/cancellation/test/query/view/role/crud/seed/migration=`sql/`内同名文件（seed=`02-seed.sql`）。[覆盖页](README.md)提供可点击定位入口。
