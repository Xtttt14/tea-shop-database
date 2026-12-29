# 应用增量数据设计：字段必要性、唯一来源与范式

本页对应精简后的实际结构。原20张业务表及其v1.0字段不变，新增6张app表；其中AccessTicket是短时技术身份凭据，不计为奶茶经营实体。原20表全字段继续以[原字典](../../stage1/data-dictionary.md)及[v1.0差异](../data-dictionary-v1.md)为准。

## 1. 原设计为什么没有这些字段

第1—6周主要交付经营关系、约束、视图及数据库演示用户。SQL示例在管理连接中串行执行，以固定ID、事务回滚和WITHOUT LOGIN用户演示权限，不涉及HTTP登录会话、重复点击、跨页面并发编辑和共享数据库连接中的终端用户身份。

因此存在两类缺口：

1. 进入Web运行后才产生的技术事实：账号凭据、账号状态、显式能力、请求幂等键、并发版本、操作请求ID和短时数据库身份凭据。
2. 原业务已要求但原模型缺失的事实：柜台本单积分意愿及当时发分规则、谁执行制作/取消/交付。第五周I03/I09及第六周承接表已登记这些缺口，不是通过规范化拆表就能自动获得的数据。

新增字段不能因为“方便”复制已有当前资料；每一项必须是独立事实、技术控制值或明确的历史快照。以下逐字段说明原因。

## 2. app.AppAccount：应用账号（8字段）

| 字段 | 类型/键/默认 | 为什么需要 | 原设计为何没有/为什么不复用现有字段 |
| --- | --- | --- | --- |
| AccountID | int IDENTITY PK | 稳定登录主体，供权限、请求和事件引用 | MemberID/EmployeeID属于不同业务实体，不能拿一个可空业务编号兼任全体用户身份 |
| LoginName | nvarchar(80) NOT NULL UNIQUE | 唯一登录名 | 手机是会员当前服务资料；员工工号/会员号也不是统一登录凭据；修改电话不能改变账号 |
| PasswordHash | nvarchar(255) NOT NULL | 验证密码，禁止保存明文 | 原SQL权限实验无需网页登录，既有Member/Employee不应混入密码 |
| AccountType | varchar(12) NOT NULL；CUSTOMER/EMPLOYEE | 区分顾客建档路径与员工身份，未绑定会员的账号也有确定类别 | Employee.Job是经营岗位；MemberID可空时无法仅凭关联推断尚未建档的账号种类 |
| MemberID | int NULL FK→Member；非空过滤唯一 | 将顾客账号唯一绑定会员资料 | 这是账号到会员的关系，不是复制会员资料；首次登录之前可空，认证完成前必须绑定 |
| EmployeeID | int NULL FK→Employee；非空过滤唯一 | 将员工账号绑定在职员工 | 原数据库用户只有演示名称，没有实际Web账号到员工的关系 |
| IsActive | bit NOT NULL DEFAULT 1 | 可单独停用登录账号 | 员工在职状态与账号冻结不同；会员表也没有统一登录开关 |
| CreatedAt | datetime2(0) NOT NULL DEFAULT SYSDATETIME() | 账号建立时间，用于认证生命周期追溯 | 这是账号注册时间，不冒充Member创建时间或订单时间；原模型没有Web账号 |

CHECK：顾客不能绑定Employee；员工必须绑定Employee且不能绑定Member。触发器禁止改变AccountType/EmployeeID，已绑定的MemberID不能换人；新顾客允许MemberID从NULL首次绑定一次。换人必须新建账号，旧操作的ActorAccountID始终指向同一主体。

### 唯一资料来源和首次会员建立

- 删除AppAccount.Phone/DisplayName。称呼、联系方式只在Member保存。
- 建立账号仅保存登录凭据。首次认证成功时由页面提交称呼/联系方式，业务事务创建Member并绑定账号；未认证的会员资料不落库为第二份长期副本。
- 新顾客页面建凭据后自动发起首次登录，资料仅作为该次输入传入；后来再登录的已绑定账号不需要重复提交资料。
- 未完成首次建档的账号再次登录时明确提示补充资料。已有Member电话不能被陌生账号自动认领；需要受控核验绑定。
- 已绑定账号显示称呼、会员查询等统一从Member读取。Member改电话不需要同步更新账号表，也不会被旧账号电话索引错误占用。

## 3. app.AccountPermission：实际能力（2字段）

| 字段 | 类型/键 | 为什么需要 | 原设计为何没有 |
| --- | --- | --- | --- |
| AccountID | int FK→AppAccount；联合PK | 指定被授权账号 | 原SQL角色针对数据库用户，不能直接代表Web登录主体 |
| PermissionCode | varchar(20)；联合PK；CASHIER/MAKE/MANAGE | 记录收银、制作、经营管理的独立授权及兼岗 | Employee.Job只保存主要岗位，原文明确兼岗需要以后扩展；不能用单值Job代替多能力关系 |

