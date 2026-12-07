# 业务工作流与状态机

## 通用规则
状态流转只由明确命令触发，命令含 expected_version、幂等键、操作者、证据；同事务写状态和事件。未列出的转换默认禁止。下表为初期状态基线，扩展场景通过变更/补偿而非任意回退。销售订单、收款、采购、付款、履约、售后、结算分别维护状态，聚合展示由事实派生。

| 聚合 | 合法主路径 | 分支及约束 |
|---|---|---|
| 群激活 | DRAFT→GROUP_PENDING→BIND_PENDING→VERIFICATION→ACTIVE | SUSPENDED/ARCHIVED；启用需关键成员、机器人、群映射、测试；未启用禁自动交易 |
| 询价 | OPEN→SOURCING→QUOTED→ACCEPTED | EXPIRED/CANCELLED；无有效货源保持 SOURCING；重复回复只更新草稿 |
| 报价 | DRAFT→REVIEWED→ISSUED→ACCEPTED | REJECTED/EXPIRED/SUPERSEDED；接受固定版本；部分接受新报价行 |
| 销售订单 | DRAFT→CONFIRMED→FULFILLING→COMPLETED | CANCEL_PENDING→CANCELLED；履约完成与售后/结算独立；变更单审批 |
| 收款 | UNPAID→PROOF_PENDING→PARTIAL→PAID | 由真实核销金额派生；撤销核销重新计算并冻结受影响任务；截图不能触发 PAID |
| 采购订单 | DRAFT→APPROVED→SUBMITTED→ACCEPTED→FULFILLING→COMPLETED | CANCEL_PENDING/REJECTED/CANCELLED；提交不等于接单；按行部分接受及发货 |
| 付款申请 | DRAFT→REVIEW→APPROVED→EXECUTING→CONFIRMED | REJECTED/VOID/UNKNOWN/FAILED；UNKNOWN 不重付，先核实；审批内容变化重新申请 |
| 包裹 | CREATED→HANDED_OVER→IN_TRANSIT→DELIVERED | EXCEPTION/RETURNING/RETURNED；可跳过中间轨迹状态但不倒退旧事件；纠错保留来源 |
| 售后 | OPEN→REVIEW→RESOLUTION_AGREED→EXECUTING→CLOSED | REJECTED/CANCELLED；退款独立审批、回款验证 |
| 结算 | OPEN→RECONCILED→SETTLED | REOPEN_REQUEST 走冲销/调整；锁账不直接修改 |
| 发送任务 | QUEUED→LEASED→SENDING→SENT_VERIFIED | FAILED_RETRYABLE/UNKNOWN/EXPIRED/CANCELLED；未知需核查；对方确认单独记录 |

## 主链
```mermaid
sequenceDiagram
 participant C as 下游群/网页
 participant S as 业务系统
 participant F as 财务
 participant U as 上游群/网页
 C->>S: 询价
 S->>U: 必要时定向询价（独立编号）
 U->>S: 报价及货源承诺
 S->>C: 经校验销售报价
 C->>S: 接受报价、数量、地址
 C->>S: 对公付款凭证
 F->>S: 核对真实银行流水并核销
 S->>S: 成本复核及采购付款审批
 F->>S: 确认上游真实付款结果
 S->>U: 提交采购/地址/必要付款信息
 U->>S: 接单及发货物流
 S->>C: 受众过滤后同步物流
 S->>S: 履约及结算核算
```
采购提交和付款顺序按供应商条款可配置，默认需先确认采购计划与收款账户、再按审批付款，不预设供应商必须在付款后才接受订单。

## 关键异常处理
| 异常 | 冻结范围 | 恢复条件 |
|---|---|---|
| 已收款后涨价/缺货 | 采购提交 | 备选供货/客户确认变更/退款；审批低利润 |
| 同群多人多订单 | 有歧义的业务记录 | 订单编号或人工确认，不按最后消息猜测 |
| 微信和网页重复 | 新候选订单 | 确认是否同一购买；保留真实复购 |
| 订单取消而任务在队列 | 该交易待执行任务 | 执行前复核版本；已接单/付款走补偿 |
| 地址变更 | 未发送采购/发货 | 客户确认、供应商承诺；已发物流另处理 |
| 资金核销错误 | 采购/付款及结算 | 冲销+重核销+风险复核 |
| 发送或银行结果未知 | 单一外部操作 | 查询实际结果，明确未发生才重试 |
| 离线漏采/历史补采 | 受影响群自动动作 | 核对缺口，补录或明确不可恢复；历史回放不执行 |

业务任务具备 owner、deadline、priority、attempt、lease、evidence、resolution，支持转派、取消、超时升级。定期巡检独立验证未完成、无主、卡住或漏事件任务。
