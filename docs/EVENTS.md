# 领域事件与任务协议

事件信封：event_id UUID、schema_version、event_type、merchant_org_id、aggregate_type/id/version、occurred_at、trace_id、causation_id、correlation_id、actor_ref、payload（最小必要）。不在事件中散发完整银行账号/地址/聊天原件，使用受控引用。

| 事件 | 生产者 | 消费动作 |
|---|---|---|
| relationship.created | 组织 | 建群激活任务 |
| group.activated / binding.revoked | IAM | 更新设备任务、取消失效权限动作 |
| message.received | 消息 | 分类/提取（历史仅回放） |
| attachment.ready | 附件 | 文件解析任务 |
| supplier_quote.published | 价格 | 检查待报价与价格冲突 |
| inquiry.created | 询价 | 定向 RFQ、超时任务 |
| sales_quote.issued/accepted | 报价 | 对外通知/生成唯一销售单 |
| sales_order.confirmed | 销售 | 应收及待核实任务 |
| payment.proof_received | 财务 | 匹配候选，不采购 |
| payment.allocated/reversed | 财务 | 重算收款、推进/冻结采购 |
| purchase.approved/submitted/accepted | 采购 | 付款/通知/履约任务 |
| payout.confirmed/unknown | 财务 | 核销/冻结与核查 |
| shipment.created | 履约 | 订阅物流、受众过滤通知 |
| tracking.updated | 物流 | 更新投影/异常提醒 |
| order.changed/cancelled | 交易 | 取消过期任务、补偿 |
| after_sale.closed | 售后 | 费用与结算调整 |
| order.completed | 交易 | 对账、利润投影 |

Outbox 与业务事务同写，消费者 Inbox 去重；至少一次投递，按聚合版本处理乱序/重复，状态前置条件仍需重读。外部执行任务持久化单独记录请求/结果证据。重试退避、有界预算、死信/人工重跑；不可重跑未知付款或发送。巡检补漏，任务支持取消与过期。版本升级先支持旧 schema 再逐步淘汰；消费者未知版本进隔离队列。

## P1 实际实现

- 模型：`outbox_events`、`inbox_events`、`idempotency_records`、`tasks`、`agent_tasks`。
- 命令：业务写入生成审计与 Outbox 后一次 commit；异常整体 rollback。
- Worker：`python -m app.worker` 轮询 PENDING/FAILED，失败按指数退避有界写入 next attempt。
- Inbox：`consumer + event_id` 唯一；重复事件不会重复产生业务效果。
- Agent 入站：设备+source_event_key 唯一，同时记录 Inbox，响应区分 accepted/duplicates/rejected。
- 发送任务：QUEUED→LEASED→SENDING→SENT_VERIFIED；UNKNOWN 保留并禁止自动重试。
- RabbitMQ Transport 已实现发布适配器；P1 Worker 默认走数据库 Inbox 后处理，不声称 broker exactly-once。