管理员账号显式拥有所需能力；页面与service均校验，数据库身份校验再次核对能力。员工是否在职与账号是否启用同时检查。

## 4. app.OrderContext：本次决策与编辑版本（6字段）

| 字段 | 类型/键/默认 | 为什么需要 | 原设计为何没有/不应从哪里推断 |
| --- | --- | --- | --- |
| OrderID | int PK/FK→SalesOrder | 一对一扩展订单，不重建交易实体 | 保留旧20表及第六周迁移证据，避免把技术增量倒写为旧设计已存在 |
| CreatedByAccountID | int NOT NULL FK→AppAccount | 精确记录创建订单的登录主体 | SalesOrder.EmployeeID是业务经办员工，线上可空，不能代替顾客账号或所有操作者 |
| PointsOptIn | bit NOT NULL | 保存本单积分意愿；柜台关联会员可以不计分 | 原I03明确缺这个独立事实；MemberID非空不等于顾客同意累计 |
| PointsPolicyCode | varchar(12) NOT NULL DEFAULT P1 | 保存当时采用的计分政策版本 | 原演示把规则写在SQL路径中，没有政策快照；以后变更规则不能重算历史 |
| PointsAwardSnapshot | int NOT NULL，≥0 | 当时决策允许发多少分，完成后才实际入账 | PointLedger是实际发生记录；决策快照与实际入账是不同阶段，不以快照直接增加会员积分 |
| Revision | int NOT NULL DEFAULT 1，>0 | 阻止两个页面用旧内容覆盖彼此 | 原SQL串行演示不需要HTTP乐观版本控制 |

非会员必须不计分；线上会员自动参与；柜台会员显式选择。P1为当前“商品实付每满1元1分”，快照在建单/待支付编辑时更新，完成后只允许一次EARN；0分不写违反正数约束的零额流水。

删除PointsDecisionSource：旧值完全由SalesOrder.MemberID/Channel推导，不能假装它记录了额外的确认凭据。需要显示来源时按已有字段计算。删除OrderContext.CreatedAt：订单建立时间统一读取SalesOrder.CreatedAt。

## 5. app.RequestDedup：HTTP请求幂等（6字段）

| 字段 | 类型/键/默认 | 为什么需要 | 原设计为何没有/与已有键的差别 |
| --- | --- | --- | --- |
| ActorAccountID | int NOT NULL FK；联合PK | 隔离不同操作者的请求标识 | 原脚本没有Web主体；两位顾客可以各自使用相同请求键 |
| Operation | varchar(40) NOT NULL；联合PK | 区分下单、改单、入库、取消等业务动作 | 订单号或Payment.ReferenceNo不覆盖所有操作 |
| RequestKey | varchar(80) NOT NULL；联合PK | 客户端重试仍识别为同一请求 | 新建两个订单会得到不同OrderID，不能用订单PK发现重复点击 |
| RequestHash | varchar(64) NOT NULL | 拒绝同一个键却提交不同内容 | 仅唯一请求键不能发现载荷替换 |
| ResultJson | nvarchar(max) NOT NULL，ISJSON=1 | 重放首次受理结果，包括创建资源或已受理支付ID | 这是历史响应副本，不是当前订单状态/价格/会员资料的权威来源 |
| CreatedAt | datetime2(0) DEFAULT SYSDATETIME() | 请求受理记录时间，便于查重与后续保留策略 | 与订单创建、付款发生、操作事件时间是不同事实 |

不保存请求原文和敏感参数，只存摘要及最小响应；同键同内容返回原结果，同键异内容冲突。受理支付的结果保留PaymentID与ReferenceNo，重试沿用同一支付。

## 6. app.OperationEvent：业务操作审计（9字段）

| 字段 | 类型/键/默认 | 为什么需要 | 原设计为何没有/为什么不能用别的记录替代 |
| --- | --- | --- | --- |
| EventID | bigint IDENTITY PK | 独立事件编号 | 同一个订单可以有多次操作，OrderID不能作事件唯一键 |
| ActorAccountID | int FK→AppAccount NOT NULL | 操作主体的唯一来源 | 订单主经办人不代表后来每一步操作人；旧脚本没有登录主体 |
| OrderID | int NULL FK→SalesOrder | 若操作涉及订单则关联，否则物料/商品操作可空 | 库存流水只覆盖库存，不能承接账号或订单状态操作 |
| Operation | varchar(40) NOT NULL | 操作类型 | 当前Status只说明结果，不说明如何变化 |
| BeforeStatus | varchar(16) NULL | 当次操作之前状态 | 旧订单只保存当前状态，没有转换历史 |
| AfterStatus | varchar(16) NULL | 当次操作之后状态 | 与当前订单状态不同，是发生时历史快照 |
| Reason | nvarchar(200) NOT NULL | 取消、调整、删除等操作依据 | 部分旧流水有Note，但跨业务操作没有统一原因入口 |
| RequestID | varchar(40) NOT NULL | 将操作关联到响应与脱敏技术日志 | 原SQL脚本没有HTTP请求关联标识 |
| CreatedAt | datetime2(0) DEFAULT SYSDATETIME() | 操作实际发生时间 | 订单建立时间不能代替制作、交付或取消时间 |

