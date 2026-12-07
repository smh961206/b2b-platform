# API 契约（逻辑设计）

基路径 `/api/v1`，JSON/UTF-8，金额和数量使用十进制字符串，时间 ISO8601，列表 cursor 分页。网页登录采用安全会话或短期 token，设备独立认证；商户、用户、关系、群由可信上下文校验。写入命令带 `Idempotency-Key`、`expected_version`；相同 key 不同请求摘要返回 409。响应包含 request_id、data 或 error(code,message,details 安全字段)。401 未认证、403 无权限、404 隔离资源、409 冲突、422 字段错误、429 限流。禁止返回跨企业对象是否存在的信息。OpenAPI 物理 schema 在各任务实现时生成。

| 方法及路径 | 行为/主要校验 |
|---|---|
| POST /auth/login, /auth/logout | 登录、退出、会话撤销 |
| GET /auth/me | 用户、角色、组织及允许工作空间 |
| POST /partner-relationships | 原子创建合作企业、单一合作身份、自动关系编号及建群任务 |
| POST /relationships | 建立供货/采购关系，创建建群任务 |
| POST /members/invitations | 企业邀请注册 |
| POST /relationships/{id}/assignments | 业务/财务人员分配 |
| POST /wechat/groups/{id}/bind | 群绑定证据及版本 |
| POST /wechat/bindings/challenge | 一次性验证码 |
| POST /wechat/bindings/{id}/verify | 绑定核验 |
| POST /wechat/groups/{id}/activate | 群激活检查清单校验 |
| PATCH /wechat/groups/{id}/policy | 版本化群策略、权限 |
| GET /wechat/groups/{id}/messages | 分页授权消息；原件单独授权 |
| POST /agent/heartbeat | 设备/能力/群健康 |
| POST /agent/messages/batch | 幂等入站，逐条 ACK |
| POST /agent/attachments | 附件上传凭证及完成确认 |
| POST /agent/tasks/claim | 设备群授权、租约、fencing |
| POST /agent/tasks/{id}/result | 发送结果及证据 |
| GET /products/search | 型号/品牌/别名、可见范围 |
| POST /supplier-quotes/imports | 导入批次/逐行提取 |
| POST /supplier-quotes/{id}/publish | 审核版本及时效 |
| POST /inquiries | 创建询价及明细 |
| POST /inquiries/{id}/source | 供应商定向询价任务 |
| POST /sales-quotes | 生成报价草稿、价格快照 |
| POST /sales-quotes/{id}/issue | 规则及权限审核后发送 |
| POST /sales-quotes/{id}/accept | 指定版本接受，幂等创建订单 |
| GET /sales-orders/{id} | 按角色投影不同字段 |
| POST /sales-orders/{id}/confirm | 数量、地址、版本、权限 |
| POST /sales-orders/{id}/changes | 正式变更申请 |
| POST /purchase-orders | 采购计划及行级分配 |
| POST /purchase-orders/{id}/submit | 收款、成本、库存、审批、目标群 |
| POST /purchase-orders/{id}/accept | 供应商明确接单 |
| POST /payment-proofs | 凭证，不改变真实到账状态 |
| POST /bank/imports | 流水批量导入、去重 |
| POST /payment-allocations | 财务核销、锁定余额 |
| POST /payment-allocations/{id}/reverse | 冲销及受影响任务冻结 |
| POST /payout-requests | 付款申请及资金占用 |
| POST /payout-requests/{id}/approve | 独立审批及摘要匹配 |
| POST /payout-requests/{id}/record-result | 银行真实结果核实 |
| POST /shipments | 物流包裹、行数量校验 |
| GET /shipments/{id}/tracking | 自身授权轨迹 |
| POST /webhooks/{provider}/logistics | 原始验签、幂等事件 |
| POST /after-sales | 售后工单及原单关联 |
| POST /refunds | 独立审批及流水验证 |
| GET /tasks | 角色待办 |
| POST /tasks/{id}/claim, /resolve | 任务领取及证据关闭 |
| GET /analytics/profit | 权限及财务期间/口径 |

样例：`POST /agent/messages/batch` 请求 `{schema_version:1, events:[{event_id, local_seq, group_ref, sender_ref, occurred_at, captured_at, kind, body, history_flag}]}`；返回 `{accepted:[event_id], duplicates:[event_id], rejected:[{event_id,code}]}`，ACK 仅在事务提交后。设备身份不由 body 决定。`POST /payment-allocations` 请求 `{bank_transaction_id, receivable_id, amount:"9500.00", expected_version:3}`，响应返回核销 ID、剩余应收和当前版本，不接受凭证图片直接设置 PAID。各阶段详细字段/响应/错误及 OpenAPI 测试需在代码任务完成。

## P1 物理 API 快照

以下端点已在 FastAPI OpenAPI 中生成并通过 SQLite/PostgreSQL 冒烟或自动化测试。

| 分组 | 已实现端点 | 说明 |
|---|---|---|
| 认证 | `POST /auth/login`、`POST /auth/logout`、`GET /auth/me`、`POST /auth/register` | HttpOnly Cookie + Bearer；数据库会话撤销；登录限流；邀请注册 |
| 组织 | `GET /organizations`、`POST /partner-relationships`、`POST /organizations/{id}/archive-unlinked`、`GET/POST /relationships`、`POST /relationships/{id}/assignments` | 企业与单一合作身份原子创建、自动编号、建群任务、历史未关联档案归档、人员分配 |
| 成员 | `GET /members`、`POST /members/invitations`、`POST /members/wechat-contacts`、`PATCH /members/{id}/status` | 组织/岗位隔离、仅微信联系人、停用并撤销旧会话 |
| 微信 | `GET/POST /wechat/groups`、群证据/激活/成员、身份挑战/验证/解绑、`GET /wechat/identities`、`POST /wechat/devices`、发送任务排队 | 每个关系最多一个 ACTIVE 群；昵称不作授权 |
| Agent | `POST /agent/heartbeat`、`POST /agent/messages/batch`、`POST /agent/tasks/claim`、`POST /agent/tasks/{id}/result` | `X-Device-Key`；v1 Schema；租约；UNKNOWN 不重试 |
| 运营 | `GET /dashboard`、`GET /operations/tasks|audit|outbox` | 按工作空间过滤的脱敏投影 |

### 响应与幂等

- 成功：`{"request_id":"...","data":...}`。
- 错误：`{"request_id":"...","error":{"code":"...","message":"...","details":...}}`。
- 业务写命令要求 `Idempotency-Key`（8–120 字符）。同用户、同命令、同 key、同请求摘要返回首次结果；不同摘要返回 409 `IDEMPOTENCY_CONFLICT`。
- 群激活要求 Header `If-Match-Version`；成员/群服务同时检查业务范围，不仅依赖菜单权限。
- Agent 生产真实发送仍需 `B2B_ALLOW_REAL_SIDE_EFFECTS=true`、production 环境、wxauto 实测和独立审批；P1 默认硬禁用。

### P1 错误码

`UNAUTHENTICATED`、`INVALID_CREDENTIALS`、`SESSION_REVOKED`、`LOGIN_RATE_LIMITED`、`PERMISSION_DENIED`、`NOT_FOUND`、`VALIDATION_ERROR`、`IDEMPOTENCY_CONFLICT`、`COMMAND_IN_PROGRESS`、`ACTIVATION_CHECKLIST_INCOMPLETE`、`DEVICE_UNAUTHENTICATED`、`INVALID_CHALLENGE`。
