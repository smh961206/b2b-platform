# 系统技术架构

## 1. 总体结构
```mermaid
flowchart TD
  U[供应商专属微信群] <--> W[Windows wxauto Adapter]
  C[采购商专属微信群] <--> W
  W <--> E[设备网关 / HTTPS]
  A[内部 Web] --> G[统一 API 网关]
  B[供应商 Web] --> G
  D[采购商 Web] --> G
  E --> G
  G --> IAM[身份、组织、授权]
  G --> CORE[模块化单体领域服务]
  CORE --> DB[(PostgreSQL)]
  CORE --> OBJ[对象存储]
  CORE --> O[Outbox / Inbox]
  O <--> Q[消息队列及调度]
  Q <--> AI[AI Worker + 规则/工具网关]
  AI --> G
  CORE <--> EXT[银行 / 物流 / 会计适配器]
```

## 2. 模块边界与依赖
- IAM/组织：交易主体、外部合作关系、成员、角色、分配、群与身份绑定；向业务模块提供可信授权上下文。
- 微信协同：设备、群、消息、附件、发送任务、历史缺口；只产出标准化事件，不直接写订单。
- 商品/供应商/价格：SKU、供货范围、报价版本、价格规则、库存承诺；供询报价模块读取。
- 询报价：RFQ、供应商询价任务、销售报价、版本、接受；不直接修改资金。
- 交易：SO/PO、订单明细、分配、变更、库存预留；以领域命令推进。
- 财务：应收应付、真实流水、核销、审批、费用、退款、期间锁定；财务事实独立于订单。
- 履约：包裹、分配、轨迹、签收、售后及逆向物流。
- 工作流：任务、租约、超时、审批、异常、Outbox/Inbox；业务动作必须回到领域服务。
- AI：解析、意图、上下文、工具计划、模型网关、回放；不绕过权限与规则。
- 经营：按授权查询投影、成本、利润、业务及服务指标；避免大报表阻塞交易。

## 3. 一致性边界
单个领域命令在 PostgreSQL 事务内提交状态、业务记录、审计与 outbox。跨外部系统用可持久化 Saga/补偿；外部发送未知状态需核查，不保证 exactly-once。缓存不是权限、报价、资金事实源；关键金额/权限/状态发送前重读。

## 4. 工程结构
```text
apps/{admin-web,supplier-web,customer-web,desktop-agent}
services/{backend,ai-worker,scheduler}
packages/{ui,types,api-client,protocols}
services/backend/modules/{iam,organizations,messaging,catalog,pricing,inquiry,sales,purchase,finance,logistics,aftersales,workflow,analytics}
infrastructure/  migrations/  tests/  scripts/  docs/
```

模块化单体先实现服务接口和依赖方向；本地设备、模型执行和定时任务独立运行。跨模块调用使用应用服务，不直接改其他模块表。

## 5. 关键可靠性
有界重试、死信、租约及 fencing token、人工接管、外部结果核验、短期缓存、断点、群级缺口、独立告警。API/事件版本向后兼容；按数据保留目的拆分日志与消息。消息和轨迹表可在量测后按时间分区，报表优先读取投影。技术性能目标待业务基线验证。

## P1 实际落地

- `services/backend/app/domain`：IAM、组织、微信、工作流 SQLAlchemy 模型；首版迁移 28 表。
- `services/backend/app/modules`：认证/成员、组织关系、微信群/Agent、运营查询的 HTTP/应用服务。
- `services/backend/app/services`：事务命令、审计、Outbox、Outbox Worker/Inbox 去重。
- `services/backend/app/integrations`：Redis、RabbitMQ、Local/S3 存储适配器。
- `packages/web-shared` + 三个 `apps/*-web`：共享 UI/API 客户端，独立构建入口与路由 base。
- `apps/desktop-agent`：Mock、能力门禁 wxautox4 Plus、Agent v1 HTTP transport。
- `packages/protocols/agent-v1.schema.json`：本机/云端通信版本化契约。

P1 的事实一致性主链为 PostgreSQL Outbox → Worker → Inbox。RabbitMQ 已配置并具备发布适配器，但尚未把 broker 消费拓扑作为唯一事件主链；容量与 exactly-once 语义仍需后续实测，业务从不声明 exactly-once。