删除EmployeeID副本，按不可换人的ActorAccountID关联员工，避免同时维护账号和事件中的两份身份。具体StockMovement.EmployeeID仍保留，它是原业务流水经办关系；修改原20表会超出本次可逆应用增量，且账本需要独立解释来源。

失败操作不提交成功事件，而是保留失败日志。操作事件、技术日志、库存/积分/支付流水各自承担不同事实，不合成一张“万能流水表”。

## 7. app.AccessTicket：短时数据库身份（3字段）

| 字段 | 类型/键 | 为什么需要 | 原设计为何没有 |
| --- | --- | --- | --- |
| TokenHash | binary(32) PK | 校验服务端签发的随机凭据，仅保存SHA-256，不保存可重放原令牌 | 原演示每位数据库用户有独立USER_NAME；共享Web运行连接无法直接识别顾客 |
| AccountID | int NOT NULL FK→AppAccount | 将一次短时凭据绑定到已有账号身份 | 不复制会员/员工ID或角色；数据库从账号与权限表读取当前有效授权 |
| ExpiresAt | datetime2(0) NOT NULL | 两分钟过期，过期凭据不能执行业务 | 原数据库演示没有跨请求临时身份凭据 |

该表只由认证用户的issue_ticket过程写入，业务用户不能签发凭据或直接读表。原始随机凭据只留在服务端本次请求内，通过只读SESSION_CONTEXT放入物理数据库连接；不返回浏览器、不写日志。签发时清理过期记录。

数据库AssertAccess校验账号启用、员工在职、执行用户与能力匹配。顾客查询不再接受all开关或由调用者指定的会员ID；从短时身份导出MemberID。跨订单DAO再次验证归属，通用状态更新检查角色允许的状态转换。该机制解决共享账号身份缺失，不是另建一套会员资料。

认证连接是受信任身份签发边界，不能将它的凭据交给顾客；业务连接即使持有某个角色的连接凭据，也不能自行创建任意账号的有效短时身份。

## 8. 范式、函数依赖与保留的派生数据

| 关系 | 主要依赖/码 | 结论 |
| --- | --- | --- |
| AppAccount | AccountID及LoginName决定账号属性；MemberID/EmployeeID仅在非空子关系条件唯一 | 当前资料不再重复存放。账号类型、启用与业务主体关联是账号事实，不能将条件唯一推成全表无条件候选码。 |
| AccountPermission | (AccountID,PermissionCode)联合码，无其他属性 | 记录一项授权事实，不复制员工岗位。 |
| OrderContext | OrderID决定本单决策、创建主体、版本 | 1:1扩展；意愿/政策/快照保留为当时事实；移除可推导标签和重复订单创建时间。 |
| RequestDedup | (ActorAccountID,Operation,RequestKey)决定摘要、首次结果、受理时间 | 记录请求而非当前订单；不能从订单表恢复完整首次请求响应。 |
| OperationEvent | EventID决定事件属性 | 当前状态与历史转换不是同一事实；员工身份统一经不可变账号映射取得。 |
| AccessTicket | TokenHash决定AccountID和ExpiresAt | 不存在角色或会员资料副本；多个凭据对应同账号属于多个认证实例。 |

现有Stock.OnHand/Reserved、Member.Points/Balance及SalesOrder.GoodsAmount是跨表汇总缓存，保留同事务维护和对账。OrderItem名称、规格、单价及订单积分快照是历史事实；不能用当前Product/计分规则覆盖。Payable/LineAmount继续由数据库计算。旧优惠/钱包/积分兑换中的条件归属问题按第六周承接表保留，不把本次无优惠闭环宣称为全部旧业务已修复。

## 9. 迁移与可复现

已有应用升级先COPY_ONLY/CHECKSUM备份及VERIFYONLY，再检查账号资料副本一致、没有尚未完成建档的账号，事务删除5个重复字段并记录app-v2。副本不一致时拒绝迁移，不擅自挑选覆盖来源；未绑定旧账号先完成首次建档后再升级。

本次升级前后原20业务表的行数及规范化全行哈希完全一致，见[升级证据](../../../result/stage2/history/application/v2/upgrade.json)。新表、触发器、函数及权限来自[app脚本](../../../sql/app)，最终真实结构的Mermaid源与SVG见本目录diagrams。
